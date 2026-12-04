"""Batch runner: agreement with the single-bond API, ordering, parallelism, caching, errors."""

from datetime import date
from decimal import Decimal

import pytest
from hypothesis import given, settings, strategies as st

from bondengine.analytics import risk_measures
from bondengine.batch import BatchRow, Quote, QuoteType, analyse, price_batch
from bondengine.calendar import load_calendars
from bondengine.cashflows import accrued_interest, cash_flows
from bondengine.decimal_ctx import engine_context, quantize
from bondengine.generator import generate_market
from bondengine.io import read_bonds, read_quotes
from bondengine.pricing import price_from_yield
from bondengine.schedule import build_schedule
from conftest import DATA_DIR, make_spec

CALS = load_calendars(DATA_DIR / "holidays.json")
SPEC = make_spec(bond_id="A", face="1000000")          # 5% semi ISMA, SAMPLE calendar
SETTLE = date(2023, 9, 1)
FLOWS = cash_flows(SPEC, build_schedule(SPEC, CALS["SAMPLE"]))


def test_yield_quote_matches_single_bond_api():
    r = analyse(SPEC, FLOWS, SETTLE, QuoteType.YIELD, "0.06")
    p = price_from_yield(SPEC, CALS["SAMPLE"], SETTLE, "0.06")
    risk = risk_measures(SPEC, FLOWS, SETTLE, "0.06")
    assert (r.clean_price, r.dirty_price, r.accrued_interest) == (p.clean, p.dirty, p.accrued)
    assert (r.modified_duration, r.convexity, r.dv01) == (risk.modified_duration, risk.convexity, risk.dv01)
    assert r.solver_iterations == 0


def test_clean_price_quote_is_echoed_exactly_and_identity_holds():
    r = analyse(SPEC, FLOWS, SETTLE, QuoteType.CLEAN_PRICE, "98.3201666904")
    assert r.clean_price == Decimal("98.3201666904")
    assert r.clean_price + r.accrued_interest == r.dirty_price
    assert abs(r.ytm - Decimal("0.06")) < Decimal("1e-10")       # G1: this clean is 6%
    assert r.solver_iterations >= 1


def test_position_amounts_scale_unrounded_values():
    # Accrued per 100 is 1.0655737704918...; for 1,000,000 face the amount must be
    # 10655.7377049180, not 1.0655737705 * 10,000 = 10655.7377050000.
    r = analyse(SPEC, FLOWS, SETTLE, QuoteType.YIELD, "0.06")
    with engine_context():
        assert r.accrued_amount == quantize(accrued_interest(SPEC, FLOWS, SETTLE) * 10000)
    assert r.accrued_amount == Decimal("10655.7377049180")


def test_yield_and_price_quotes_round_trip():
    by_yield = analyse(SPEC, FLOWS, SETTLE, QuoteType.YIELD, "0.0425")
    by_price = analyse(SPEC, FLOWS, SETTLE, QuoteType.CLEAN_PRICE, by_yield.clean_price)
    assert abs(by_price.ytm - Decimal("0.0425")) < Decimal("1e-10")


