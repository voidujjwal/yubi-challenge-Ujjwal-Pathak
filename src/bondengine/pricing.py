"""Price from yield (street / ICMA convention), per 100 face.

    Dirty = sum_k CF_k * v^(w + k - 1),   v = 1 / (1 + y/f)

  k = 1..N over the remaining flows. w = DSC/E is the fraction of a coupon period left until
  the next coupon, defined as DSC = E - A (see periods_to_next_coupon):
      w = (periods in the current period) - (periods accrued so far)
  measured with the bond's own day count. So accrued fraction + w = one full period, always.
  For ACT/360, ACT/365F and ACT/ACT ISMA this equals counting settlement -> next coupon
  directly; for 30/360 it differs when a date is the 31st or end of February (direct counting
  would make A + DSC = E + 1). Same choice as QuantLib; see README "Conventions".
  Exponents count coupon PERIODS, so the day count only affects accrual and w. Discounting is
  to the UNADJUSTED coupon dates: a payment rolled by a holiday does not change the price.

Rounding: dirty and accrued are each rounded once, to OUTPUT_QUANTUM (1e-10), and
    clean = rounded_dirty - rounded_accrued.
Both operands have 10 decimal places, so the subtraction is exact in Decimal and
clean + accrued == dirty holds bit for bit.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from functools import cached_property
from itertools import accumulate, repeat
from operator import mul

from .calendar import HolidayCalendar
from .cashflows import accrued_in_period, cash_flows, check_settlement, quasi_periods, remaining_flows
from .decimal_ctx import engine_context, quantize
from .errors import InvalidMarketDataError
from .instruments import BondSpec
from .schedule import build_schedule


@dataclass(frozen=True)
class PriceResult:
    dirty: Decimal     # per 100 face, rounded to 1e-10
    clean: Decimal     # dirty - accrued, exact
    accrued: Decimal   # per 100 face, rounded to 1e-10


def to_rate(value) -> Decimal:
    """Parse a yield. Floats are refused, like money: pass '0.05' or Decimal('0.05')."""
    if isinstance(value, float):
        raise InvalidMarketDataError("yields must be str or Decimal, not float", code="INVALID_YIELD")
    try:
        rate = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        raise InvalidMarketDataError(f"not a number: {value!r}", code="INVALID_YIELD") from None
    if not rate.is_finite():
        raise InvalidMarketDataError(f"yield must be finite, got {value!r}", code="INVALID_YIELD")
    return rate


def discount_factor_per_period(spec: BondSpec, ytm: Decimal) -> Decimal:
    """v = 1 / (1 + y/f). Requires 1 + y/f > 0 (a yield of -100% x f or below is meaningless)."""
    with engine_context():
        base = 1 + ytm / spec.frequency
        if base <= 0:
            raise InvalidMarketDataError(f"yield {ytm} gives 1 + y/f = {base} <= 0", code="YIELD_OUT_OF_RANGE")
        return 1 / base


def periods_to_next_coupon(spec: BondSpec, settlement: date, period) -> Decimal:
    """w = DSC/E with DSC = E - A: the current period's length in coupon periods minus the
    part already accrued. Both terms use the bond's day count (quasi_periods)."""
    with engine_context():
        return (quasi_periods(spec, period.accrual_start, period.accrual_end, period)
                - quasi_periods(spec, period.accrual_start, settlement, period))


ZERO = Decimal(0)


