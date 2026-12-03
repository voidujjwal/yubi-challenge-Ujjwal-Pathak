from datetime import date, timedelta

import pytest
from hypothesis import given, settings, strategies as st

from bondengine.calendar import BusinessDayConvention as BDC
from bondengine.errors import InvalidBondSpecError
from bondengine.schedule import build_schedule
from conftest import make_spec


def coupon_dates(periods):
    return [p.accrual_end for p in periods]


def test_regular_semiannual(calendars):
    periods = build_schedule(make_spec(), calendars["SAMPLE"])
    assert len(periods) == 10
    assert periods[0].accrual_start == date(2020, 6, 15)
    assert periods[0].ref_dates == (date(2020, 6, 15), date(2020, 12, 15))
    assert not any(p.is_stub for p in periods)
    assert periods[-1].accrual_end == date(2025, 6, 15)


def test_short_front_stub(calendars):
    # Issue 1 Mar 2020, grid ...15 Dec 2019, 15 Jun 2020... -> short stub to 15 Jun 2020.
    periods = build_schedule(make_spec(issue_date="2020-03-01"), calendars["SAMPLE"])
    stub = periods[0]
    assert stub.is_stub
    assert (stub.accrual_start, stub.accrual_end) == (date(2020, 3, 1), date(2020, 6, 15))
    assert stub.ref_dates == (date(2019, 12, 15), date(2020, 6, 15))
    assert len(periods) == 11


def test_long_front_stub(calendars):
    spec = make_spec(issue_date="2020-03-01", first_coupon_date="2020-12-15")
    stub = build_schedule(spec, calendars["SAMPLE"])[0]
    assert stub.is_stub
    assert (stub.accrual_start, stub.accrual_end) == (date(2020, 3, 1), date(2020, 12, 15))
    # Two quasi-coupon periods cover the long stub.
    assert stub.ref_dates == (date(2019, 12, 15), date(2020, 6, 15), date(2020, 12, 15))


def test_first_coupon_off_grid_rejected(calendars):
    with pytest.raises(InvalidBondSpecError):
        build_schedule(make_spec(issue_date="2020-03-01", first_coupon_date="2020-07-01"),
                       calendars["SAMPLE"])


def test_eom_maturity_feb28_walks_through_leap_feb29(calendars):
    spec = make_spec(issue_date="2024-01-10", maturity_date="2026-02-28", end_of_month=True,
                     business_day_convention="UNADJUSTED")
    assert coupon_dates(build_schedule(spec, calendars["SAMPLE"])) == [
        date(2024, 2, 29), date(2024, 8, 31), date(2025, 2, 28), date(2025, 8, 31), date(2026, 2, 28)]


def test_feb28_maturity_without_eom_keeps_day_28(calendars):
    spec = make_spec(issue_date="2024-01-10", maturity_date="2026-02-28", end_of_month=False,
                     business_day_convention="UNADJUSTED")
    assert coupon_dates(build_schedule(spec, calendars["SAMPLE"]))[:2] == [date(2024, 2, 28), date(2024, 8, 28)]


def test_eom_maturity_feb29_quarterly(calendars):
    spec = make_spec(issue_date="2027-01-15", maturity_date="2028-02-29", frequency=4,
                     end_of_month=True, business_day_convention="UNADJUSTED")
    assert coupon_dates(build_schedule(spec, calendars["SAMPLE"])) == [
        date(2027, 2, 28), date(2027, 5, 31), date(2027, 8, 31), date(2027, 11, 30), date(2028, 2, 29)]


def test_payment_moves_but_accrual_dates_do_not(calendars):
    # 15 Jun 2025 is a Sunday. Payment rolls to Monday 16 Jun; accrual still ends on the 15th
    # and the next period still starts on the 15th, so both coupons keep full-period accrual.
    spec = make_spec(maturity_date="2030-06-15", business_day_convention="FOLLOWING")
    periods = build_schedule(spec, calendars["SAMPLE"])
    i = coupon_dates(periods).index(date(2025, 6, 15))
    assert periods[i].payment_date == date(2025, 6, 16)
    assert periods[i + 1].accrual_start == date(2025, 6, 15)


def test_zero_coupon_still_has_quasi_coupon_grid(calendars):
    periods = build_schedule(make_spec(coupon_rate="0"), calendars["SAMPLE"])
    assert len(periods) == 10  # needed by the street price formula to count periods


def test_very_short_bond_single_stub(calendars):
    periods = build_schedule(make_spec(issue_date="2025-05-01", maturity_date="2025-06-15"),
                             calendars["SAMPLE"])
    assert len(periods) == 1 and periods[0].is_stub


# ---- property: structural invariants on random term sheets ----

@st.composite
def random_specs(draw):
    issue = draw(st.dates(date(2000, 1, 1), date(2040, 12, 31)))
    tenor_days = draw(st.integers(1, 365 * 50))
    return make_spec(
        issue_date=issue,
        maturity_date=issue + timedelta(days=tenor_days),
        frequency=draw(st.sampled_from([1, 2, 4, 12])),
        end_of_month=draw(st.booleans()),
        business_day_convention=draw(st.sampled_from(list(BDC))),
    )


@settings(max_examples=300, deadline=None)
@given(spec=random_specs())
def test_schedule_structure(spec, calendars):
    cal = calendars["SAMPLE"]
    periods = build_schedule(spec, cal)
    assert periods[0].accrual_start == spec.issue_date
    assert periods[-1].accrual_end == spec.maturity_date
    for prev, nxt in zip(periods, periods[1:]):
        assert prev.accrual_end == nxt.accrual_start          # contiguous, no gaps
        assert not nxt.is_stub                                 # only the front can be a stub
        assert nxt.ref_dates == (nxt.accrual_start, nxt.accrual_end)
    for p in periods:
        assert p.accrual_start < p.accrual_end
        assert p.ref_dates[0] <= p.accrual_start and p.ref_dates[-1] == p.accrual_end
        if spec.business_day_convention is not BDC.UNADJUSTED:
            assert cal.is_business_day(p.payment_date)