def test_bad_rows_become_typed_error_rows_and_do_not_stop_the_batch(tmp_path):
    bonds_csv = tmp_path / "bonds.csv"
    bonds_csv.write_text(
        "bond_id,face,coupon_rate,issue_date,maturity_date,frequency,day_count,business_day_convention,calendar,end_of_month,first_coupon_date,coupon_rule\n"
        "GOOD,100,0.05,2020-06-15,2030-06-15,2,ACT_ACT_ISMA,FOLLOWING,SAMPLE,false,,\n"
        "NEGFACE,-100,0.05,2020-06-15,2030-06-15,2,ACT_ACT_ISMA,FOLLOWING,SAMPLE,false,,\n"
        "BADDC,100,0.05,2020-06-15,2030-06-15,2,ACT_ACT_ISDA,FOLLOWING,SAMPLE,false,,\n"
        "NOCAL,100,0.05,2020-06-15,2030-06-15,2,ACT_360,FOLLOWING,MARS,false,,\n"
        "DUP,100,0.05,2020-06-15,2030-06-15,2,ACT_360,FOLLOWING,SAMPLE,false,,\n"
        "DUP,100,0.05,2020-06-15,2030-06-15,2,ACT_360,FOLLOWING,SAMPLE,false,,\n")
    quotes_csv = tmp_path / "quotes.csv"
    quotes_csv.write_text(
        "bond_id,settlement_date,quote_type,value\n"
        "GOOD,2025-09-01,YIELD,0.05\n"
        "MISSING,2025-09-01,YIELD,0.05\n"
        "NEGFACE,2025-09-01,YIELD,0.05\n"
        "BADDC,2025-09-01,YIELD,0.05\n"
        "NOCAL,2025-09-01,YIELD,0.05\n"
        "DUP,2025-09-01,YIELD,0.05\n"
        "GOOD,2025-02-30,YIELD,0.05\n"
        "GOOD,2025-09-01,SPREAD,0.05\n"
        "GOOD,2025-09-01,YIELD,five\n"
        "GOOD,2031-01-01,YIELD,0.05\n"
        "GOOD,2025-09-01,CLEAN_PRICE,-500\n"
        "GOOD,2025-09-01,CLEAN_PRICE,101.25\n")
    rows = price_batch(read_bonds(bonds_csv), read_quotes(quotes_csv), CALS)
    assert price_batch(read_bonds(bonds_csv), read_quotes(quotes_csv), CALS, workers=2, chunk_size=1) == rows
    assert [r.error_type or "OK" for r in rows] == [
        "OK", "UnknownBondError", "InvalidBondSpecError", "UnknownConventionError",
        "UnknownConventionError", "UnknownBondError", "InvalidDateError",
        "UnknownConventionError", "InvalidMarketDataError", "SettlementError",
        "NoYieldSolutionError", "OK"]
    assert all(r.error_message for r in rows if r.result is None)


def test_parallel_and_cached_runs_are_identical_and_in_input_order():
    specs, quotes = generate_market(seed=11, n_bonds=300, n_types=15)
    bonds = {s.bond_id: s for s in specs}
    serial = price_batch(bonds, quotes, CALS, workers=1, use_cache=False)
    cached = price_batch(bonds, quotes, CALS, workers=1, use_cache=True)
    parallel = price_batch(bonds, quotes, CALS, workers=3, use_cache=True, chunk_size=17)
    assert serial == cached == parallel
    assert [r.quote for r in parallel] == quotes


@settings(max_examples=8, deadline=None)
@given(seed=st.integers(0, 10**9))
def test_out_of_sample_random_markets_price_without_errors(seed):
    # Rule 4: the engine must work on unseen inputs. Fresh seed -> fresh bonds and quotes.
    specs, quotes = generate_market(seed, n_bonds=150)
    rows = price_batch({s.bond_id: s for s in specs}, quotes, CALS)
    failures = [(r.quote, r.error_type, r.error_message) for r in rows if r.result is None]
    assert not failures
    for r in rows:
        assert r.result.clean_price + r.result.accrued_interest == r.result.dirty_price


# ---- Issue 1: one poisoned row must not kill the batch ----

POISON_BONDS = (
    "bond_id,face,coupon_rate,issue_date,maturity_date,frequency,day_count,business_day_convention,calendar,end_of_month,first_coupon_date,coupon_rule\n"
    "GOOD,100,0.05,2020-06-15,2030-06-15,2,ACT_ACT_ISMA,FOLLOWING,SAMPLE,false,,\n"
    "HUGECPN,100,1e400,2020-06-15,2030-06-15,2,ACT_ACT_ISMA,FOLLOWING,SAMPLE,false,,\n"
    "HUGEFACE,1e400,0.05,2020-06-15,2030-06-15,2,ACT_ACT_ISMA,FOLLOWING,SAMPLE,false,,\n")
