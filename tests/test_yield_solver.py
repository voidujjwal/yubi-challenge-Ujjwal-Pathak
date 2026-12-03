"""Yield solver: golden values, round trips, edge cases and clean failures."""

import time
from datetime import date
from decimal import Decimal

import pytest
from hypothesis import assume, given, settings, strategies as st

from bondengine.calendar import WEEKENDS_ONLY
from bondengine.cashflows import accrued_interest, cash_flows
from bondengine.dates import parse_date
from bondengine.decimal_ctx import engine_context
from bondengine.errors import (InvalidMarketDataError, NoYieldSolutionError, SettlementError,
                               YieldNotConvergedError)
from bondengine.pricing import dirty_price_unrounded, flow_times, price_from_yield
from bondengine.schedule import build_schedule
from bondengine.yield_solver import MAX_ITER, RESIDUAL_TOL, solve_yield, yield_from_price
from conftest import make_spec
from strategies import bonds, settlements, yields
from test_golden import GOLDEN


def flows_of(spec):
    return cash_flows(spec, build_schedule(spec, WEEKENDS_ONLY))


def exact_clean(spec, flows, settle, ytm) -> Decimal:
    """Unrounded clean price, so a round trip measures solver error, not output rounding."""
    with engine_context():
        return dirty_price_unrounded(spec, flows, settle, ytm) - accrued_interest(spec, flows, settle)


# ---------- golden: solving from each golden clean price recovers its yield ----------

@pytest.mark.parametrize("fields, settle, ytm, dirty, accrued", GOLDEN)
def test_golden_yields_recovered(fields, settle, ytm, dirty, accrued):
    spec = make_spec(business_day_convention="UNADJUSTED", calendar="WEEKENDS_ONLY", **fields)
    clean = Decimal(dirty) - Decimal(accrued)       # 14-decimal golden clean price
    r = yield_from_price(spec, WEEKENDS_ONLY, parse_date(settle), clean)
    assert abs(r.ytm - Decimal(ytm)) <= Decimal("1e-11")
    assert 1 <= r.iterations <= MAX_ITER


# ---------- round-trip property ----------

@settings(max_examples=300, deadline=None)
@given(data=st.data(), spec=bonds(), ytm=yields)
def test_round_trip_price_to_yield_to_price(data, spec, ytm):
    settle = data.draw(settlements(spec))
    flows = flows_of(spec)
    assume(any(t > 0 for _, t in flow_times(spec, flows, settle)))  # see zero-time test below
    clean = exact_clean(spec, flows, settle, ytm)
    r = solve_yield(spec, flows, settle, clean)
    assert abs(r.residual) <= RESIDUAL_TOL
    # Yield error = price error / |dP/dy|. Price agrees to <= 1e-8, so allow 1e-8 / slope.
    with engine_context():
        bp = Decimal("0.0001")
        slope = abs(dirty_price_unrounded(spec, flows, settle, ytm - bp)
                    - dirty_price_unrounded(spec, flows, settle, ytm + bp)) / (2 * bp)
    assert abs(r.ytm - ytm) <= max(Decimal("1e-11"), 2 * RESIDUAL_TOL / slope)


# ---------- edge cases ----------

SPEC = make_spec(calendar="WEEKENDS_ONLY")   # 5% semi ISMA, 15 Jun 2020 -> 15 Jun 2025


@pytest.mark.parametrize("ytm", ["0", "-0.005", "-0.03", "0.0000001", "0.25", "1.5"])
def test_special_yields_round_trip(ytm):
    settle = date(2023, 9, 1)
    flows = flows_of(SPEC)
    r = solve_yield(SPEC, flows, settle, exact_clean(SPEC, flows, settle, Decimal(ytm)))
    assert abs(r.ytm - Decimal(ytm)) <= Decimal("1e-11")


def test_zero_coupon_bond():
    spec = make_spec(coupon_rate="0", calendar="WEEKENDS_ONLY")
    flows = flows_of(spec)
    r = solve_yield(spec, flows, date(2023, 9, 1), exact_clean(spec, flows, date(2023, 9, 1), Decimal("0.04")))
    assert abs(r.ytm - Decimal("0.04")) <= Decimal("1e-11")


def test_settlement_on_coupon_date():
    r = yield_from_price(SPEC, WEEKENDS_ONLY, date(2023, 6, 15), "100")
    assert r.ytm == Decimal("0.05").quantize(Decimal("1e-12"))  # par on a coupon date -> coupon rate


