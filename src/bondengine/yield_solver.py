"""Yield-to-maturity from a clean price.

Solve  g(y) = P(y) - target_dirty = 0,  target_dirty = clean + accrued,
where P(y) = sum_k a_k (1 + y/f)^(-t_k) is the same price formula as pricing.py.

WHERE FLOATS ARE USED, AND WHY IT IS SAFE
  The SEARCH runs in IEEE doubles: ~10 price evaluations per bond in Decimal would dominate
  batch run time, and a double carries ~16 significant digits, ample to locate a yield.
  The VERDICT is Decimal: the float answer is rounded to YTM_QUANTUM (1e-12), the bond is
  re-priced at that yield with the exact Decimal formula, and |re-priced dirty - target| must
  be <= RESIDUAL_TOL (1e-8 per 100 face), else YieldNotConvergedError. Every price and
  amount the engine reports is computed in Decimal from that yield; a yield is a rate, not
  money. So float error can at worst make the solver refuse an answer, never report a wrong
  price.

ALGORITHM: safeguarded Newton (Newton-Raphson kept inside a bracket)
  1. P(y) is strictly decreasing in y (all a_k >= 0, at least one t_k > 0), so the root is
     unique. Find [lo, hi] with g(lo) > 0 > g(hi): hi starts at 100% and grows x4 up to
     MAX_YIELD; lo starts at 1 + y/f = 0.5 and moves toward the pole y = -f.
     If no bracket exists -> NoYieldSolutionError (price is unreachable).
  2. Newton step y - g/g'. If it leaves (lo, hi), take a bisection step instead.
     Each iteration shrinks the bracket, so it cannot diverge or cycle.
  3. Stop when the step is below Y_TOL; after MAX_ITER -> YieldNotConvergedError.
     The loop is bounded, so a bad input fails fast and never hangs.
"""

import math
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

from .calendar import HolidayCalendar
from .cashflows import cash_flows
from .decimal_ctx import engine_context
from .errors import InvalidMarketDataError, NoYieldSolutionError, YieldNotConvergedError
from .instruments import BondSpec
from .pricing import (PriceResult, SettledFlows, discount_factor_per_period, price_settled,
                      settle_flows)
from .schedule import build_schedule

MAX_ITER = 100
Y_TOL = 1e-13                       # stop when the Newton/bisection step is this small
MAX_YIELD = 1e4                     # 1,000,000%: beyond this we call the price unreachable
MIN_BASE = 1e-12                    # closest we go to the pole 1 + y/f = 0
YTM_QUANTUM = Decimal("1e-12")
RESIDUAL_TOL = Decimal("1e-8")      # per 100 face
ABOVE, BELOW = "PRICE_IMPLIES_YIELD_ABOVE_RANGE", "PRICE_IMPLIES_YIELD_BELOW_RANGE"


@dataclass(frozen=True)
class YieldResult:
    ytm: Decimal          # rounded to YTM_QUANTUM
    price: PriceResult    # bond re-priced in Decimal at ytm
    iterations: int
    residual: Decimal     # re-priced dirty - target dirty, unrounded, per 100 face


def to_price(value) -> Decimal:
    """Parse a clean price quote. Floats are refused, like money."""
    if isinstance(value, float):
        raise InvalidMarketDataError("prices must be str or Decimal, not float", code="INVALID_PRICE")
    try:
        price = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        raise InvalidMarketDataError(f"not a number: {value!r}", code="INVALID_PRICE") from None
    if not price.is_finite():
        raise InvalidMarketDataError(f"price must be finite, got {value!r}", code="INVALID_PRICE")
    return price


def _price_and_slope(terms, f: float, y: float):
    """P(y) and dP/dy in floats. A base near 0 overflows: report +inf price.
    terms = SettledFlows.float_terms = (a_k, -t_k, a_k * t_k): the same floats this loop
    used to derive on every call, so each sum is the same IEEE operation sequence as before."""
    amounts, neg_times, a_times = terms
    base = 1.0 + y / f
    fb = f * base
    price = slope = 0.0
    try:
        for a, nt, at in zip(amounts, neg_times, a_times):
            disc = base ** nt
            price += a * disc
            slope -= at * disc / fb
    except OverflowError:
        return math.inf, -math.inf
    return price, slope


def _price(terms, f: float, y: float) -> float:
    """P(y) alone, for bracketing (same price sum as _price_and_slope, without the slope)."""
    amounts, neg_times, _ = terms
    base = 1.0 + y / f
    price = 0.0
    try:
        for a, nt in zip(amounts, neg_times):
            price += a * base ** nt
    except OverflowError:
        return math.inf
    return price


