"""Batch pricing: many quotes against many bonds, deterministic and parallel.

Each quote is one of
    YIELD        value is the yield-to-maturity -> price and analytics
    CLEAN_PRICE  value is the clean price       -> solve the yield, then analytics
A bad row never stops the batch: its result carries the error type and message instead.
That includes arithmetic blow-ups (NumericalError) and unexpected bugs (InternalError).
Results come back in INPUT ORDER regardless of the number of worker processes.

Performance features (measured in the benchmark). None of them changes a single digit of
any result: they only avoid computing the same thing twice.
  * Two-level cache per term sheet (the economic terms: every field except bond_id and face).
    Level 1: cash flows per 100 face, built once per term sheet.
    Level 2: the SettledFlows view at the last settlement date asked for (remaining flows,
    times, w, accrued): everything that depends on the date but not on the yield. Positions
    in the same issue valued on the same date share it. One view per term sheet keeps memory
    bounded by the number of term sheets, whatever the number of settlement dates.
  * One discounting pass per quote. The view memoises the present values of the last yield,
    so the solver's Decimal verdict, the price and the risk measures share one pass (before:
    two passes for a YIELD quote, three for a CLEAN_PRICE quote).
  * Rows are processed grouped by (term sheet, settlement), serial and parallel alike, so the
    level-2 cache hits even when settlement dates are mixed; results go back in input order.
  * Process pool. Decimal arithmetic holds the GIL, so threads would not run in parallel;
    separate processes do. Calendars and settings go to each worker once (pool initializer).
    Each chunk of quotes travels with only the bond specs it names: shipping the whole bond
    table to every worker made the parent pickle it once per worker before any work began.
  * Compact wire rows. A worker returns each row as one string of its Decimal fields, not
    as pickled objects, and the parent rebuilds the row around its own Quote. Exact: str()
    and Decimal() are inverse for every Decimal (digits, exponent and sign kept).
  * Chunks follow the same grouping. Each worker has its own cache, so chunks cut in input
    order made every worker rebuild nearly every schedule; grouped chunks build each schedule
    in about one worker.
"""

import os
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, fields
from datetime import date
from decimal import Decimal
from enum import Enum
from functools import partial
from operator import attrgetter
from typing import NamedTuple

from .analytics import risk_settled
from .calendar import get_calendar
from .cashflows import cash_flows
from .dates import parse_date
from .decimal_ctx import engine_context, quantize
from .elasticity import DEFAULT_ELASTICITY, demand_response
from .errors import (BondEngineError, InternalError, InvalidMarketDataError, NumericalError,
                     UnknownBondError, UnknownConventionError)
from .instruments import BondSpec
from .limits import YIELD_MAX, YIELD_MIN
from .pricing import PriceResult, SettledFlows, price_settled, settle_flows, to_rate
from .schedule import build_schedule
from .yield_solver import solve_yield, to_price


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
            elasticity: Decimal = DEFAULT_ELASTICITY, settle=None) -> PricingResult:
    """Full analytics for one bond and one quote.

    YIELD quote: prices are computed from the yield.
    CLEAN_PRICE quote: the quote is the truth, so clean = the quote (rounded to 1e-10) and
    dirty = clean + accrued (exact). The solved yield (which re-prices to within the solver's
    1e-8 residual) drives the analytics.
    Both quote types are held to the market yield range in limits.py.
    settle() returns the SettledFlows view of (flows, settlement), e.g. from the batch cache.
    It is called only AFTER the quote value is validated, so a row with a bad value and a bad
    settlement date reports the value error, as it always has.
    """
    if settle is None:
        settle = partial(settle_flows, spec, flows, settlement)
    if quote_type is QuoteType.YIELD:
        ytm, iterations = to_rate(value), 0
        if not YIELD_MIN <= ytm <= YIELD_MAX:
            raise InvalidMarketDataError(
                f"yield {ytm} is outside the market range [{YIELD_MIN}, {YIELD_MAX}]",
                code="YIELD_OUT_OF_RANGE")
        settled = settle()
        price = price_settled(spec, settled, ytm)
    else:
        to_price(value)
        settled = settle()
        solved = solve_yield(spec, flows, settlement, value, bounds=(YIELD_MIN, YIELD_MAX),
                             settled=settled)
        ytm, iterations = solved.ytm, solved.iterations
        clean = quantize(Decimal(value))
        accrued = solved.price.accrued
        with engine_context():
            price = PriceResult(dirty=clean + accrued, clean=clean, accrued=accrued)
    risk = risk_settled(spec, settled, ytm)          # reuses the price's discounting pass
    demand = demand_response(elasticity, risk.modified_duration, risk.convexity)
    with engine_context():
        # Scale the UNROUNDED accrued, then round once: rounding per-100 first and scaling to a
        # 1,000,000 face would turn a 1e-10 rounding into a 1e-6 money error.
        accrued_amount = quantize(settled.accrued * spec.face / 100)
    return PricingResult(
        ytm=ytm, clean_price=price.clean, dirty_price=price.dirty,
        accrued_interest=price.accrued, accrued_amount=accrued_amount,
        macaulay_duration=risk.macaulay_duration, modified_duration=risk.modified_duration,
        convexity=risk.convexity, dv01=risk.dv01, dv01_position=risk.dv01_position,
        qty_change_pct_per_bp=demand.qty_change_pct_per_bp,
        linear_valid_bp=demand.linear_valid_bp, solver_iterations=iterations)


