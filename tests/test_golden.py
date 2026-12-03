"""Golden-value bonds, each worked by hand below.

Method for every bond (street convention, per 100 face):
    v = 1 / (1 + y/f)
    w = (days or 30/360-days from settlement to next coupon) / (same, for the coupon period)
    Dirty = sum_k CF_k * v^(w + k - 1)
    Accrued = 100 * rate * (fraction of the year accrued, per the day count)
Expected values were produced by an independent calculator (exact fractions typed from the
day counts below, powers evaluated at 60 digits), NOT by the engine, then rounded to 1e-10.
"""

from decimal import Decimal

import pytest

from bondengine.calendar import WEEKENDS_ONLY
from bondengine.cashflows import cash_flows
from bondengine.pricing import price_from_yield
from bondengine.schedule import build_schedule
from conftest import make_spec

Q = Decimal("1e-10")


def q(text):
    return Decimal(text).quantize(Q)


GOLDEN = [
    pytest.param(
        # G1  ACT/ACT ISMA, 5% semiannual, 15 Jun 2020 -> 15 Jun 2025; settle 1 Sep 2023, y = 6%.
        # Period 15 Jun 2023 -> 15 Dec 2023 = 183 days. Accrued 78 days, 105 days to next coupon.
        #   Accrued = 5 * 78/366                          = 1.06557377049180
        #   w = 105/183, v = 1/1.03, flows 2.5, 2.5, 2.5, 102.5
        #   Dirty = v^w * (2.5 + 2.5v + 2.5v^2 + 102.5v^3) = 99.38574046086390
        dict(coupon_rate="0.05", issue_date="2020-06-15", maturity_date="2025-06-15", frequency=2,
             day_count="ACT_ACT_ISMA"),
        "2023-09-01", "0.06", "99.38574046086390", "1.06557377049180", id="G1-ACT_ACT_ISMA"),
    pytest.param(
        # G2  ACT/360, 4% quarterly, 15 Jan 2024 -> 15 Jan 2025; settle 1 Aug 2024, y = 5%.
        # Coupons vary with period length (ACCRUAL_FRACTION):
        #   15 Jul -> 15 Oct 2024 = 92 days -> 4 * 92/360 = 1.02222...
        #   15 Oct 2024 -> 15 Jan 2025 = 92 days -> 1.02222... + 100
        #   Accrued = 4 * 17/360 = 0.18888888888889 (15 Jul -> 1 Aug = 17 days)
        #   w = 75/92, v = 1/1.0125
        #   Dirty = v^w * (1.0222.. + 101.0222.. v) = 99.78162856077897
        dict(coupon_rate="0.04", issue_date="2024-01-15", maturity_date="2025-01-15", frequency=4,
             day_count="ACT_360"),
        "2024-08-01", "0.05", "99.78162856077897", "0.18888888888889", id="G2-ACT_360"),
    pytest.param(
        # G3  ACT/365F, 3% annual, 10 Mar 2023 -> 10 Mar 2026; settle 10 Jun 2024, y = 4%.
        # Period 10 Mar 2024 -> 10 Mar 2025 = 365 days -> coupon exactly 3 (no 29 Feb inside).
        #   Accrued = 3 * 92/365 = 0.75616438356164 (10 Mar -> 10 Jun = 92 days)
        #   w = 273/365, v = 1/1.04, flows 3, 103
        #   Dirty = v^w * (3 + 103v) = 99.08864680518151
        dict(coupon_rate="0.03", issue_date="2023-03-10", maturity_date="2026-03-10", frequency=1,
             day_count="ACT_365F"),
        "2024-06-10", "0.04", "99.08864680518151", "0.75616438356164", id="G3-ACT_365F"),
    pytest.param(
        # G4a 30/360 US, 6% semi, EOM, 31 Aug 2025 -> 28 Feb 2027; settle 15 Apr 2026, y = 6%.
        # 30/360 lengths: 31 Aug -> 28 Feb = 178 (D1 31->30, D2 = 28), 28 Feb -> 31 Aug = 180.
        # ACCRUAL_FRACTION: last coupon = 6 * 178/360 = 2.9666..; middle coupon 3.
        #   Accrued: A = 30/360 days 28 Feb -> 15 Apr = 45 (D1 last-Feb -> 30; 60 - 15 = 45)
        #            = 6 * 45/360 = 0.75
        #   E = 180 (28 Feb -> 31 Aug: D1 -> 30, then D2 31 -> 30), DSC = E - A = 135, w = 135/180.
        #   (Counting 15 Apr -> 31 Aug directly would give 136, since D1 = 15 keeps D2 = 31:
        #    A + DSC = 181 != E. That is why the engine defines DSC = E - A; see README.)
        #   Dirty = v^w * (3 + 102.9666.. v), v = 1/1.03 = 100.71005427075166
        dict(coupon_rate="0.06", issue_date="2025-08-31", maturity_date="2027-02-28", frequency=2,
             day_count="THIRTY_360_US", end_of_month=True),
        "2026-04-15", "0.06", "100.71005427075166", "0.75", id="G4a-30_360_accrual"),
    pytest.param(
        # G4b same bond, FIXED_PER_PERIOD: every regular coupon is exactly 6/2 = 3.
        #   Accrued = 3 * 45/180 = 0.75 ; w = 135/180 ; Dirty = v^w * (3 + 103v) = 100.74170717777330
        dict(coupon_rate="0.06", issue_date="2025-08-31", maturity_date="2027-02-28", frequency=2,
             day_count="THIRTY_360_US", end_of_month=True, coupon_rule="FIXED_PER_PERIOD"),
        "2026-04-15", "0.06", "100.74170717777330", "0.75", id="G4b-30_360_fixed"),
    pytest.param(
        # G5  Short front stub, ACT/ACT ISMA, 7.25% semi, 1 Mar 2025 -> 15 Jun 2027; settle 1 Apr 2025, y=7%.
        # Notional period 15 Dec 2024 -> 15 Jun 2025 = 182 days; stub 1 Mar -> 15 Jun = 106 days.
        #   Stub coupon = 7.25 * 106/364 ; regular coupons 3.625
        #   Accrued = 7.25 * 31/364 = 0.61744505494505 ; w = 75/182, v = 1/1.035
        #   Dirty = 101.12657668401204
        dict(coupon_rate="0.0725", issue_date="2025-03-01", maturity_date="2027-06-15", frequency=2,
             day_count="ACT_ACT_ISMA"),
        "2025-04-01", "0.07", "101.12657668401204", "0.61744505494505", id="G5-short-stub"),
    pytest.param(
        # G6  Long front stub, ACT/ACT ISMA, 6% semi, first coupon 15 Dec 2025; settle 1 Apr 2025, y=5%.
        #   Stub coupon = 6 * (106/364 + 1/2) = 4.7472527..  (QuantLib gives the same: 4.747252747)
        #   Accrued = 6 * 31/364 = 0.51098901098901
        #   w = 75/182 + 1 (one more full quasi period before the first coupon), v = 1/1.025
        #   Dirty = 102.53693015482700
        dict(coupon_rate="0.06", issue_date="2025-03-01", maturity_date="2027-06-15", frequency=2,
             day_count="ACT_ACT_ISMA", first_coupon_date="2025-12-15"),
        "2025-04-01", "0.05", "102.53693015482700", "0.51098901098901", id="G6-long-stub"),
    pytest.param(
        # G7  Zero coupon, ACT/ACT ISMA, annual compounding, 15 Jan 2024 -> 15 Jan 2029;
        # settle 15 Jul 2026, y = 4%. Quasi period 15 Jan 2026 -> 15 Jan 2027 = 365 days.
        #   w = 184/365 ; Dirty = 100 * v^(w + 2), v = 1/1.04 = 90.64558408293725 ; Accrued = 0
        dict(coupon_rate="0", issue_date="2024-01-15", maturity_date="2029-01-15", frequency=1,
             day_count="ACT_ACT_ISMA"),
        "2026-07-15", "0.04", "90.64558408293725", "0", id="G7-zero-coupon"),
]


