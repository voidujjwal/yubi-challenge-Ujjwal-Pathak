"""Hypothesis strategies for random bonds, settlement dates and yields."""

from datetime import date, timedelta
from decimal import Decimal

from hypothesis import strategies as st

from bondengine.calendar import BusinessDayConvention
from bondengine.daycount import DayCount
from bondengine.instruments import CouponRule
from conftest import make_spec


@st.composite
def bonds(draw, day_counts=tuple(DayCount), max_years=40):
    issue = draw(st.dates(date(2000, 1, 1), date(2040, 12, 31)))
    tenor = draw(st.integers(1, 365 * max_years))
    return make_spec(
        coupon_rate=str(Decimal(draw(st.integers(0, 1500))) / 10000),   # 0% .. 15%
        issue_date=issue,
        maturity_date=issue + timedelta(days=tenor),
        frequency=draw(st.sampled_from([1, 2, 4, 12])),
        day_count=draw(st.sampled_from(list(day_counts))),
        business_day_convention=draw(st.sampled_from(list(BusinessDayConvention))),
        end_of_month=draw(st.booleans()),
        coupon_rule=draw(st.sampled_from(list(CouponRule))),
    )


@st.composite
def regular_bonds(draw, day_counts=tuple(DayCount), max_periods=60):
    """Bonds with NO stub: issue is put exactly on the grid by stepping back from maturity.
    (Building maturity = issue + n months instead does not round-trip: 29 Nov + 3m clamps to
    28 Feb, and the grid back from 28 Feb lands on 28 Nov, creating a 1-day stub.)"""
    from bondengine.dates import add_months, is_end_of_month
    maturity = draw(st.dates(date(2001, 1, 1), date(2070, 12, 31)))
    frequency = draw(st.sampled_from([1, 2, 4, 12]))
    n = draw(st.integers(1, max_periods))
    eom = draw(st.booleans())
    issue = add_months(maturity, -n * (12 // frequency), eom and is_end_of_month(maturity))
    return make_spec(
        coupon_rate=str(Decimal(draw(st.integers(0, 1500))) / 10000),
        issue_date=issue, maturity_date=maturity, frequency=frequency, end_of_month=eom,
        day_count=draw(st.sampled_from(list(day_counts))),
        business_day_convention=draw(st.sampled_from(list(BusinessDayConvention))),
        coupon_rule=draw(st.sampled_from(list(CouponRule))),
    )


def settlements(spec):
    """A settlement date in [issue, maturity)."""
    days = (spec.maturity_date - spec.issue_date).days
    return st.integers(0, days - 1).map(lambda k: spec.issue_date + timedelta(days=k))


# -5% .. 30%, in whole hundredths of a basis point, as Decimal
yields = st.integers(-500_00, 3000_00).map(lambda n: Decimal(n) / 1_000_000)
