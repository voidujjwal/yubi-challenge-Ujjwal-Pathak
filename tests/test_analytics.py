"""Durations, convexity and DV01: golden values and finite-difference invariants."""

from datetime import date
from decimal import Decimal

import pytest
from hypothesis import assume, given, settings, strategies as st

from bondengine.analytics import risk_measures, risk_measures_unrounded
from bondengine.calendar import WEEKENDS_ONLY
from bondengine.cashflows import cash_flows
from bondengine.decimal_ctx import engine_context
from bondengine.pricing import dirty_price_unrounded, flow_times
from bondengine.schedule import build_schedule
from conftest import make_spec
from strategies import bonds, settlements, yields

Q = Decimal("1e-10")


def flows_of(spec):
    return cash_flows(spec, build_schedule(spec, WEEKENDS_ONLY))


# ---------- golden ----------

def test_zero_coupon_macaulay_is_time_to_maturity():
    # G7: zero coupon, annual, settle 15 Jul 2026, maturity 15 Jan 2029, y = 4%.
    # One flow at t = 2 + 184/365 periods = 2.50410958904110 years (f = 1), so:
    #   Macaulay  = t                     = 2.50410958904110
    #   Modified  = t / 1.04              = 2.40779768177028
    #   Convexity = t (t + 1) / 1.04^2    = 8.11267975496363
    #   DV01      = Modified * P * 0.0001 = 0.02182562272176   (P = 90.64558408293725)
    spec = make_spec(coupon_rate="0", issue_date="2024-01-15", maturity_date="2029-01-15",
                     frequency=1, business_day_convention="UNADJUSTED", calendar="WEEKENDS_ONLY")
    r = risk_measures(spec, flows_of(spec), date(2026, 7, 15), "0.04")
    assert r.macaulay_duration == Decimal("2.50410958904110").quantize(Q)
    assert r.modified_duration == Decimal("2.40779768177028").quantize(Q)
    assert r.convexity == Decimal("8.11267975496363").quantize(Q)
    assert r.dv01 == Decimal("0.02182562272176").quantize(Q)


def test_golden_g1_coupon_bond():
    # G1: 5% semi ISMA, settle 1 Sep 2023, y = 6%; flows 2.5, 2.5, 2.5, 102.5 at
    # t = 105/183 + k periods. Independent 60-digit calculation:
    #   Macaulay 1.71412095020450, Modified 1.66419509728592 (= Mac / 1.03),
    #   Convexity 3.65299408803728, DV01 0.01653972620151 per 100.
    # Position DV01 for face 1,000,000 = 0.01653972620151 * 10,000 = 165.3972620151
    spec = make_spec(face="1000000", business_day_convention="UNADJUSTED", calendar="WEEKENDS_ONLY")
    r = risk_measures(spec, flows_of(spec), date(2023, 9, 1), "0.06")
    assert r.macaulay_duration == Decimal("1.71412095020450").quantize(Q)
    assert r.modified_duration == Decimal("1.66419509728592").quantize(Q)
    assert r.convexity == Decimal("3.65299408803728").quantize(Q)
    assert r.dv01 == Decimal("0.01653972620151").quantize(Q)
    assert r.dv01_position == Decimal("165.3972620151")


# ---------- invariants via finite differences of the Decimal price ----------

SETTINGS = settings(max_examples=200, deadline=None)


def _sensitive(spec, flows, settle):
    # Skip the 30/360 zero-time case: P does not depend on y there, durations are 0.
    return any(t > 0 for _, t in flow_times(spec, flows, settle))


@SETTINGS
@given(data=st.data(), spec=bonds(), ytm=yields)
def test_modified_duration_is_minus_dP_dy_over_P(data, spec, ytm):
    settle = data.draw(settlements(spec))
    flows = flows_of(spec)
    assume(_sensitive(spec, flows, settle))
    price, _, modified, _ = risk_measures_unrounded(spec, flows, settle, ytm)
    h = Decimal("1e-6")
    with engine_context():
        dp_dy = (dirty_price_unrounded(spec, flows, settle, ytm + h)
                 - dirty_price_unrounded(spec, flows, settle, ytm - h)) / (2 * h)
        numeric = -dp_dy / price
        # Central difference error is O(h^2) = 1e-12 relative to the 3rd derivative scale.
        assert abs(numeric - modified) <= Decimal("1e-8") * max(1, modified)