POISON_QUOTES = (
    "bond_id,settlement_date,quote_type,value\n"
    "GOOD,2025-09-01,YIELD,0.05\n"
    "HUGECPN,2025-09-01,YIELD,0.05\n"
    "HUGEFACE,2025-09-01,YIELD,0.05\n"
    "GOOD,2025-09-01,YIELD,-1.99\n"
    "GOOD,2025-09-01,CLEAN_PRICE,101.25\n")


@pytest.mark.parametrize("workers", [1, 2])
def test_arithmetic_blowup_becomes_an_error_row_and_the_batch_survives(tmp_path, workers):
    (tmp_path / "b.csv").write_text(POISON_BONDS)
    (tmp_path / "q.csv").write_text(POISON_QUOTES)
    rows = price_batch(read_bonds(tmp_path / "b.csv"), read_quotes(tmp_path / "q.csv"), CALS,
                       workers=workers, chunk_size=1)
    assert [r.result is not None for r in rows] == [True, False, False, False, True]
    assert all(r.error_type and r.error_message for r in rows if r.result is None)


def test_unexpected_exception_is_contained_as_internal_error_row(monkeypatch):
    import bondengine.batch as batch_module

    def broken(*args, **kwargs):
        raise KeyError("simulated engine bug")
    monkeypatch.setattr(batch_module, "analyse", broken)
    rows = price_batch({"A": SPEC}, [Quote("A", "2023-09-01", "YIELD", "0.05")] * 2, CALS)
    assert [r.error_type for r in rows] == ["InternalError", "InternalError"]
    assert "KeyError" in rows[0].error_message


# ---- Issue 2: mathematically valid but economically absurd results must not be "OK" ----

def _one(quote_type, value, spec=SPEC):
    return price_batch({"A": spec}, [Quote("A", "2023-09-01", quote_type, value)], CALS)[0]


@pytest.mark.parametrize("quote_type, value, error", [
    ("YIELD", "1e6", "InvalidMarketDataError"),          # was OK with clean price -1.06
    ("YIELD", "-1.99", "InvalidMarketDataError"),        # was a crash / ~2e13 price
    ("YIELD", "1.000001", "InvalidMarketDataError"),     # just above the market range
    ("YIELD", "-0.100001", "InvalidMarketDataError"),    # just below it
    ("CLEAN_PRICE", "0", "NoYieldSolutionError"),        # was OK at a 1,011% yield
    ("CLEAN_PRICE", "1e9", "NoYieldSolutionError"),      # was YieldNotConvergedError
    ("CLEAN_PRICE", "-500", "NoYieldSolutionError"),
])
def test_quotes_outside_the_market_range_are_rejected(quote_type, value, error):
    row = _one(quote_type, value)
    assert row.result is None and row.error_type == error, row


@pytest.mark.parametrize("ytm", ["-0.10", "1.00", "0"])
def test_market_range_bounds_are_inclusive(ytm):
    row = _one("YIELD", ytm)
    assert row.result is not None and row.result.clean_price > 0
    back = _one("CLEAN_PRICE", str(row.result.clean_price))
    assert back.result is not None and abs(back.result.ytm - Decimal(ytm)) < Decimal("1e-9")


@pytest.mark.parametrize("field, value", [("coupon_rate", "1.0000001"), ("coupon_rate", "1e400"),
                                          ("face", "1e15000"), ("face", "1.000001e15")])
def test_term_sheet_bounds(field, value):
    from bondengine.errors import InvalidBondSpecError
    with pytest.raises(InvalidBondSpecError):
        make_spec(**{field: value})


def test_term_sheet_bounds_are_inclusive():
    make_spec(coupon_rate="1", face="1e15")