@pytest.mark.parametrize("fields, settle, ytm, dirty, accrued", GOLDEN)
def test_golden_price(fields, settle, ytm, dirty, accrued):
    from bondengine.dates import parse_date
    spec = make_spec(business_day_convention="UNADJUSTED", calendar="WEEKENDS_ONLY", **fields)
    result = price_from_yield(spec, WEEKENDS_ONLY, parse_date(settle), ytm)
    assert result.dirty == q(dirty)
    assert result.accrued == q(accrued)
    assert result.clean + result.accrued == result.dirty


def test_golden_g4_coupon_rules_differ_only_on_the_178_day_period():
    fields = dict(coupon_rate="0.06", issue_date="2025-08-31", maturity_date="2027-02-28", frequency=2,
                  day_count="THIRTY_360_US", end_of_month=True, business_day_convention="UNADJUSTED")
    accrual = cash_flows(s := make_spec(**fields), build_schedule(s, WEEKENDS_ONLY))
    fixed = cash_flows(s := make_spec(coupon_rule="FIXED_PER_PERIOD", **fields), build_schedule(s, WEEKENDS_ONLY))
    assert [cf.coupon for cf in fixed] == [Decimal(3)] * 3
    # 31 Aug -> 28 Feb counts 178 days under 30/360, so ACCRUAL_FRACTION pays 6 * 178/360.
    assert [cf.coupon.quantize(Q) for cf in accrual] == [q("2.9666666667"), q("3"), q("2.9666666667")]


def test_matches_microsoft_excel_price_documented_example():
    # External reference (Microsoft's PRICE / DAX PRICE documentation): settlement 15 Feb 2008,
    # maturity 15 Nov 2017, 5.75% semiannual, yield 6.5%, 30/360 US (basis 0), redemption 100.
    # Documented clean price: 94.6343616213221. Settlement and coupon dates are on the 15th, so
    # the DSC definition (direct vs E - A) does not matter here: A = 90, DSC = 90, E = 180.
    from datetime import date
    spec = make_spec(coupon_rate="0.0575", issue_date="2007-11-15", maturity_date="2017-11-15",
                     frequency=2, day_count="THIRTY_360_US", business_day_convention="UNADJUSTED",
                     calendar="WEEKENDS_ONLY")
    assert price_from_yield(spec, WEEKENDS_ONLY, date(2008, 2, 15), "0.065").clean == q("94.6343616213221")
