"""Cross-check against QuantLib, used ONLY here as an independent oracle.

Tolerance: day counts must match to a RELATIVE 1e-15. QuantLib returns a double (~16
significant digits), so a fraction near 36 years carries ~7e-15 of float error; an absolute
tolerance would flag pure float rounding as a mismatch. Observed worst case: 1.9e-16 relative.
Inputs come from a seeded RNG so failures are reproducible.
"""

import random
from datetime import date, timedelta
from decimal import Decimal

import pytest

ql = pytest.importorskip("QuantLib")

from bondengine.dates import add_months, days_in_month
from bondengine.daycount import DayCount as DC, year_fraction

SEED = 20261204
N = 3000
REL_TOL = Decimal("1e-15")


def close(ours: Decimal, theirs: float) -> bool:
    theirs = Decimal(repr(theirs))
    return abs(ours - theirs) <= REL_TOL * max(Decimal(1), abs(theirs))


def qd(d: date):
    return ql.Date(d.day, d.month, d.year)


def random_date(rng):
    d = date(1995, 1, 1) + timedelta(days=rng.randrange(0, 365 * 60))
    if rng.random() < 0.3:  # bias towards month-ends, where 30/360 rules bite
        d = d.replace(day=days_in_month(d.year, d.month))
    return d


def random_pairs():
    rng = random.Random(SEED)
    for _ in range(N):
        a, b = random_date(rng), random_date(rng)
        yield (a, b) if a <= b else (b, a)


ORACLES = {
    DC.ACT_360: ql.Actual360(),
    DC.ACT_365F: ql.Actual365Fixed(),
    DC.THIRTY_360_US: ql.Thirty360(ql.Thirty360.USA),
}


@pytest.mark.parametrize("dc", list(ORACLES))
def test_simple_day_counts_match_quantlib(dc):
    mismatches = []
    for a, b in random_pairs():
        ours = year_fraction(dc, a, b)
        theirs = ORACLES[dc].yearFraction(qd(a), qd(b))
        if not close(ours, theirs):
            mismatches.append((a, b, ours, theirs))
    assert not mismatches, f"{len(mismatches)} mismatches, first: {mismatches[:5]}"


@pytest.mark.parametrize("a, b", [
    # The February / 31st edge cases from the golden tests, checked against QuantLib too:
    # the order the 30/360 US rules are applied in matters for exactly these.
    (date(2025, 1, 31), date(2025, 3, 31)),
    (date(2025, 2, 28), date(2025, 8, 31)),
    (date(2025, 2, 28), date(2025, 3, 31)),
    (date(2024, 2, 29), date(2025, 2, 28)),
    (date(2024, 2, 28), date(2024, 3, 31)),
    (date(2024, 2, 29), date(2024, 3, 31)),
])
def test_thirty_360_us_february_edges_match_quantlib(a, b):
    assert close(year_fraction(DC.THIRTY_360_US, a, b), ORACLES[DC.THIRTY_360_US].yearFraction(qd(a), qd(b)))


