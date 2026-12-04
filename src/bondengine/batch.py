"""Batch pricing: many quotes against many bonds, deterministic and parallel.

Each quote is one of
    YIELD        value is the yield-to-maturity -> price and analytics
    CLEAN_PRICE  value is the clean price       -> solve the yield, then analytics
A bad row never stops the batch: its result carries the error type and message instead.
That includes arithmetic blow-ups (NumericalError) and unexpected bugs (InternalError).
Results come back in INPUT ORDER regardless of the number of worker processes.

Performance features (measured in the benchmark):
  * Cash-flow cache. Flows per 100 face depend only on the economic terms, not on bond_id
    or face, so they are cached under the spec with those two fields blanked. Many bonds
    share terms (same issue, maturity, coupon and conventions), so the schedule and coupon
    amounts are built once per distinct bond type.
  * Process pool. Decimal arithmetic holds the GIL, so threads would not run in parallel;
    separate processes do. Bonds, calendars and settings are sent to each worker once (pool
    initializer), then quotes are sent in chunks.
  * Chunks grouped by term sheet. Each worker has its own cache, so chunks cut in input order
    made every worker rebuild nearly every schedule. Quotes are grouped by term sheet before
    chunking, so a schedule is built in about one worker; results are put back in input order.
"""

import os
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from enum import Enum

from .analytics import risk_measures
from .calendar import get_calendar
from .cashflows import accrued_interest, cash_flows
from .dates import parse_date
from .decimal_ctx import engine_context, quantize
from .elasticity import DEFAULT_ELASTICITY, demand_response
from .errors import (BondEngineError, InternalError, InvalidMarketDataError, NumericalError,
                     UnknownBondError, UnknownConventionError)
from .instruments import BondSpec
from .limits import YIELD_MAX, YIELD_MIN
from .pricing import PriceResult, price_flows, to_rate
from .schedule import build_schedule
from .yield_solver import solve_yield


class QuoteType(Enum):
    YIELD = "YIELD"
    CLEAN_PRICE = "CLEAN_PRICE"

    @classmethod
    def parse(cls, value) -> "QuoteType":
        if isinstance(value, cls):
            return value
        try:
            return cls(str(value).strip().upper())
        except ValueError:
            raise UnknownConventionError(f"unknown quote type {value!r}", code="UNKNOWN_QUOTE_TYPE") from None


@dataclass(frozen=True)
class Quote:
    """One line of market data. Fields may be raw CSV strings; they are validated when the
    quote is priced, so a malformed line becomes an error row in the output, in order."""
    bond_id: str
    settlement_date: object
    quote_type: object
    value: object


@dataclass(frozen=True)
class PricingResult:
    ytm: Decimal
    clean_price: Decimal           # per 100 face
    dirty_price: Decimal           # per 100 face
    accrued_interest: Decimal      # per 100 face
    accrued_amount: Decimal        # for the bond's face
    macaulay_duration: Decimal
    modified_duration: Decimal
    convexity: Decimal
    dv01: Decimal                  # per 100 face
    dv01_position: Decimal         # for the bond's face
    qty_change_pct_per_bp: Decimal
    linear_valid_bp: Decimal | None
    solver_iterations: int         # 0 for a YIELD quote


@dataclass(frozen=True)
class BatchRow:
    quote: Quote
    result: PricingResult | None
    error_type: str = ""
    error_code: str = ""
    error_message: str = ""


def analyse(spec: BondSpec, flows: tuple, settlement: date, quote_type: QuoteType, value,
            elasticity: Decimal = DEFAULT_ELASTICITY) -> PricingResult:
    """Full analytics for one bond and one quote.

    YIELD quote: prices are computed from the yield.
    CLEAN_PRICE quote: the quote is the truth, so clean = the quote (rounded to 1e-10) and
    dirty = clean + accrued (exact). The solved yield (which re-prices to within the solver's
    1e-8 residual) drives the analytics.
    Both quote types are held to the market yield range in limits.py.
    """
    if quote_type is QuoteType.YIELD:
        ytm, iterations = to_rate(value), 0
        if not YIELD_MIN <= ytm <= YIELD_MAX:
            raise InvalidMarketDataError(
                f"yield {ytm} is outside the market range [{YIELD_MIN}, {YIELD_MAX}]",
                code="YIELD_OUT_OF_RANGE")
        price = price_flows(spec, flows, settlement, ytm)
    else:
        solved = solve_yield(spec, flows, settlement, value, bounds=(YIELD_MIN, YIELD_MAX))
        ytm, iterations = solved.ytm, solved.iterations
        clean = quantize(Decimal(value))
        accrued = solved.price.accrued
        with engine_context():
            price = PriceResult(dirty=clean + accrued, clean=clean, accrued=accrued)
    risk = risk_measures(spec, flows, settlement, ytm)
    demand = demand_response(elasticity, risk.modified_duration, risk.convexity)
    with engine_context():
        # Scale the UNROUNDED accrued, then round once: rounding per-100 first and scaling to a
        # 1,000,000 face would turn a 1e-10 rounding into a 1e-6 money error.
        accrued_amount = quantize(accrued_interest(spec, flows, settlement) * spec.face / 100)
    return PricingResult(
        ytm=ytm, clean_price=price.clean, dirty_price=price.dirty,
        accrued_interest=price.accrued, accrued_amount=accrued_amount,
        macaulay_duration=risk.macaulay_duration, modified_duration=risk.modified_duration,
        convexity=risk.convexity, dv01=risk.dv01, dv01_position=risk.dv01_position,
        qty_change_pct_per_bp=demand.qty_change_pct_per_bp,
        linear_valid_bp=demand.linear_valid_bp, solver_iterations=iterations)