def test_one_day_to_maturity():
    flows = flows_of(SPEC)
    settle = date(2025, 6, 14)
    r = solve_yield(SPEC, flows, settle, exact_clean(SPEC, flows, settle, Decimal("0.07")))
    assert abs(r.ytm - Decimal("0.07")) <= Decimal("1e-8")   # 1 day: price barely moves with y


def test_fifty_year_monthly_bond():
    spec = make_spec(issue_date="2025-01-31", maturity_date="2075-01-31", frequency=12,
                     end_of_month=True, calendar="WEEKENDS_ONLY")
    flows = flows_of(spec)
    settle = date(2025, 3, 3)
    r = solve_yield(spec, flows, settle, exact_clean(spec, flows, settle, Decimal("0.07")))
    assert abs(r.ytm - Decimal("0.07")) <= Decimal("1e-11")


# ---------- clean failures: typed error, fast, never a hang ----------

def assert_fails_fast(error, fn):
    start = time.perf_counter()
    with pytest.raises(error):
        fn()
    assert time.perf_counter() - start < 1.0


@pytest.mark.parametrize("clean", ["-5", "-1.0655737705", "-1000"])
def test_non_positive_dirty_price_has_no_yield(clean):
    # 1 Sep 2023 accrued is 1.0655...; clean <= -accrued means dirty <= 0.
    assert_fails_fast(NoYieldSolutionError, lambda: yield_from_price(SPEC, WEEKENDS_ONLY, date(2023, 9, 1), clean))


def test_price_too_high_for_any_yield_above_the_pole():
    # Needs 1 + y/f closer to 0 than 1e-12: unreachable.
    assert_fails_fast(NoYieldSolutionError, lambda: yield_from_price(SPEC, WEEKENDS_ONLY, date(2023, 9, 1), "1e200"))


def test_price_too_low_for_any_finite_yield():
    # The target is the DIRTY price. Accrued on 1 Sep 2023 is 1.06557377049180..., so this clean
    # price leaves a dirty price of ~9e-12: it would need a yield far above MAX_YIELD.
    # (A clean price of 1e-30 is NOT unreachable: dirty ~1.07 is hit at ~900%.)
    assert_fails_fast(NoYieldSolutionError,
                      lambda: yield_from_price(SPEC, WEEKENDS_ONLY, date(2023, 9, 1), "-1.0655737704"))


def test_very_low_but_reachable_price_solves_at_a_very_high_yield():
    r = yield_from_price(SPEC, WEEKENDS_ONLY, date(2023, 9, 1), "1e-30")
    assert r.ytm > 5     # > 500%


def test_iteration_cap_raises_not_converged():
    assert_fails_fast(YieldNotConvergedError,
                      lambda: yield_from_price(SPEC, WEEKENDS_ONLY, date(2023, 9, 1), "70", max_iter=2))


def test_price_insensitive_to_yield_has_no_unique_yield():
    # 30/360, settle 30 Jan, only payment 31 Jan: zero time to payment (see test_properties).
    spec = make_spec(coupon_rate="0", issue_date="2000-01-30", maturity_date="2000-01-31",
                     frequency=1, day_count="THIRTY_360_US", calendar="WEEKENDS_ONLY")
    assert_fails_fast(NoYieldSolutionError, lambda: yield_from_price(spec, WEEKENDS_ONLY, date(2000, 1, 30), "100"))


@pytest.mark.parametrize("clean", [98.5, "abc", "NaN", "Infinity", None])
def test_malformed_price_raises(clean):
    with pytest.raises(InvalidMarketDataError):
        yield_from_price(SPEC, WEEKENDS_ONLY, date(2023, 9, 1), clean)


def test_settlement_outside_life_raises():
    with pytest.raises(SettlementError):
        yield_from_price(SPEC, WEEKENDS_ONLY, date(2025, 6, 15), "100")


def test_result_reprices_to_the_quote():
    r = yield_from_price(SPEC, WEEKENDS_ONLY, date(2023, 9, 1), "98.25")
    assert abs(r.price.clean - Decimal("98.25")) <= Decimal("1e-8")
    assert r.price == price_from_yield(SPEC, WEEKENDS_ONLY, date(2023, 9, 1), r.ytm)
