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

from .calendar import HolidayCalendar
from .cashflows import accrued_interest, cash_flows, check_settlement, quasi_periods, remaining_flows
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


def flow_times(spec: BondSpec, flows: tuple, settlement: date) -> tuple:
    """The remaining flows as (amount, t) pairs, t = w + k - 1 in coupon periods.
    The price formula, the yield solver and the analytics all discount these same pairs."""
    check_settlement(spec, settlement)
    remaining = remaining_flows(flows, settlement)
    with engine_context():
        w = periods_to_next_coupon(spec, settlement, remaining[0].period)
        return tuple((cf.amount, w + k) for k, cf in enumerate(remaining))


def dirty_price_unrounded(spec: BondSpec, flows: tuple, settlement: date, ytm: Decimal) -> Decimal:
    check_settlement(spec, settlement)
    remaining = remaining_flows(flows, settlement)
    v = discount_factor_per_period(spec, ytm)
    with engine_context():
        w = periods_to_next_coupon(spec, settlement, remaining[0].period)
        discount = v ** w          # the one fractional power; later periods multiply by v
        dirty = Decimal(0)
        for cf in remaining:
            dirty += cf.amount * discount
            discount *= v
    return dirty


def price_flows(spec: BondSpec, flows: tuple, settlement: date, ytm) -> PriceResult:
    """Price pre-built cash flows (lets a batch runner reuse flows across quotes)."""
    ytm = to_rate(ytm)
    dirty = quantize(dirty_price_unrounded(spec, flows, settlement, ytm))
    accrued = quantize(accrued_interest(spec, flows, settlement))
    with engine_context():
        clean = dirty - accrued
    return PriceResult(dirty=dirty, clean=clean, accrued=accrued)


def price_from_yield(spec: BondSpec, calendar: HolidayCalendar, settlement: date, ytm) -> PriceResult:
    return price_flows(spec, cash_flows(spec, build_schedule(spec, calendar)), settlement, ytm)


def resolve_settlement(calendar: HolidayCalendar, evaluation_date: date, settlement_days: int,
                       settlement: date | None = None) -> date:
    """Settlement is what pricing depends on. If not given explicitly it is evaluation date
    + settlement_days business days. The evaluation date itself never enters the price."""
    if settlement is not None:
        return settlement
    return calendar.add_business_days(evaluation_date, settlement_days)