def term_sheet(spec: BondSpec) -> BondSpec:
    """The economic terms of a bond: the spec with bond_id and face blanked."""
    return replace(spec, bond_id="", face=Decimal(100))


def flows_for(spec: BondSpec, calendars: dict, cache: dict | None) -> tuple:
    """Cash flows per 100 face, cached by term sheet."""
    if cache is None:
        return cash_flows(spec, build_schedule(spec, get_calendar(calendars, spec.calendar)))
    key = term_sheet(spec)
    flows = cache.get(key)
    if flows is None:
        flows = cash_flows(spec, build_schedule(spec, get_calendar(calendars, spec.calendar)))
        cache[key] = flows
    return flows


def price_quote(bonds: dict, quote: Quote, calendars: dict, elasticity: Decimal,
                cache: dict | None) -> BatchRow:
    try:
        spec = bonds.get(quote.bond_id)
        if spec is None:
            raise UnknownBondError(f"no bond with id {quote.bond_id!r}")
        if isinstance(spec, BondEngineError):      # the bond's own row was invalid
            raise spec
        settlement = parse_date(quote.settlement_date)
        quote_type = QuoteType.parse(quote.quote_type)
        flows = flows_for(spec, calendars, cache)
        return BatchRow(quote, analyse(spec, flows, settlement, quote_type, quote.value, elasticity))
    except BondEngineError as exc:
        return BatchRow(quote, None, type(exc).__name__, exc.code, str(exc))
    # Containment boundary: a bad row becomes an error row, whatever it raised. Validation
    # should stop bad input first; these two clauses are the safety net behind it.
    except ArithmeticError as exc:          # decimal Overflow / InvalidOperation / DivisionByZero
        return BatchRow(quote, None, NumericalError.__name__, NumericalError.code,
                        f"arithmetic out of range ({type(exc).__name__}): an input is too large "
                        f"or too small to price")
    except Exception as exc:                # a bug: report it loudly, but keep the batch alive
        return BatchRow(quote, None, InternalError.__name__, InternalError.code,
                        f"{type(exc).__name__}: {exc}")


# ---- process pool plumbing: state is installed once per worker by the initializer ----

_WORKER = {}


def _init_worker(bonds, calendars, elasticity, use_cache):
    _WORKER.update(bonds=bonds, calendars=calendars, elasticity=elasticity,
                   cache={} if use_cache else None)


def _price_chunk(quotes):
    w = _WORKER
    return [price_quote(w["bonds"], q, w["calendars"], w["elasticity"], w["cache"]) for q in quotes]


def price_batch(bonds: dict, quotes: list, calendars: dict, elasticity: Decimal = DEFAULT_ELASTICITY,
                workers: int = 1, use_cache: bool = True, chunk_size: int | None = None) -> list:
    """Price every quote. Returns BatchRows in the same order as `quotes`."""
    if workers <= 1:
        cache = {} if use_cache else None
        return [price_quote(bonds, q, calendars, elasticity, cache) for q in quotes]
    groups = {}                                    # term sheet -> input positions (first-seen order)
    for i, q in enumerate(quotes):
        spec = bonds.get(q.bond_id)
        groups.setdefault(term_sheet(spec) if isinstance(spec, BondSpec) else None, []).append(i)
    order = [i for positions in groups.values() for i in positions]
    chunk_size = chunk_size or max(1, len(order) // (workers * 8))
    chunks = [[quotes[i] for i in order[k:k + chunk_size]] for k in range(0, len(order), chunk_size)]
    rows = [None] * len(quotes)
    with ProcessPoolExecutor(max_workers=workers, initializer=_init_worker,
                             initargs=(bonds, calendars, elasticity, use_cache)) as pool:
        slots = iter(order)
        for part in pool.map(_price_chunk, chunks):   # map preserves chunk order
            for row in part:
                rows[next(slots)] = row
    return rows


def default_workers() -> int:
    return os.cpu_count() or 1