# The economic terms of a bond: every BondSpec field except bond_id and face, derived from
# the dataclass so a field added later is part of the key automatically. A plain tuple: the
# old key, dataclasses.replace(spec, ...), re-ran BondSpec validation on every row.
term_key = attrgetter(*(f.name for f in fields(BondSpec) if f.name not in ("bond_id", "face")))


class _TermSheetEntry:
    """Cache entry for one term sheet: its cash flows, and the settled view at the last
    settlement date asked for (see the module docstring)."""

    def __init__(self, flows: tuple):
        self.flows = flows
        self.settlement = None
        self.settled = None

    def settled_at(self, spec: BondSpec, settlement: date) -> SettledFlows:
        if self.settled is None or self.settlement != settlement:
            # may raise SettlementError: then nothing is cached and the old view stays valid
            self.settled = settle_flows(spec, self.flows, settlement)
            self.settlement = settlement
        return self.settled


def _build_flows(spec: BondSpec, calendars: dict) -> tuple:
    return cash_flows(spec, build_schedule(spec, get_calendar(calendars, spec.calendar)))


def _entry(spec: BondSpec, calendars: dict, cache: dict) -> _TermSheetEntry:
    key = term_key(spec)
    entry = cache.get(key)
    if entry is None:
        entry = cache[key] = _TermSheetEntry(_build_flows(spec, calendars))
    return entry


def flows_for(spec: BondSpec, calendars: dict, cache: dict | None) -> tuple:
    """Cash flows per 100 face, cached by term sheet."""
    if cache is None:
        return _build_flows(spec, calendars)
    return _entry(spec, calendars, cache).flows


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
        if cache is None:
            flows, settle = _build_flows(spec, calendars), None
        else:
            entry = _entry(spec, calendars, cache)
            flows, settle = entry.flows, partial(entry.settled_at, spec, settlement)
        return BatchRow(quote, analyse(spec, flows, settlement, quote_type, quote.value, elasticity,
                                       settle))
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


def _init_worker(calendars, elasticity, use_cache):
    _WORKER.update(calendars=calendars, elasticity=elasticity, cache={} if use_cache else None)


def _bonds_for(bonds: dict, quotes: list) -> dict:
    """The entries of `bonds` that these quotes look up: a worker needs nothing else."""
    needed = {}
    for q in quotes:
        try:
            if q.bond_id in bonds:
                needed[q.bond_id] = bonds[q.bond_id]
        except TypeError:   # unhashable id: the worker's own lookup fails the same way
            pass
    return needed


# PricingResult's fields that are always a Decimal, in declaration order; the last two
# (linear_valid_bp: Decimal | None, solver_iterations: int) travel as they are.
_WIRE_DECIMALS = attrgetter(*[f.name for f in fields(PricingResult)][:-2])


def _to_wire(row: BatchRow) -> tuple:
    r = row.result
    if r is None:
        return None, row.error_type, row.error_code, row.error_message
    return " ".join(map(str, _WIRE_DECIMALS(r))), r.linear_valid_bp, r.solver_iterations


def _from_wire(quote: Quote, wire: tuple) -> BatchRow:
    head, *rest = wire
    if head is None:
        return BatchRow(quote, None, *rest)
    return BatchRow(quote, PricingResult(*map(Decimal, head.split()), *rest))


class _Chunk(NamedTuple):
    bonds: dict      # only the specs these quotes name
    quotes: list


def _price_chunk(chunk: _Chunk) -> list:
    w = _WORKER
    return [_to_wire(price_quote(chunk.bonds, q, w["calendars"], w["elasticity"], w["cache"]))
            for q in chunk.quotes]


def _group_key(bonds: dict, quote: Quote):
    """(term sheet, settlement) for grouping; None for rows that will fail anyway. Only plain
    str/date values are used as keys, so odd input can never break the grouping itself."""
    spec = bonds.get(quote.bond_id) if isinstance(quote.bond_id, str) else None
    if not isinstance(spec, BondSpec):
        return None
    settlement = quote.settlement_date
    return term_key(spec), settlement if isinstance(settlement, (str, date)) else None


def _grouped_order(bonds: dict, quotes: list) -> list:
    """Input positions, grouped by (term sheet, settlement) in first-seen order."""
    groups = {}
    for i, q in enumerate(quotes):
        groups.setdefault(_group_key(bonds, q), []).append(i)
    return [i for positions in groups.values() for i in positions]


def price_batch(bonds: dict, quotes: list, calendars: dict, elasticity: Decimal = DEFAULT_ELASTICITY,
                workers: int = 1, use_cache: bool = True, chunk_size: int | None = None) -> list:
    """Price every quote. Returns BatchRows in the same order as `quotes`. Each row depends
    only on its own quote, so the processing order (grouped, for cache hits) cannot change it."""
    order = _grouped_order(bonds, quotes)
    rows = [None] * len(quotes)
    if workers <= 1:
        cache = {} if use_cache else None
        for i in order:
            rows[i] = price_quote(bonds, quotes[i], calendars, elasticity, cache)
        return rows
    chunk_size = chunk_size or max(1, len(order) // (workers * 8))
    chunks = []
    for k in range(0, len(order), chunk_size):
        part = [quotes[i] for i in order[k:k + chunk_size]]
        chunks.append(_Chunk(_bonds_for(bonds, part), part))
    with ProcessPoolExecutor(max_workers=workers, initializer=_init_worker,
                             initargs=(calendars, elasticity, use_cache)) as pool:
        slots = iter(order)
        for part in pool.map(_price_chunk, chunks):   # map preserves chunk order
            for wire in part:
                i = next(slots)
                rows[i] = _from_wire(quotes[i], wire)
    return rows


def default_workers() -> int:
    return os.cpu_count() or 1