class SettledFlows:
    """A bond at one settlement date: everything pricing needs that does NOT depend on the
    yield. Built once per (term sheet, settlement) and shared by every quote on it (batch.py
    caches it), so a quote pays only for discounting.

        amounts   coupon + principal per remaining flow, per 100 face
        times     t_k = w + k, in coupon periods (built on first use: a price alone never
                  needs it; the solver and the risk measures do)
        w         periods to the next coupon (DSC/E with DSC = E - A)
        accrued   accrued interest per 100 face, unrounded

    present_values(v) is memoised for the last v, so the solver's Decimal verdict, the price
    and the risk measures of one quote share ONE discounting pass.

    Exactness: these methods perform exactly the Decimal operations of the per-flow loop they
    replace (one fractional power v**w, then discount *= v; pv = amount * discount; running
    sums from 0, in flow order), in the same context, so every value is identical to the last
    of its 34 digits. Only the bookkeeping moved; no formula changed.
    """

    def __init__(self, amounts: tuple, w: Decimal, accrued: Decimal):
        self.amounts, self.w, self.accrued = amounts, w, accrued
        self._v = self._pvs = self._dirty = None

    @cached_property
    def times(self) -> tuple:
        with engine_context():
            return tuple(self.w + k for k in range(len(self.amounts)))

    def present_values(self, v: Decimal) -> list:
        """PV_k = amount_k * v^w * v^k, one fractional power then a multiply per period."""
        if self._v is None or self._v != v:
            with engine_context():
                discounts = accumulate(repeat(v, len(self.amounts) - 1), mul, initial=v ** self.w)
                self._pvs = list(map(mul, self.amounts, discounts))
            self._v, self._dirty = v, None
        return self._pvs

    def dirty(self, v: Decimal) -> Decimal:
        """Dirty price per 100 face, unrounded: sum of PV_k."""
        pvs = self.present_values(v)
        if self._dirty is None:
            with engine_context():
                self._dirty = sum(pvs, ZERO)
        return self._dirty

    def moments(self, v: Decimal) -> tuple:
        """(sum PV_k, sum t_k PV_k, sum t_k (t_k + 1) PV_k) for the risk measures."""
        price = self.dirty(v)
        pvs = self._pvs
        with engine_context():
            return (price, sum(map(mul, self.times, pvs), ZERO),
                    sum(map(mul, self.convexity_weights, pvs), ZERO))

    @cached_property
    def convexity_weights(self) -> tuple:
        """t_k (t_k + 1), computed once per settlement instead of once per quote."""
        with engine_context():
            return tuple(t * (t + 1) for t in self.times)

    @cached_property
    def float_terms(self) -> tuple:
        """(amounts, -t, amount * t) as floats for the yield solver's search. Each is the same
        float the solver used to derive per call (float(a), -float(t), float(a) * float(t))."""
        amounts = tuple(float(a) for a in self.amounts)
        times = tuple(float(t) for t in self.times)
        return amounts, tuple(-t for t in times), tuple(a * t for a, t in zip(amounts, times))


def settle_flows(spec: BondSpec, flows: tuple, settlement: date) -> SettledFlows:
    """The yield-independent part of pricing at `settlement`. Raises SettlementError if
    settlement is outside [issue, maturity)."""
    check_settlement(spec, settlement)
    remaining = remaining_flows(flows, settlement)
    current = remaining[0].period
    with engine_context():
        w = periods_to_next_coupon(spec, settlement, current)
        amounts = tuple(cf.amount for cf in remaining)   # amount adds: keep it in context
    return SettledFlows(amounts, w, accrued_in_period(spec, current, settlement))


def flow_times(spec: BondSpec, flows: tuple, settlement: date) -> tuple:
    """The remaining flows as (amount, t) pairs, t = w + k - 1 in coupon periods.
    The price formula, the yield solver and the analytics all discount these same pairs."""
    settled = settle_flows(spec, flows, settlement)
    return tuple(zip(settled.amounts, settled.times))


def dirty_price_unrounded(spec: BondSpec, flows: tuple, settlement: date, ytm: Decimal) -> Decimal:
    settled = settle_flows(spec, flows, settlement)
    return settled.dirty(discount_factor_per_period(spec, ytm))


def price_settled(spec: BondSpec, settled: SettledFlows, ytm: Decimal) -> PriceResult:
    """Dirty, clean and accrued from a settled view (ytm already parsed)."""
    dirty = quantize(settled.dirty(discount_factor_per_period(spec, ytm)))
    accrued = quantize(settled.accrued)
    with engine_context():
        clean = dirty - accrued
    return PriceResult(dirty=dirty, clean=clean, accrued=accrued)


def price_flows(spec: BondSpec, flows: tuple, settlement: date, ytm) -> PriceResult:
    """Price pre-built cash flows (lets a batch runner reuse flows across quotes)."""
    ytm = to_rate(ytm)
    return price_settled(spec, settle_flows(spec, flows, settlement), ytm)


def price_from_yield(spec: BondSpec, calendar: HolidayCalendar, settlement: date, ytm) -> PriceResult:
    return price_flows(spec, cash_flows(spec, build_schedule(spec, calendar)), settlement, ytm)


def resolve_settlement(calendar: HolidayCalendar, evaluation_date: date, settlement_days: int,
                       settlement: date | None = None) -> date:
    """Settlement is what pricing depends on. If not given explicitly it is evaluation date
    + settlement_days business days. The evaluation date itself never enters the price."""
    if settlement is not None:
        return settlement
    return calendar.add_business_days(evaluation_date, settlement_days)
