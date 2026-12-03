"""Day-count golden values (worked by hand) and invariants."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from hypothesis import given, settings, strategies as st

from bondengine.daycount import DayCount as DC, thirty_360_us_days, year_fraction
from bondengine.decimal_ctx import engine_context
from bondengine.errors import InvalidDateError, UnknownConventionError
from bondengine.schedule import build_schedule
from conftest import make_spec


def frac(n, d):
    with engine_context():
        return Decimal(n) / Decimal(d)


# ---------- golden values ----------

def test_act_360():
    # 15 Jan 2025 -> 15 Jul 2025: Jan 16 + Feb 28 + Mar 31 + Apr 30 + May 31 + Jun 30 + Jul 15 = 181
    assert year_fraction(DC.ACT_360, date(2025, 1, 15), date(2025, 7, 15)) == frac(181, 360)


def test_act_365f_ignores_leap_day():
    # 1 Jan 2024 -> 1 Jan 2025 = 366 actual days (leap year), still over 365.
    assert year_fraction(DC.ACT_365F, date(2024, 1, 1), date(2025, 1, 1)) == frac(366, 365)


@pytest.mark.parametrize("start, end, days, why", [
    (date(2025, 1, 15), date(2025, 7, 15), 180, "6 months x 30"),
    (date(2025, 1, 31), date(2025, 3, 31), 60, "D1 31->30 (rule 4); D2 31 and D1>=30 -> 30 (rule 3)"),
    (date(2025, 3, 15), date(2025, 3, 31), 16, "D1=15 < 30 so D2 stays 31"),
    (date(2025, 2, 28), date(2025, 8, 31), 180, "D1 last-Feb -> 30 (rule 2); then D2 31 -> 30 (rule 3)"),
    (date(2024, 2, 29), date(2025, 2, 28), 360, "both last-Feb: D2 -> 30 (rule 1), D1 -> 30 (rule 2)"),
    (date(2024, 2, 28), date(2024, 3, 31), 33, "28 Feb 2024 is NOT last-Feb (leap): D2 stays 31"),
])
def test_thirty_360_us(start, end, days, why):
    assert thirty_360_us_days(start, end) == days, why
    assert year_fraction(DC.THIRTY_360_US, start, end) == frac(days, 360)


def test_isma_regular_period_partial():
    # Period 15 Jan -> 15 Jul 2025 has 181 days, semiannual. Settle 1 Apr: 76 days accrued.
    # 76 / (2 * 181) = 76/362
    refs = (date(2025, 1, 15), date(2025, 7, 15))
    assert year_fraction(DC.ACT_ACT_ISMA, date(2025, 1, 15), date(2025, 4, 1), refs, 2) == frac(76, 362)


def test_isma_full_regular_period_is_exactly_one_over_frequency():
    refs = (date(2025, 1, 15), date(2025, 7, 15))
    assert year_fraction(DC.ACT_ACT_ISMA, *refs, refs, 2) == Decimal("0.5")


def test_isma_short_stub():
    # Issue 1 Mar 2020, first coupon 15 Jun 2020, notional period 15 Dec 2019 -> 15 Jun 2020 (183 days).
    # Stub = 106 days -> 106 / (2 * 183) = 106/366
    refs = (date(2019, 12, 15), date(2020, 6, 15))
    assert year_fraction(DC.ACT_ACT_ISMA, date(2020, 3, 1), date(2020, 6, 15), refs, 2) == frac(106, 366)


def test_isma_long_stub_splits_into_quasi_periods():
    # Issue 1 Mar 2020, first coupon 15 Dec 2020.
    # Piece 1: 1 Mar -> 15 Jun 2020 = 106 days of a 183-day quasi period -> 106/366
    # Piece 2: 15 Jun -> 15 Dec 2020 = a full 183-day quasi period         -> 1/2
    refs = (date(2019, 12, 15), date(2020, 6, 15), date(2020, 12, 15))
    got = year_fraction(DC.ACT_ACT_ISMA, date(2020, 3, 1), date(2020, 12, 15), refs, 2)
    with engine_context():
        assert got == frac(106, 366) + Decimal("0.5")


def test_coupon_fraction_unchanged_when_payment_date_rolls(calendars):
    # 15 Jun 2025 is a Sunday: payment moves to the 16th, but the accrual fraction of that
    # period and the next stays exactly 0.5 (accrual is on unadjusted dates).
    spec = make_spec(maturity_date="2030-06-15", business_day_convention="FOLLOWING")
    periods = build_schedule(spec, calendars["SAMPLE"])
    moved = [p for p in periods if p.payment_date != p.accrual_end]
    assert moved, "expected at least one rolled payment date"
    for p in periods:
        assert year_fraction(DC.ACT_ACT_ISMA, p.accrual_start, p.accrual_end, p.ref_dates, 2) == Decimal("0.5")


# ---------- errors ----------

def test_reversed_dates_rejected():
    with pytest.raises(InvalidDateError):
        year_fraction(DC.ACT_360, date(2025, 2, 1), date(2025, 1, 1))


def test_isma_without_reference_period_rejected():
    with pytest.raises(InvalidDateError):
        year_fraction(DC.ACT_ACT_ISMA, date(2025, 1, 1), date(2025, 2, 1))


def test_unknown_day_count_name():
    with pytest.raises(UnknownConventionError):
        DC.parse("ACT/ACT ISDA")


# ---------- invariants ----------

dates_ = st.dates(date(1990, 1, 1), date(2080, 12, 31))


@settings(max_examples=300, deadline=None)
@given(a=dates_, gap1=st.integers(0, 4000), gap2=st.integers(0, 4000),
       dc=st.sampled_from([DC.ACT_360, DC.ACT_365F]))
def test_actual_conventions_are_additive(a, gap1, gap2, dc):
    # Not bit-exact: 1/365 + 1/365 rounds differently from 2/365 in the 34th digit.
    # Additive to within 1e-32 (a few units in the last place of a 34-digit value).
    b, c = a + timedelta(days=gap1), a + timedelta(days=gap1 + gap2)
    with engine_context():
        lhs = year_fraction(dc, a, b) + year_fraction(dc, b, c)
        assert abs(lhs - year_fraction(dc, a, c)) <= Decimal("1e-32")


@settings(max_examples=300, deadline=None)
@given(start=dates_, months=st.sampled_from([1, 3, 6, 12]), data=st.data())
def test_isma_is_linear_in_days_within_a_period(start, months, data):
    # Accrual under ACT/ACT ISMA grows by the same amount every day of a period:
    # fraction(start, start + k) == k / (f * period_days) for all k.
    from bondengine.dates import add_months
    end = add_months(start, months)
    f, n = 12 // months, (end - start).days
    k = data.draw(st.integers(0, n))
    got = year_fraction(DC.ACT_ACT_ISMA, start, start + timedelta(days=k), (start, end), f)
    assert got == frac(k, f * n)
