"""Property-based invariants (Hypothesis) for pricing."""

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

from hypothesis import assume, given, settings, strategies as st

from bondengine.calendar import WEEKENDS_ONLY
from bondengine.cashflows import accrued_interest, cash_flows
from bondengine.decimal_ctx import engine_context
from bondengine.pricing import dirty_price_unrounded, price_flows, resolve_settlement
from bondengine.schedule import build_schedule
from conftest import make_spec
from strategies import bonds, regular_bonds, settlements, yields

SETTINGS = settings(max_examples=200, deadline=None)


def flows_of(spec):
    return cash_flows(spec, build_schedule(spec, WEEKENDS_ONLY))


@SETTINGS
@given(data=st.data(), spec=bonds(), ytm=yields)
def test_clean_plus_accrued_equals_dirty_exactly(data, spec, ytm):
    settle = data.draw(settlements(spec))
    r = price_flows(spec, flows_of(spec), settle, ytm)
    assert r.clean + r.accrued == r.dirty            # exact Decimal equality, no tolerance
    assert r.dirty.as_tuple().exponent == -10 and r.accrued.as_tuple().exponent == -10


@SETTINGS
@given(data=st.data(), spec=bonds(), y1=yields, gap_bp=st.integers(1, 2000))
def test_price_decreases_as_yield_increases(data, spec, y1, gap_bp):
    # Strictly decreasing whenever some flow is more than zero periods away. The one exception
    # is a single remaining flow with w = 0: under 30/360 US, settling on the 30th for a coupon
    # on the 31st is ZERO days away (D2 31 -> 30), so the price is flat in yield. That is the
    # convention's definition (QuantLib's Thirty360.USA also gives 0), not an engine bug.
    from bondengine.cashflows import remaining_flows
    from bondengine.pricing import periods_to_next_coupon
    settle = data.draw(settlements(spec))
    flows = flows_of(spec)
    y2 = y1 + Decimal(gap_bp) / 10000
    p1 = dirty_price_unrounded(spec, flows, settle, y1)
    p2 = dirty_price_unrounded(spec, flows, settle, y2)
    remaining = remaining_flows(flows, settle)
    w = periods_to_next_coupon(spec, settle, remaining[0].period)
    if len(remaining) == 1 and w == 0:
        assert p1 == p2
    else:
        assert p1 > p2


def test_thirty_360_zero_time_to_payment_example():
    # The case Hypothesis found: settle 30 Jan, only payment 31 Jan, 30/360 US -> 0 days away.
    spec = make_spec(coupon_rate="0", issue_date="2000-01-30", maturity_date="2000-01-31",
                     frequency=1, day_count="THIRTY_360_US")
    flows = flows_of(spec)
    for y in ("0", "0.05", "0.30"):
        assert dirty_price_unrounded(spec, flows, date(2000, 1, 30), Decimal(y)) == 100


@SETTINGS
@given(data=st.data(), spec=bonds())
def test_accrued_is_zero_on_every_coupon_date(data, spec):
    flows = flows_of(spec)
    coupon_dates = [cf.period.accrual_end for cf in flows[:-1]]   # exclude maturity
    assume(coupon_dates)
    settle = data.draw(st.sampled_from(coupon_dates))
    assert accrued_interest(spec, flows, settle) == 0


@SETTINGS
@given(data=st.data(), spec=bonds(day_counts=["ACT_ACT_ISMA"]))
def test_isma_accrued_grows_linearly_within_a_regular_period(data, spec):
    # accrued(start + k days) = coupon * k / N for a regular period of N days.
    flows = flows_of(spec)
    regular = [cf for cf in flows if not cf.period.is_stub]
    assume(regular)
    cf = data.draw(st.sampled_from(regular))
    n = (cf.period.accrual_end - cf.period.accrual_start).days
    k = data.draw(st.integers(0, n - 1))
    got = accrued_interest(spec, flows, cf.period.accrual_start + timedelta(days=k))
    with engine_context():
        assert abs(got - cf.coupon * k / n) <= Decimal("1e-30")


