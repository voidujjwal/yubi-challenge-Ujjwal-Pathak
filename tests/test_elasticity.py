"""Elasticity model: demand response, validity band, estimator, synthetic data."""

from datetime import date
from decimal import Decimal

import pytest
from hypothesis import given, settings, strategies as st

from bondengine.analytics import risk_measures_unrounded
from bondengine.calendar import WEEKENDS_ONLY
from bondengine.cashflows import cash_flows
from bondengine.elasticity import DEFAULT_ELASTICITY, demand_response, fit_elasticity, price_change_pct
from bondengine.errors import InvalidMarketDataError
from bondengine.generator import generate_orders
from bondengine.io import read_orders
from bondengine.schedule import build_schedule
from conftest import DATA_DIR, make_spec

SAMPLE_SEED, SAMPLE_N, SAMPLE_E = 20261204, 500, Decimal("-1.5")


# ---------- demand response ----------

def test_demand_response_worked_example():
    # E = -1.5, D_mod = 5, C = 30:
    #   per bp: -(-1.5) * 5 * 0.01 = 0.075 % more quantity per +1bp
    #   valid band: 0.1 * 5 / 30 * 10,000 = 166.6666666667 bp
    r = demand_response(Decimal("-1.5"), Decimal(5), Decimal(30))
    assert r.qty_change_pct_per_bp == Decimal("0.0750000000")
    assert r.linear_valid_bp == Decimal("166.6666666667")


def test_zero_convexity_has_no_finite_band():
    assert demand_response(DEFAULT_ELASTICITY, Decimal(0), Decimal(0)).linear_valid_bp is None


@pytest.mark.parametrize("maturity", ["2025-06-15", "2030-06-15", "2050-06-15"])
def test_linear_error_is_about_five_percent_at_the_band_edge(maturity):
    # At |dy| = linear_valid_bp, the linear %dP should be ~5% off the exact repriced %dP.
    # (Third-order terms make it not exactly 5%: accept 3%..7%.)
    spec = make_spec(issue_date="2020-06-15", maturity_date=maturity, calendar="WEEKENDS_ONLY")
    flows = cash_flows(spec, build_schedule(spec, WEEKENDS_ONLY))
    settle, ytm = date(2021, 3, 1), Decimal("0.05")
    _, _, mod, conv = risk_measures_unrounded(spec, flows, settle, ytm)
    band = demand_response(DEFAULT_ELASTICITY, mod, conv).linear_valid_bp
    for direction in (1, -1):
        linear, second, exact = price_change_pct(spec, flows, settle, ytm, direction * band, mod, conv)
        rel = abs(linear - exact) / abs(exact)
        assert Decimal("0.03") <= rel <= Decimal("0.07"), (maturity, direction, rel)
        assert abs(second - exact) < abs(linear - exact)     # adding convexity always helps


def test_inside_the_band_linear_is_close():
    spec = make_spec(maturity_date="2030-06-15", calendar="WEEKENDS_ONLY")
    flows = cash_flows(spec, build_schedule(spec, WEEKENDS_ONLY))
    _, _, mod, conv = risk_measures_unrounded(spec, flows, date(2021, 3, 1), "0.05")
    linear, _, exact = price_change_pct(spec, flows, date(2021, 3, 1), "0.05", 1, mod, conv)
    assert abs(linear - exact) / abs(exact) < Decimal("0.001")   # 1bp: well inside the band


# ---------- estimator ----------

def test_shipped_sample_orders_reproduce_from_the_seed():
    # data/sample_orders.csv is generated, not hand-written: regenerate and compare row by row.
    prices, quantities = read_orders(DATA_DIR / "sample_orders.csv")
    rows = generate_orders(SAMPLE_SEED, SAMPLE_N, SAMPLE_E)
    assert prices == [p for _, p, _ in rows]
    assert quantities == [Decimal(q) for _, _, q in rows]


def test_fit_on_sample_orders_recovers_true_elasticity():
    # Synthetic data drawn with E = -1.5; the 95% interval must contain it.
    fit = fit_elasticity(*read_orders(DATA_DIR / "sample_orders.csv"))
    assert fit.n == SAMPLE_N
    assert abs(fit.elasticity - SAMPLE_E) <= 2 * fit.std_error
    assert fit.elasticity < 0


def test_noiseless_data_is_fitted_almost_exactly():
    rows = generate_orders(seed=1, n=200, true_elasticity=Decimal("-2.25"), noise_sd=0.0,
                           base_quantity=10**9)
    fit = fit_elasticity([p for _, p, _ in rows], [Decimal(q) for _, _, q in rows])
    assert abs(fit.elasticity - Decimal("-2.25")) < Decimal("1e-6")   # only integer rounding of Q
    assert fit.r_squared > Decimal("0.999999")


@settings(max_examples=25, deadline=None)
@given(seed=st.integers(0, 10**6), true_e=st.integers(-500, 0).map(lambda n: Decimal(n) / 100))
def test_estimator_is_unbiased_enough_out_of_sample(seed, true_e):
    rows = generate_orders(seed, 400, true_e)
    fit = fit_elasticity([p for _, p, _ in rows], [Decimal(q) for _, _, q in rows])
    assert abs(fit.elasticity - true_e) <= 4 * fit.std_error   # ~1 in 16,000 false alarm


@pytest.mark.parametrize("prices, quantities", [
    (["100", "101"], ["5", "6"]),                    # too few points
    (["100", "101", "102"], ["5", "6"]),             # length mismatch
    (["100", "-101", "102"], ["5", "6", "7"]),       # non-positive price
    (["100", "101", "102"], ["5", "0", "7"]),        # non-positive quantity
    (["100", "100", "100"], ["5", "6", "7"]),        # no price variation
])
def test_bad_order_data_raises(prices, quantities):
    with pytest.raises(InvalidMarketDataError):
        fit_elasticity(prices, quantities)


def test_decimal_ln_of_zero_does_not_raise_so_the_fitter_must_check():
    # Root cause of a bug found while building this module: Decimal(0).ln() is -Infinity
    # with no exception, so positivity has to be checked explicitly.
    from decimal import localcontext
    from bondengine.decimal_ctx import ENGINE_CONTEXT
    with localcontext(ENGINE_CONTEXT):
        assert Decimal(0).ln() == Decimal("-Infinity")


def test_identical_prices_leave_rounding_residue_in_sxx():
    # Root cause of the second bug: the variance of identical logs is not exactly 0 after
    # rounding the mean, so "sxx == 0" cannot detect a constant price series.
    from bondengine.decimal_ctx import engine_context
    with engine_context():
        xs = [Decimal("100").ln()] * 3
        mean = sum(xs) / 3
        assert sum((x - mean) ** 2 for x in xs) != 0