@SETTINGS
@given(data=st.data(), spec=bonds(), ytm=yields)
def test_convexity_is_second_derivative_over_P(data, spec, ytm):
    settle = data.draw(settlements(spec))
    flows = flows_of(spec)
    assume(_sensitive(spec, flows, settle))
    price, _, _, convexity = risk_measures_unrounded(spec, flows, settle, ytm)
    h = Decimal("1e-5")
    with engine_context():
        d2p = (dirty_price_unrounded(spec, flows, settle, ytm + h) - 2 * price
               + dirty_price_unrounded(spec, flows, settle, ytm - h)) / (h * h)
        assert abs(d2p / price - convexity) <= Decimal("1e-6") * max(1, convexity)


@SETTINGS
@given(data=st.data(), spec=bonds(), ytm=yields)
def test_dv01_matches_one_basis_point_bump(data, spec, ytm):
    # Symmetric 1bp bump: (P(y-1bp) - P(y+1bp)) / 2 = D_mod * P * 1bp + O(bp^3).
    settle = data.draw(settlements(spec))
    flows = flows_of(spec)
    assume(_sensitive(spec, flows, settle))
    r = risk_measures(spec, flows, settle, ytm)
    bp = Decimal("0.0001")
    with engine_context():
        bumped = (dirty_price_unrounded(spec, flows, settle, ytm - bp)
                  - dirty_price_unrounded(spec, flows, settle, ytm + bp)) / 2
        # Truncation of the symmetric bump is ~ D^2 * bp^2 / 6 relative to DV01; a 23-year
        # zero at 0% gives ~9e-7. Bound it by (D_mod + 1)^2 * bp^2 plus output rounding.
        tol = Decimal("1e-9") + r.dv01 * (r.modified_duration + 1) ** 2 * bp * bp
        assert abs(bumped - r.dv01) <= tol
        assert r.dv01 > 0


@SETTINGS
@given(data=st.data(), spec=bonds(), ytm=yields)
def test_macaulay_between_zero_and_time_to_final_payment(data, spec, ytm):
    settle = data.draw(settlements(spec))
    flows = flows_of(spec)
    pairs = flow_times(spec, flows, settle)
    _, macaulay, modified, convexity = risk_measures_unrounded(spec, flows, settle, ytm)
    # Computed INSIDE engine_context: outside it Python's default 28-digit context applies
    # and t/f differs from the engine's 34-digit value by ~1e-30 (found by this test).
    # The comparisons too: `x + 1e-30` evaluated in the 28-digit default context rounds BELOW
    # a 34-digit x, so even `x <= x + 1e-30` can be False there.
    slack = Decimal("1e-30")   # 34-digit rounding of the weighted average
    with engine_context():
        final_years = pairs[-1][1] / spec.frequency
        assert -slack <= macaulay <= final_years + slack
        assert convexity >= 0
        if spec.is_zero_coupon:
            assert abs(macaulay - final_years) <= slack


@SETTINGS
@given(data=st.data(), spec=bonds(), y1=yields, gap_bp=st.integers(1, 1000))
def test_macaulay_duration_falls_as_yield_rises(data, spec, y1, gap_bp):
    # Higher yield discounts late flows more, pulling the time-weighted average earlier.
    settle = data.draw(settlements(spec))
    flows = flows_of(spec)
    y2 = y1 + Decimal(gap_bp) / 10000
    m1 = risk_measures_unrounded(spec, flows, settle, y1)[1]
    m2 = risk_measures_unrounded(spec, flows, settle, y2)[1]
    with engine_context():                # (34-digit arithmetic, see the test above)
        assert m2 <= m1 + Decimal("1e-30")   # a zero coupon's duration is constant: allow rounding