def test_isma_matches_quantlib_inside_a_reference_period():
    oracle = ql.ActualActual(ql.ActualActual.ISMA)
    rng = random.Random(SEED + 1)
    for _ in range(N):
        months = rng.choice([1, 3, 6, 12])
        ref_start = random_date(rng)
        ref_end = add_months(ref_start, months)
        n = (ref_end - ref_start).days
        a = ref_start + timedelta(days=rng.randrange(0, n + 1))
        b = a + timedelta(days=rng.randrange(0, (ref_end - a).days + 1))
        ours = year_fraction(DC.ACT_ACT_ISMA, a, b, (ref_start, ref_end), 12 // months)
        theirs = oracle.yearFraction(qd(a), qd(b), qd(ref_start), qd(ref_end))
        assert close(ours, theirs), (a, b, ref_start, ref_end, ours, theirs)


# =====================================================================================
# Bond-level cross-checks: schedule, coupon amounts, accrued interest, price.
#
# Mapping to QuantLib:
#   * Schedule: Backward generation, Unadjusted accrual dates, same EOM flag / first date.
#     Payment dates are adjusted by the FixedRateBond's payment convention + calendar.
#   * Coupon day counter:
#       ACCRUAL_FRACTION -> the bond's day count (ISMA via ActualActual(ISMA, schedule)).
#       FIXED_PER_PERIOD -> ActualActual(ISMA, schedule) for ACT/* bonds: our proration is
#         a ratio of actual days, which is exactly ISMA. For 30/360 only when every quasi
#         period is exactly 360/f 30/360-days (then FIXED == ACCRUAL); otherwise we assert
#         rate/f directly on regular periods.
#   * Price: QuantLib's BondFunctions.cleanPrice with Compounded at the bond frequency and
#     a YIELD day counter of ActualActual(ISMA, schedule) for ACT/* bonds and Thirty360(USA)
#     for 30/360 bonds. ISMA reproduces our w (DSC/E) and exactly 1 per full period. Thirty360
#     does so ONLY when every remaining period has exactly 360/f 30/360-days; otherwise see
#     known difference 6. (An earlier version of this comment claimed Thirty360 always
#     reproduces our period count, and the tests capped 30/360 maturities at the 27th, which
#     hid the cases where it does not.)
#
# KNOWN DIFFERENCES (investigated; all documented in README):
#   1. QuantLib discounts to ADJUSTED payment dates; we discount to unadjusted coupon dates
#      (street convention: a holiday roll does not move the price). Price checks therefore
#      use UNADJUSTED bonds; adjusted payment dates are still checked in the schedule test.
#   2. Coupon entitlement. QuantLib treats a coupon as gone once its PAYMENT date <= settle;
#      we use the COUPON (accrual end) date. They differ only when the payment rolls earlier
#      (PRECEDING / MODIFIED_* at month end) and settlement is in [payment, coupon date).
#      QuantLib then reports 0 accrued; we keep the coupon and its accrued, which keeps our
#      price, accrued and cash flows consistent. Those settlements are excluded below and
#      covered by test_settlement_between_early_payment_and_coupon_date.
#   3. QuantLib limitation: ActualActual(ISMA, schedule) is wrong for a single-period
#      schedule; plain ISMA with the coupon's reference period is used there instead.
#   4. Stub notional start: QuantLib uses first coupon minus one tenor; we use the bond's
#      own regular grid (ICMA quasi-coupon dates). See test_stub_notional_start_follows_the_bond_grid.
#   5. DV01: ours is first order (D_mod x dirty x 1bp). QuantLib's basisPointValue adds the
#      convexity term (C x dirty x bp^2 / 2) and has the opposite sign. See test_risk_measures.
#   6. 30/360 discount time. QuantLib's yield discount time is the day-count year fraction:
#      a period of 29 30/360-days (e.g. 29 Jan -> 28 Feb with maturity on the 29th) counts as
#      29/30 of a monthly period. We count each coupon period as exactly one (street / SIA
#      convention, as in Excel PRICE). Coupon amounts agree; only discounting differs, by up
#      to ~0.3 per 100 on long monthly bonds. test_dirty_price_matches_quantlib reproduces
#      QuantLib's price exactly with its time rule for every such case; pinned in
#      test_known_difference_6_monthly_30_360_maturity_on_the_29th.
# =====================================================================================

from bondengine.calendar import BusinessDayConvention as BDC, HolidayCalendar, load_calendars
from bondengine.cashflows import accrued_interest, cash_flows, remaining_flows
from bondengine.daycount import thirty_360_us_days
from bondengine.decimal_ctx import engine_context, quantize
from bondengine.instruments import BondSpec, CouponRule
from bondengine.pricing import dirty_price_unrounded, flow_times
from bondengine.schedule import build_schedule, grid_date

from conftest import DATA_DIR

N_BONDS = 400
PRICE_TOL = Decimal("1e-9")       # per 100 face, absolute
AMOUNT_REL_TOL = Decimal("1e-12")  # coupon amounts / accrued, relative (QuantLib is double)

QL_BDC = {BDC.UNADJUSTED: ql.Unadjusted, BDC.FOLLOWING: ql.Following,
          BDC.MODIFIED_FOLLOWING: ql.ModifiedFollowing, BDC.PRECEDING: ql.Preceding,
          BDC.MODIFIED_PRECEDING: ql.ModifiedPreceding}
QL_FREQ = {1: ql.Annual, 2: ql.Semiannual, 4: ql.Quarterly, 12: ql.Monthly}
CAL = load_calendars(DATA_DIR / "holidays.json")["SAMPLE"]


def ql_calendar(cal: HolidayCalendar):
    qc = ql.BespokeCalendar(cal.name)
    qc.addWeekend(ql.Saturday)
    qc.addWeekend(ql.Sunday)
    for year in range(1950, 2151):   # must cover every generated bond
        for month, day in cal.fixed_annual:
            qc.addHoliday(ql.Date(day, month, year))
    for d in cal.dates:
        qc.addHoliday(qd(d))
    return qc


QL_CAL = ql_calendar(CAL)


def rel_close(ours: Decimal, theirs: float, tol=AMOUNT_REL_TOL) -> bool:
    theirs = Decimal(repr(theirs))
    return abs(ours - theirs) <= tol * max(Decimal(1), abs(theirs))


def random_bond(rng, *, unadjusted=False):
    frequency = rng.choice([1, 2, 4, 12])
    dc = rng.choice(list(DC))
    maturity = date(2005, 1, 1) + timedelta(days=rng.randrange(0, 365 * 55))
    eom = False
    if rng.random() < 0.3:
        maturity = maturity.replace(day=days_in_month(maturity.year, maturity.month))
        eom = True
    issue = maturity - timedelta(days=rng.randrange(20, 365 * 30))
    fields = dict(bond_id="QL", face="100", coupon_rate=str(Decimal(rng.randrange(0, 1200)) / 10000),
                  issue_date=issue, maturity_date=maturity, frequency=frequency, day_count=dc,
                  business_day_convention=BDC.UNADJUSTED if unadjusted else rng.choice(list(BDC)),
                  calendar="SAMPLE", end_of_month=eom, coupon_rule=rng.choice(list(CouponRule)))
    if not eom and rng.random() < 0.25:
        # Long front stub: first coupon = the SECOND grid date after issue (if it exists).
        probe = BondSpec(**fields)
        k = 0
        while grid_date(probe, k + 1) > issue:
            k += 1
        if k >= 2:
            fields["first_coupon_date"] = grid_date(probe, k - 1)
    return BondSpec(**fields)


def thirty_360_quasi_periods_regular(spec, schedule) -> bool:
    return all(thirty_360_us_days(a, b) == 360 // spec.frequency
               for p in schedule for a, b in zip(p.ref_dates, p.ref_dates[1:]))


def ql_bond(spec):
    sched = ql.Schedule(qd(spec.issue_date), qd(spec.maturity_date), ql.Period(QL_FREQ[spec.frequency]),
                        QL_CAL, ql.Unadjusted, ql.Unadjusted, ql.DateGeneration.Backward,
                        spec.end_of_month,
                        qd(spec.first_coupon_date) if spec.first_coupon_date else ql.Date())
    if len(sched) > 2:
        isma = ql.ActualActual(ql.ActualActual.ISMA, sched)
    else:
        # Known QuantLib limitation: the schedule-based ISMA counter cannot infer the regular
        # period from a single-period schedule (gives 0.3608 instead of 153/362 = 0.4227 for
        # 7 Mar -> 7 Aug 2031). Plain ISMA, fed the coupon's reference period, is correct.
        isma = ql.ActualActual(ql.ActualActual.ISMA)
    bond_dc = {DC.ACT_360: ql.Actual360(), DC.ACT_365F: ql.Actual365Fixed(),
               DC.THIRTY_360_US: ql.Thirty360(ql.Thirty360.USA), DC.ACT_ACT_ISMA: isma}[spec.day_count]
    if spec.coupon_rule is CouponRule.FIXED_PER_PERIOD and spec.day_count is not DC.THIRTY_360_US:
        coupon_dc = isma
    else:
        coupon_dc = bond_dc
    yield_dc = ql.Thirty360(ql.Thirty360.USA) if spec.day_count is DC.THIRTY_360_US else isma
    bond = ql.FixedRateBond(0, 100.0, sched, [float(spec.coupon_rate)], coupon_dc,
                            QL_BDC[spec.business_day_convention], 100.0, qd(spec.issue_date), QL_CAL)
    return bond, yield_dc


def comparable_with_quantlib(spec, schedule) -> bool:
    return not (spec.coupon_rule is CouponRule.FIXED_PER_PERIOD
                and spec.day_count is DC.THIRTY_360_US
                and not thirty_360_quasi_periods_regular(spec, schedule))


def test_schedule_and_coupon_amounts_match_quantlib():
    rng = random.Random(SEED + 2)
    checked = 0
    for _ in range(N_BONDS):
        spec = random_bond(rng)
        schedule = build_schedule(spec, CAL)
        flows = cash_flows(spec, schedule)
        bond, _ = ql_bond(spec)
        coupons = [c for c in map(ql.as_fixed_rate_coupon, bond.cashflows()) if c is not None]
        assert len(coupons) == len(flows), spec
        for ours, c in zip(flows, coupons):
            p = ours.period
            assert (qd(p.accrual_start), qd(p.accrual_end), qd(p.payment_date)) == \
                   (c.accrualStartDate(), c.accrualEndDate(), c.date()), spec
            if p.is_stub and qd(p.ref_dates[-2]) != c.referencePeriodStart():
                # Known difference 4: QuantLib takes a stub's notional start as first coupon
                # minus one tenor; we take the bond's own grid date (ICMA quasi-coupon date).
                # They differ only when the grid day was clamped (maturity on the 29th-31st,
                # no EOM rule). Pinned in test_stub_notional_start_follows_the_bond_grid.
                assert p.ref_dates[-2] == grid_date(spec, len(schedule))
                continue
            if comparable_with_quantlib(spec, schedule):
                assert rel_close(ours.coupon, c.amount()), (spec, p, ours.coupon, c.amount())
            elif not p.is_stub:   # FIXED_PER_PERIOD 30/360 with an irregular 30/360 quasi period
                assert quantize(ours.coupon) == quantize(100 * spec.coupon_rate / spec.frequency)
        checked += 1
    assert checked == N_BONDS


def _between_coupon_and_payment(flows, settle) -> bool:
    """Known difference 2: settle between a coupon date and its rolled payment date, in either
    order. PRECEDING: [payment, coupon) can hold a business day. FOLLOWING: [coupon, payment)
    holds only non-business days (e.g. a Sunday settlement)."""
    return any(min(cf.period.payment_date, cf.period.accrual_end) <= settle
               < max(cf.period.payment_date, cf.period.accrual_end) for cf in flows)


def test_accrued_interest_matches_quantlib():
    rng = random.Random(SEED + 3)
    compared = 0
    for _ in range(N_BONDS):
        spec = random_bond(rng)
        schedule = build_schedule(spec, CAL)
        if not comparable_with_quantlib(spec, schedule):
            continue
        flows = cash_flows(spec, schedule)
        bond, _ = ql_bond(spec)
        for _ in range(5):
            settle = spec.issue_date + timedelta(days=rng.randrange(0, (spec.maturity_date - spec.issue_date).days))
            if _between_coupon_and_payment(flows, settle):
                continue
            ql.Settings.instance().evaluationDate = qd(settle)
            ours = accrued_interest(spec, flows, settle)
            assert rel_close(ours, bond.accruedAmount(qd(settle))), (spec, settle, ours)
            compared += 1
    assert compared > N_BONDS * 3


def quantlib_30_360_times(spec, flows, settle):
    """QuantLib's discount times for a 30/360 yield day counter, re-implemented to test the
    diagnosis of known difference 6 (CashFlows::npv -> getStepwiseDiscountTime): the first
    coupon is (E - A)/360 years, each later coupon adds its period's 30/360 days / 360.
    Converted to coupon periods (x f). Ours counts every coupon period as exactly 1."""
    times, t = [], Decimal(0)
    for k, cf in enumerate(remaining_flows(flows, settle)):
        p = cf.period
        days = thirty_360_us_days(p.accrual_start, p.accrual_end)
        if k == 0:
            days -= thirty_360_us_days(p.accrual_start, settle)
        t += Decimal(days) * spec.frequency / 360
        times.append((cf.amount, t))
    return times


def price_from_times(spec, times, ytm):
    with engine_context():
        base = 1 + ytm / spec.frequency
        return sum(a * base ** -t for a, t in times)


def test_dirty_price_matches_quantlib():
    # Every bond and settlement is compared. Where QuantLib's 30/360 discount times differ from
    # our period count (known difference 6), we assert instead that QuantLib's price equals our
    # flows discounted at QuantLib's own times: the WHOLE gap is the time convention.
    rng = random.Random(SEED + 4)
    worst = worst_gap = Decimal(0)
    explained = 0
    for _ in range(N_BONDS):
        spec = random_bond(rng, unadjusted=True)
        schedule = build_schedule(spec, CAL)
        flows = cash_flows(spec, schedule)
        bond, yield_dc = ql_bond(spec)
        for _ in range(3):
            settle = spec.issue_date + timedelta(days=rng.randrange(0, (spec.maturity_date - spec.issue_date).days))
            ytm = Decimal(rng.randrange(-200, 1500)) / 10000
            if not comparable_with_quantlib(spec, schedule):
                continue    # QuantLib cannot express these coupons; the coupon test asserts rate/f
            ql.Settings.instance().evaluationDate = qd(settle)
            theirs = Decimal(repr(ql.BondFunctions.cleanPrice(bond, float(ytm), yield_dc, ql.Compounded,
                                                              QL_FREQ[spec.frequency], qd(settle))
                                  + bond.accruedAmount(qd(settle))))
            ours = dirty_price_unrounded(spec, flows, settle, ytm)
            if spec.day_count is DC.THIRTY_360_US:
                ql_times = quantlib_30_360_times(spec, flows, settle)
                if [t for _, t in ql_times] != [t for _, t in flow_times(spec, flows, settle)]:
                    model = price_from_times(spec, ql_times, ytm)
                    assert abs(model - theirs) <= PRICE_TOL, (spec, settle, ytm, model, theirs)
                    worst_gap = max(worst_gap, abs(ours - theirs))
                    explained += 1
                    continue
            diff = abs(ours - theirs)
            worst = max(worst, diff)
            assert diff <= PRICE_TOL, (spec, settle, ytm, ours, theirs)
    assert explained > 0
    print(f"worst |dirty - QuantLib| = {worst:.2e} per 100; {explained} cases of known difference 6 "
          f"(largest gap {worst_gap:.4f}), each reproduced exactly by QuantLib's time rule")


def test_known_difference_6_monthly_30_360_maturity_on_the_29th():
    # The review's term sheet: monthly, 30/360 US, maturity on the 29th, no EOM rule. Coupon
    # amounts agree with QuantLib exactly; only discounting differs. Jan 29 -> Feb 28 and
    # Feb 28 -> Mar 29 are 29 30/360-days each, so QuantLib discounts those periods as 29/30 of
    # a period. Street convention (SIA, Excel PRICE, ours) counts each coupon period as one.
    spec = BondSpec(bond_id="KD6", face="100", coupon_rate="0.08", issue_date=date(2024, 3, 29),
                    maturity_date=date(2054, 3, 29), frequency=12, day_count=DC.THIRTY_360_US,
                    business_day_convention=BDC.UNADJUSTED)
    settle, ytm = date(2026, 12, 7), Decimal("0.10")
    flows = cash_flows(spec, build_schedule(spec, CAL))
    bond, yield_dc = ql_bond(spec)
    ql.Settings.instance().evaluationDate = qd(settle)
    for ours_cf, theirs_cf in zip(remaining_flows(flows, settle), bond.cashflows()[-len(remaining_flows(flows, settle)) - 1:]):
        assert rel_close(ours_cf.coupon, theirs_cf.amount())
    theirs = Decimal(repr(ql.BondFunctions.cleanPrice(bond, float(ytm), yield_dc, ql.Compounded,
                                                      ql.Monthly, qd(settle))
                          + bond.accruedAmount(qd(settle))))
    ours = dirty_price_unrounded(spec, flows, settle, ytm)
    assert abs(ours - theirs) > Decimal("0.05")                    # a material difference...
    assert abs(price_from_times(spec, quantlib_30_360_times(spec, flows, settle), ytm)
               - theirs) <= PRICE_TOL                              # ...fully explained
    # and ours is exactly the period-count formula: w = (E - A)/E, then whole periods
    w = flow_times(spec, flows, settle)[0][1]
    assert [t - w for _, t in flow_times(spec, flows, settle)] == list(range(len(remaining_flows(flows, settle))))


def test_settlement_between_early_payment_and_coupon_date():
    # Known difference 2, pinned down. 15 Jun 2025 is a Sunday; PRECEDING pays Fri 13 Jun.
    # Settling Fri 13 Jun: we keep the 15 Jun coupon (entitlement by coupon date) and charge
    # accrued for 15 Dec 2024 -> 13 Jun 2025 = 180 of 182 days. QuantLib says 0 accrued.
    spec = BondSpec(bond_id="KD2", face="100", coupon_rate="0.05", issue_date=date(2020, 6, 15),
                    maturity_date=date(2030, 6, 15), frequency=2, day_count=DC.ACT_ACT_ISMA,
                    business_day_convention=BDC.PRECEDING, calendar="SAMPLE")
    flows = cash_flows(spec, build_schedule(spec, CAL))
    settle = date(2025, 6, 13)
    ours = accrued_interest(spec, flows, settle)
    assert quantize(ours) == quantize(Decimal(5) * 180 / 364)   # 2.4725274725
    bond, _ = ql_bond(spec)
    assert bond.accruedAmount(qd(settle)) == 0.0   # QuantLib's view, recorded for the write-up


def test_stub_notional_start_follows_the_bond_grid():
    # Known difference 4, pinned. Maturity 31 Aug 2051, semiannual, no EOM rule: the regular
    # dates alternate 28 Feb / 31 Aug. The stub 27 Oct 2041 -> 28 Feb 2042 sits in the quasi
    # period 31 Aug 2041 -> 28 Feb 2042 (181 days): coupon = 100 * r * 124 / (2 * 181).
    # QuantLib uses 28 Aug 2041 (= 28 Feb - 6M, 184 days), which is not a date of this bond.
    spec = BondSpec(bond_id="KD4", face="100", coupon_rate="0.0300", issue_date=date(2041, 10, 27),
                    maturity_date=date(2051, 8, 31), frequency=2, day_count=DC.ACT_ACT_ISMA,
                    business_day_convention=BDC.UNADJUSTED)
    stub = cash_flows(spec, build_schedule(spec, CAL))[0]
    assert stub.period.ref_dates == (date(2041, 8, 31), date(2042, 2, 28))
    assert quantize(stub.coupon) == quantize(Decimal(3) * 124 / 362)
    bond, _ = ql_bond(spec)
    assert ql.as_fixed_rate_coupon(bond.cashflows()[0]).referencePeriodStart() == ql.Date(28, 8, 2041)


def known_difference_6(spec, flows, settle) -> bool:
    """QuantLib's 30/360 discount times differ from our period count (see the price test)."""
    return (spec.day_count is DC.THIRTY_360_US
            and [t for _, t in quantlib_30_360_times(spec, flows, settle)]
            != [t for _, t in flow_times(spec, flows, settle)])


def test_yield_from_clean_price_matches_quantlib():
    # Same bonds as the price check. Each engine solves for the yield from the SAME 10-decimal
    # clean quote. Tolerance: 1e-10 on the yield, widened only where the price barely moves
    # with yield (very short bonds), to the yield change worth 1e-9 of price.
    from bondengine.pricing import price_flows
    from bondengine.yield_solver import solve_yield
    rng = random.Random(SEED + 5)
    worst = Decimal(0)
    compared = 0
    while compared < N_BONDS:      # skipped cases are replaced, so coverage stays at N_BONDS
        spec = random_bond(rng, unadjusted=True)
        schedule = build_schedule(spec, CAL)
        flows = cash_flows(spec, schedule)
        bond, yield_dc = ql_bond(spec)
        settle = spec.issue_date + timedelta(days=rng.randrange(0, (spec.maturity_date - spec.issue_date).days))
        if all(t == 0 for _, t in flow_times(spec, flows, settle)):
            continue
        if known_difference_6(spec, flows, settle) or not comparable_with_quantlib(spec, schedule):
            continue
        true_y = Decimal(rng.randrange(-200, 1500)) / 10000
        clean = price_flows(spec, flows, settle, true_y).clean
        ours = solve_yield(spec, flows, settle, clean).ytm
        ql.Settings.instance().evaluationDate = qd(settle)
        theirs = Decimal(repr(ql.BondFunctions.bondYield(
            bond, ql.BondPrice(float(clean), ql.BondPrice.Clean), yield_dc, ql.Compounded,
            QL_FREQ[spec.frequency], qd(settle), 1e-14, 500, 0.05)))
        bp = Decimal("0.0001")
        slope = abs(dirty_price_unrounded(spec, flows, settle, true_y - bp)
                    - dirty_price_unrounded(spec, flows, settle, true_y + bp)) / (2 * bp)
        tol = max(Decimal("1e-10"), Decimal("1e-9") / slope)
        diff = abs(ours - theirs)
        worst = max(worst, diff if tol == Decimal("1e-10") else Decimal(0))
        assert diff <= tol, (spec, settle, clean, ours, theirs, tol)
        compared += 1
    print(f"compared {compared} yields; worst |ytm - QuantLib| (normal-slope bonds) = {worst:.2e}")


def test_risk_measures_match_quantlib():
    # QuantLib's Macaulay / Modified duration, convexity and basis-point value on the same
    # bonds as the price check. Relative tolerance 1e-9 (QuantLib works in doubles).
    from bondengine.analytics import risk_measures_unrounded
    rng = random.Random(SEED + 6)
    worst = Decimal(0)
    compared = 0
    while compared < N_BONDS:      # skipped cases are replaced, so coverage stays at N_BONDS
        spec = random_bond(rng, unadjusted=True)
        schedule = build_schedule(spec, CAL)
        flows = cash_flows(spec, schedule)
        bond, yield_dc = ql_bond(spec)
        settle = spec.issue_date + timedelta(days=rng.randrange(0, (spec.maturity_date - spec.issue_date).days))
        if all(t == 0 for _, t in flow_times(spec, flows, settle)):
            continue
        if known_difference_6(spec, flows, settle) or not comparable_with_quantlib(spec, schedule):
            continue
        y = Decimal(rng.randrange(-200, 1500)) / 10000
        ql.Settings.instance().evaluationDate = qd(settle)
        rate = ql.InterestRate(float(y), yield_dc, ql.Compounded, QL_FREQ[spec.frequency])
        price, mac, mod, conv = risk_measures_unrounded(spec, flows, settle, y)
        theirs = {
            "macaulay": ql.BondFunctions.duration(bond, rate, ql.Duration.Macaulay, qd(settle)),
            "modified": ql.BondFunctions.duration(bond, rate, ql.Duration.Modified, qd(settle)),
            "convexity": ql.BondFunctions.convexity(bond, rate, qd(settle)),
            # Known difference 5: QuantLib's basisPointValue is the SECOND-order price change for
            # +1bp, -(D_mod P bp) + C P bp^2 / 2. Our DV01 is first order, D_mod P bp (spec). We
            # compare QuantLib with our DV01 minus that convexity term (observed match ~4e-14).
            "dv01_second_order": -ql.BondFunctions.basisPointValue(bond, rate, qd(settle)),
        }
        ours = {"macaulay": mac, "modified": mod, "convexity": conv,
                "dv01_second_order": (mod * price * Decimal("0.0001")
                                      - conv * price * Decimal("0.0001") ** 2 / 2)}
        for name in ours:
            t = Decimal(repr(theirs[name]))
            rel = abs(ours[name] - t) / max(Decimal(1), abs(t))
            worst = max(worst, rel)
            assert rel <= Decimal("1e-9"), (name, spec, settle, y, ours[name], t)
        compared += 1
    print(f"compared {compared} bonds x 4 measures; worst relative diff = {worst:.2e}")
