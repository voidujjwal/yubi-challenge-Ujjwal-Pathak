"""Cash flows and accrued interest, per 100 face.

Nothing here is rounded: values carry the engine's 34 significant digits. Rounding to the
output quantum happens once, in pricing.py, so that clean + accrued = dirty stays exact.

The coupon amount and the accrued interest come from ONE function (coupon_fraction), so the
accrued interest at the end of a period always equals that period's coupon, under either
CouponRule, and is exactly 0 at the start of a period.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .daycount import year_fraction
from .decimal_ctx import engine_context
from .errors import SettlementError
from .instruments import BondSpec, CouponRule
from .schedule import Period

HUNDRED = Decimal(100)


@dataclass(frozen=True)
class CashFlow:
    period: Period
    coupon: Decimal      # per 100 face
    principal: Decimal   # 100 on the final flow, else 0

    @property
    def amount(self) -> Decimal:
        return self.coupon + self.principal


def quasi_periods(spec: BondSpec, start: date, end: date, period: Period) -> Decimal:
    """How many regular coupon periods [start, end] spans, measured with the bond's day count.

    Sum over each quasi-coupon period [a, b] in period.ref_dates of
        DCF(overlap of [start, end] with [a, b]) / DCF(a, b).
    A full regular period gives exactly 1. Used for FIXED_PER_PERIOD coupons and for the
    fractional first period w in the price formula (the market's DSC/E)."""
    total = Decimal(0)
    with engine_context():
        for a, b in zip(period.ref_dates, period.ref_dates[1:]):
            lo, hi = max(start, a), min(end, b)
            if hi <= lo:
                continue
            ref = (a, b)  # each quasi period is its own ISMA reference period
            part = year_fraction(spec.day_count, lo, hi, ref, spec.frequency)
            whole = year_fraction(spec.day_count, a, b, ref, spec.frequency)
            total += part / whole
    return total


def coupon_fraction(spec: BondSpec, start: date, end: date, period: Period) -> Decimal:
    """Fraction of the ANNUAL coupon rate earned from start to end inside `period`."""
    if spec.coupon_rule is CouponRule.ACCRUAL_FRACTION:
        return year_fraction(spec.day_count, start, end, period.ref_dates, spec.frequency)
    with engine_context():
        return quasi_periods(spec, start, end, period) / spec.frequency


def cash_flows(spec: BondSpec, schedule: tuple) -> tuple:
    """All flows of the bond from issue to maturity. Coupon = 100 x rate x coupon_fraction."""
    flows = []
    with engine_context():
        for i, p in enumerate(schedule):
            coupon = HUNDRED * spec.coupon_rate * coupon_fraction(spec, p.accrual_start, p.accrual_end, p)
            principal = HUNDRED if i == len(schedule) - 1 else Decimal(0)
            flows.append(CashFlow(p, coupon, principal))
    return tuple(flows)


def check_settlement(spec: BondSpec, settlement: date) -> None:
    if not (spec.issue_date <= settlement < spec.maturity_date):
        raise SettlementError(
            f"{spec.bond_id}: settlement {settlement} must be in [issue {spec.issue_date}, "
            f"maturity {spec.maturity_date})",
            code="SETTLEMENT_BEFORE_ISSUE" if settlement < spec.issue_date
            else "SETTLEMENT_AT_OR_AFTER_MATURITY")


def remaining_flows(flows: tuple, settlement: date) -> tuple:
    """Flows the buyer receives: those whose (unadjusted) coupon date is after settlement."""
    return tuple(cf for cf in flows if cf.period.accrual_end > settlement)


def accrued_interest(spec: BondSpec, flows: tuple, settlement: date) -> Decimal:
    """Interest accrued from the start of the current period to settlement, per 100 face."""
    check_settlement(spec, settlement)
    return accrued_in_period(spec, remaining_flows(flows, settlement)[0].period, settlement)


def accrued_in_period(spec: BondSpec, current: Period, settlement: date) -> Decimal:
    """Accrued interest per 100 face at `settlement` inside the period `current`."""
    with engine_context():
        return HUNDRED * spec.coupon_rate * coupon_fraction(spec, current.accrual_start, settlement, current)
