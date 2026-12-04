"""Pricing edge cases: special yields, settlement placement, maturities, payment rolls."""

from datetime import date
from decimal import Decimal

import pytest

from bondengine.calendar import WEEKENDS_ONLY, BusinessDayConvention as BDC
from bondengine.cashflows import accrued_interest, cash_flows, remaining_flows
from bondengine.decimal_ctx import quantize
from bondengine.errors import InvalidMarketDataError, SettlementError
from bondengine.pricing import dirty_price_unrounded, price_flows, price_from_yield
from bondengine.schedule import build_schedule
from conftest import make_spec


def flows_of(spec, cal=WEEKENDS_ONLY):
    return cash_flows(spec, build_schedule(spec, cal))


SPEC = make_spec(calendar="WEEKENDS_ONLY")   # 5% semi ISMA, 15 Jun 2020 -> 15 Jun 2025


def test_zero_yield_price_is_sum_of_remaining_flows():
    settle = date(2023, 9, 1)
    flows = flows_of(SPEC)
    expected = sum(cf.amount for cf in remaining_flows(flows, settle))
    assert price_flows(SPEC, flows, settle, "0").dirty == quantize(expected)


def test_negative_yield_prices_above_undiscounted_flows():
    settle = date(2023, 9, 1)
    flows = flows_of(SPEC)
    undiscounted = sum(cf.amount for cf in remaining_flows(flows, settle))
    assert dirty_price_unrounded(SPEC, flows, settle, Decimal("-0.005")) > undiscounted


def test_settlement_on_coupon_date_excludes_that_coupon_and_has_no_accrued():
    flows = flows_of(SPEC)
    settle = date(2023, 6, 15)
    assert accrued_interest(SPEC, flows, settle) == 0
    assert remaining_flows(flows, settle)[0].period.accrual_end == date(2023, 12, 15)


def test_settlement_on_issue_date_is_allowed():
    assert price_from_yield(SPEC, WEEKENDS_ONLY, date(2020, 6, 15), "0.05").accrued == 0


@pytest.mark.parametrize("settle", [date(2020, 6, 14), date(2025, 6, 15), date(2025, 6, 16)])
def test_settlement_outside_issue_maturity_raises(settle):
    with pytest.raises(SettlementError):
        price_from_yield(SPEC, WEEKENDS_ONLY, settle, "0.05")


@pytest.mark.parametrize("ytm", ["-2", "-2.5", "abc", "NaN", 0.05])
def test_unusable_yield_raises(ytm):
    with pytest.raises(InvalidMarketDataError):
        price_from_yield(SPEC, WEEKENDS_ONLY, date(2023, 9, 1), ytm)


def test_very_short_one_day_to_maturity():
    r = price_from_yield(SPEC, WEEKENDS_ONLY, date(2025, 6, 14), "0.05")
    # Final period 15 Dec 2024 -> 15 Jun 2025 = 182 days; 181 accrued, 1 left.
    #   Accrued = 5 * 181/364 ; Dirty = 102.5 * 1.025^(-1/182) = 102.4860943895...
    assert r.accrued == quantize(Decimal(5) * 181 / 364)
    assert r.dirty == quantize(Decimal("102.5") * Decimal("1.025") ** (Decimal(-1) / 182))


def test_very_long_fifty_year_monthly_bond():
    spec = make_spec(issue_date="2025-01-31", maturity_date="2075-01-31", frequency=12,
                     end_of_month=True, calendar="WEEKENDS_ONLY")
    assert len(flows_of(spec)) == 600
    r = price_from_yield(spec, WEEKENDS_ONLY, date(2025, 3, 3), "0.07")
    assert Decimal(50) < r.clean < Decimal(100)        # coupon 5% < yield 7% -> discount


def test_zero_coupon_never_accrues():
    spec = make_spec(coupon_rate="0", calendar="WEEKENDS_ONLY")
    flows = flows_of(spec)
    assert all(cf.coupon == 0 for cf in flows) and flows[-1].principal == 100
    assert accrued_interest(spec, flows, date(2023, 9, 1)) == 0


def test_act_365f_accrual_across_leap_day():
    # 1 Feb 2024 -> 1 Mar 2024 is 29 days (includes 29 Feb): accrued = 100 * 0.05 * 29/365.
    spec = make_spec(issue_date="2024-02-01", maturity_date="2026-02-01", frequency=1,
                     day_count="ACT_365F", calendar="WEEKENDS_ONLY")
    got = accrued_interest(spec, flows_of(spec), date(2024, 3, 1))
    assert quantize(got) == quantize(Decimal(5) * 29 / 365)


@pytest.mark.parametrize("bdc", list(BDC))
def test_payment_roll_changes_dates_but_not_amounts_or_price(bdc, calendars):
    # 15 Jun 2025 is a Sunday and 15 Aug is a SAMPLE holiday: payment dates move under every
    # convention except UNADJUSTED, but coupons, accrued and price are identical.
    cal = calendars["SAMPLE"]
    base = make_spec(maturity_date="2030-08-15", business_day_convention="UNADJUSTED")
    rolled = make_spec(maturity_date="2030-08-15", business_day_convention=bdc)
    fb, fr = flows_of(base, cal), flows_of(rolled, cal)
    assert [cf.coupon for cf in fb] == [cf.coupon for cf in fr]
    settle = date(2025, 9, 1)
    assert price_flows(base, fb, settle, "0.06") == price_flows(rolled, fr, settle, "0.06")
    if bdc is not BDC.UNADJUSTED:
        assert any(a.period.payment_date != b.period.payment_date for a, b in zip(fb, fr))


def test_buyer_settling_the_day_after_a_rolled_coupon_pays_one_day_accrued(calendars):
    # Coupon dated Sunday 15 Jun 2025 is PAID Monday 16 Jun. A buyer settling on the 16th does
    # not get it (coupon date 15th <= settlement) and owes exactly one day of accrued interest.
    spec = make_spec(maturity_date="2030-06-15", business_day_convention="FOLLOWING")
    flows = flows_of(spec, calendars["SAMPLE"])
    settle = date(2025, 6, 16)
    assert remaining_flows(flows, settle)[0].period.accrual_end == date(2025, 12, 15)
    # Period 15 Jun -> 15 Dec 2025 is 183 days: accrued = 5 * 1/366
    assert quantize(accrued_interest(spec, flows, settle)) == quantize(Decimal(5) / 366)


def test_quantize_keeps_the_engine_traps_and_leaves_the_engine_context_clean():
    from decimal import Decimal, InvalidOperation
    from bondengine.decimal_ctx import ENGINE_CONTEXT, quantize
    assert quantize(Decimal("2.00000000005")) == Decimal("2.0000000000")      # half-even
    assert quantize(Decimal("2.00000000015")) == Decimal("2.0000000002")
    with pytest.raises(InvalidOperation):          # 1e30 at 10 decimals needs 41 > 34 digits
        quantize(Decimal("1e30"))
    assert not any(ENGINE_CONTEXT.flags.values())