@SETTINGS
@given(data=st.data(), spec=bonds())
def test_accrued_at_period_end_equals_the_coupon(data, spec):
    # One function produces both, so accrued just before the coupon date plus the last day
    # equals the coupon. Checked directly: coupon_fraction over the whole period.
    from bondengine.cashflows import coupon_fraction
    cf = data.draw(st.sampled_from(flows_of(spec)))
    p = cf.period
    with engine_context():
        assert 100 * spec.coupon_rate * coupon_fraction(spec, p.accrual_start, p.accrual_end, p) == cf.coupon


@SETTINGS
@given(spec=regular_bonds(max_periods=1), fixed_rule=st.booleans())
def test_par_when_coupon_equals_yield_single_regular_period(spec, fixed_rule):
    # One regular period, settle at its start. Under FIXED_PER_PERIOD (any day count) or
    # ACT/ACT ISMA the single flow is 100 + 100c/f, discounted one full period at (1 + c/f)
    # -> exactly 100.
    from dataclasses import replace
    from bondengine.daycount import DayCount
    from bondengine.instruments import CouponRule
    if fixed_rule:
        spec = replace(spec, coupon_rule=CouponRule.FIXED_PER_PERIOD)
    else:
        spec = replace(spec, day_count=DayCount.ACT_ACT_ISMA)
    flows = flows_of(spec)
    assert len(flows) == 1 and not flows[0].period.is_stub
    r = price_flows(spec, flows, spec.issue_date, spec.coupon_rate)
    assert r.dirty == Decimal(100) and r.accrued == 0


@SETTINGS
@given(data=st.data(), spec=regular_bonds(day_counts=["ACT_ACT_ISMA"]))
def test_par_on_any_coupon_date_when_coupon_equals_yield(data, spec):
    flows = flows_of(spec)
    settle = data.draw(st.sampled_from([cf.period.accrual_start for cf in flows]))
    assert price_flows(spec, flows, settle, spec.coupon_rate).dirty == Decimal(100)


@SETTINGS
@given(spec=bonds(), ytm=yields, data=st.data())
def test_price_invariant_to_evaluation_date_when_settlement_unchanged(spec, ytm, data):
    # A Friday and the following Saturday both settle T+2 on the same Tuesday.
    cal = WEEKENDS_ONLY
    assume((spec.maturity_date - spec.issue_date).days > 14)
    start = data.draw(st.dates(spec.issue_date, spec.maturity_date - timedelta(days=14)))
    friday = start + timedelta(days=(4 - start.weekday()) % 7)
    saturday = friday + timedelta(days=1)
    s1, s2 = resolve_settlement(cal, friday, 2), resolve_settlement(cal, saturday, 2)
    assert s1 == s2
    assume(s1 < spec.maturity_date)
    flows = flows_of(spec)
    assert price_flows(spec, flows, s1, ytm) == price_flows(spec, flows, s2, ytm)


@SETTINGS
@given(data=st.data(), spec=bonds(day_counts=["ACT_ACT_ISMA"]))
def test_coupon_rules_agree_under_isma(data, spec):
    from dataclasses import replace
    from bondengine.instruments import CouponRule
    a = flows_of(replace(spec, coupon_rule=CouponRule.ACCRUAL_FRACTION))
    b = flows_of(replace(spec, coupon_rule=CouponRule.FIXED_PER_PERIOD))
    for x, y in zip(a, b):
        assert abs(x.coupon - y.coupon) <= Decimal("1e-30")


# Issue 2: inside the market range every yield quote gives a positive clean price, and the
# price solves back to the same yield (so the range check never rejects a sane round trip).
@settings(max_examples=150, deadline=None)
@given(data=st.data(), spec=bonds(),
       ytm=st.integers(-10_0000, 100_0000).map(lambda n: Decimal(n) / 1_000_000))
def test_market_range_yields_give_positive_clean_and_round_trip(data, spec, ytm):
    from bondengine.batch import Quote, price_batch
    from bondengine.calendar import WEEKENDS_ONLY
    settle = data.draw(settlements(spec))
    spec = replace(spec, calendar="WEEKENDS_ONLY")
    cals = {"WEEKENDS_ONLY": WEEKENDS_ONLY}
    row = price_batch({spec.bond_id: spec}, [Quote(spec.bond_id, settle, "YIELD", ytm)], cals)[0]
    assert row.result is not None, row
    assert row.result.clean_price > 0