def _bracket(terms, f: float, target: float, bounds=None):
    def g(y):
        return _price(terms, f, y) - target

    if bounds is not None:          # market range: the root must lie inside it, or no answer
        lo, hi = bounds
        if g(hi) > 0:
            raise NoYieldSolutionError(f"price {target} needs a yield above {hi:.0%}", code=ABOVE)
        if g(lo) < 0:
            raise NoYieldSolutionError(f"price {target} needs a yield below {lo:.0%}", code=BELOW)
        return lo, hi
    hi = 1.0
    while g(hi) > 0:
        hi *= 4
        if hi > MAX_YIELD:
            raise NoYieldSolutionError(f"price {target} needs a yield above {MAX_YIELD:.0%}", code=ABOVE)
    base = 0.5
    while g(f * (base - 1)) < 0:
        base /= 100
        if base < MIN_BASE:
            raise NoYieldSolutionError(f"price {target} needs a yield at or below -{f:.0%}", code=BELOW)
    return f * (base - 1), hi


def _solve_float(terms, f: float, target: float, guess: float, max_iter: int, bounds=None):
    lo, hi = _bracket(terms, f, target, bounds)
    y = guess if lo < guess < hi else (lo + hi) / 2
    for iteration in range(1, max_iter + 1):
        price, slope = _price_and_slope(terms, f, y)
        g = price - target
        if g == 0:
            return y, iteration
        if g > 0:
            lo = y          # price too high -> yield must be higher
        else:
            hi = y
        step_ok = slope != 0 and math.isfinite(slope) and math.isfinite(g)
        nxt = y - g / slope if step_ok else (lo + hi) / 2
        if not lo < nxt < hi:
            nxt = (lo + hi) / 2                     # Newton left the bracket: bisect
        if abs(nxt - y) < Y_TOL:
            return nxt, iteration
        y = nxt
    raise YieldNotConvergedError(f"no convergence in {max_iter} iterations (bracket [{lo}, {hi}])")


def solve_yield(spec: BondSpec, flows: tuple, settlement: date, clean_price, *,
                max_iter: int = MAX_ITER, bounds: tuple | None = None,
                settled: SettledFlows | None = None) -> YieldResult:
    """bounds=(y_min, y_max) as Decimals restricts the answer to that range (the batch passes
    the market range, see limits.py); None searches the whole mathematical domain.
    settled: a pre-built view of (flows, settlement), e.g. from the batch cache."""
    clean = to_price(clean_price)
    if settled is None:
        settled = settle_flows(spec, flows, settlement)
    with engine_context():
        target = clean + settled.accrued
    if target <= 0:
        raise NoYieldSolutionError(f"dirty price {target} <= 0: no yield gives it", code="NON_POSITIVE_DIRTY_PRICE")
    if all(t == 0 for t in settled.times):
        # e.g. 30/360, settle on the 30th, only payment on the 31st: zero time to payment.
        raise NoYieldSolutionError("price does not depend on yield (no time to any payment)",
                                   code="PRICE_INSENSITIVE_TO_YIELD")

    fbounds = None if bounds is None else (float(bounds[0]), float(bounds[1]))
    y, iterations = _solve_float(settled.float_terms, float(spec.frequency), float(target),
                                 guess=float(spec.coupon_rate), max_iter=max_iter, bounds=fbounds)

    # Decimal verdict. Its discounting pass is memoised in `settled`, so the price returned
    # below and any risk measures at this yield reuse it.
    with engine_context():
        ytm = Decimal(repr(y)).quantize(YTM_QUANTUM)
    dirty = settled.dirty(discount_factor_per_period(spec, ytm))
    with engine_context():
        residual = dirty - target
    if abs(residual) > RESIDUAL_TOL:
        raise YieldNotConvergedError(
            f"yield {ytm} re-prices {residual} away from the target (tolerance {RESIDUAL_TOL})")
    if bounds is not None and not bounds[0] <= ytm <= bounds[1]:
        # float sign test at a bound was within rounding of the bound itself: decide in Decimal
        raise NoYieldSolutionError(f"price needs yield {ytm}, outside [{bounds[0]}, {bounds[1]}]",
                                   code=ABOVE if ytm > bounds[1] else BELOW)
    return YieldResult(ytm=ytm, price=price_settled(spec, settled, ytm),
                       iterations=iterations, residual=residual)


def yield_from_price(spec: BondSpec, calendar: HolidayCalendar, settlement: date, clean_price, *,
                     max_iter: int = MAX_ITER) -> YieldResult:
    flows = cash_flows(spec, build_schedule(spec, calendar))
    return solve_yield(spec, flows, settlement, clean_price, max_iter=max_iter)
