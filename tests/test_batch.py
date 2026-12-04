"""Batch runner: agreement with the single-bond API, ordering, parallelism, caching, errors."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from hypothesis import given, settings, strategies as st

from bondengine.analytics import risk_measures
from bondengine.batch import BatchRow, Quote, QuoteType, analyse, price_batch
from bondengine.calendar import load_calendars
from bondengine.cashflows import accrued_interest, cash_flows
from bondengine.decimal_ctx import engine_context, quantize
from bondengine.errors import InvalidMarketDataError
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


# ---- Throughput architecture: the caches and the grouping must never change a digit ----

def _mixed_settlement_market(seed: int):
    """Bonds sharing term sheets (different ids and faces), quoted at many settlement dates,
    interleaved, with bad dates and bad values mixed in: every path through the caches."""
    import random
    from bondengine.generator import VALUATION_DATE
    rng = random.Random(seed)
    specs, quotes = generate_market(seed, n_bonds=60, n_types=4)
    bonds = {s.bond_id: s for s in specs}
    mixed = []
    for q in quotes:
        spec = bonds[q.bond_id]
        for settlement in (q.settlement_date, spec.issue_date, spec.maturity_date,
                           spec.issue_date - timedelta(days=1), spec.maturity_date + timedelta(days=1),
                           VALUATION_DATE + timedelta(days=rng.randrange(-4000, 11000)),
                           str(VALUATION_DATE - timedelta(days=rng.randrange(0, 3000))),
                           "2024-02-30", "not-a-date"):
            value = rng.choice([q.value, f"{rng.uniform(-0.12, 1.02):.6f}", "abc"]) \
                if q.quote_type is QuoteType.YIELD else rng.choice([q.value, f"{rng.uniform(1, 250):.4f}"])
            mixed.append(Quote(q.bond_id, settlement, q.quote_type, value))
    rng.shuffle(mixed)
    return bonds, mixed


def test_mixed_settlements_identical_with_cache_on_off_and_any_worker_count():
    bonds, quotes = _mixed_settlement_market(seed=7)
    fresh = price_batch(bonds, quotes, CALS, workers=1, use_cache=False)  # nothing reused
    cached = price_batch(bonds, quotes, CALS, workers=1, use_cache=True)
    parallel = price_batch(bonds, quotes, CALS, workers=3, use_cache=True, chunk_size=13)
    # repr, not ==: Decimal("1.0") == Decimal("1.00"), and the output must match digit for digit
    assert list(map(repr, fresh)) == list(map(repr, cached)) == list(map(repr, parallel))
    assert all(p.quote is q for p, q in zip(parallel, quotes))
    ok = [r for r in fresh if r.result is not None]
    assert len(quotes) // 10 < len(ok) < len(quotes)   # priced rows and error rows both present


def test_settled_view_is_rebuilt_whenever_the_term_sheet_or_settlement_changes():
    # One cache; term sheets and settlements alternating, with an invalid date in between:
    # every row must equal the same quote priced from scratch, digit for digit.
    from bondengine.batch import DEFAULT_ELASTICITY, price_quote
    bonds = {"A": SPEC, "A2": make_spec(bond_id="A2", face="50"),          # same term sheet
             "C": make_spec(bond_id="C", coupon_rate="0.0725")}            # another one
    cache = {}
    for settlement in ["2023-09-01", "2024-01-15", "2019-01-01", "2023-09-01", "2025-06-15",
                       "2024-01-15", "2023-09-01"]:
        for bond_id in ("A", "C", "A2", "A"):
            for quote in (Quote(bond_id, settlement, "YIELD", "0.061"),
                          Quote(bond_id, settlement, "CLEAN_PRICE", "97.5")):
                cached = price_quote(bonds, quote, CALS, DEFAULT_ELASTICITY, cache)
                fresh = price_quote(bonds, quote, CALS, DEFAULT_ELASTICITY, None)
                assert repr(cached) == repr(fresh), quote
    assert len(cache) == 3        # two term sheets' flows + the one view slot


def test_bad_value_is_reported_before_bad_settlement_with_the_cache_on():
    quotes = [Quote("A", "2019-01-01", "YIELD", "abc"), Quote("A", "2019-01-01", "YIELD", "5"),
              Quote("A", "2019-01-01", "CLEAN_PRICE", "abc"), Quote("A", "2019-01-01", "YIELD", "0.05")]
    for use_cache in (True, False):
        rows = price_batch({"A": SPEC}, quotes, CALS, use_cache=use_cache)
        assert [r.error_code for r in rows] == \
            ["INVALID_YIELD", "YIELD_OUT_OF_RANGE", "INVALID_PRICE", "SETTLEMENT_BEFORE_ISSUE"]


@pytest.mark.parametrize("workers", [1, 2])
def test_unhashable_ids_and_dates_become_error_rows_not_a_crash(workers):
    quotes = [Quote(["A"], "2023-09-01", "YIELD", "0.05"), Quote("A", {"d": 1}, "YIELD", "0.05"),
              Quote("A", "2023-09-01", "YIELD", "0.05")]
    rows = price_batch({"A": SPEC}, quotes, CALS, workers=workers, chunk_size=1)
    assert [r.result is not None for r in rows] == [False, False, True]


def test_settled_flows_memo_never_returns_a_stale_value():
    from bondengine.pricing import discount_factor_per_period, settle_flows
    v1, v2 = (discount_factor_per_period(SPEC, Decimal(y)) for y in ("0.04", "0.07"))
    settled = settle_flows(SPEC, FLOWS, SETTLE)
    first, second, again = settled.dirty(v1), settled.dirty(v2), settled.moments(v1)
    assert first == settle_flows(SPEC, FLOWS, SETTLE).dirty(v1)
    assert second == settle_flows(SPEC, FLOWS, SETTLE).dirty(v2)
    assert again == settle_flows(SPEC, FLOWS, SETTLE).moments(v1) and again[0] == first


def test_pool_wire_rows_round_trip_digit_for_digit():
    from bondengine.batch import PricingResult, _from_wire, _to_wire
    bonds, quotes = _mixed_settlement_market(seed=3)
    rows = price_batch(bonds, quotes, CALS)
    odd = PricingResult(*map(Decimal, ["-0", "1E+2", "0E-10", "1.50", "-3.1400", "1e-34", "7", "8",
                                       "9", "10", "123456789012345678901234.5678901234"]), None, 0)
    rows.append(BatchRow(quotes[0], odd))
    assert any(r.result is None for r in rows) and any(r.result is not None for r in rows)
    for r in rows:
        assert repr(_from_wire(r.quote, _to_wire(r))) == repr(r)


def test_each_pool_chunk_carries_exactly_the_bonds_it_names():
    from bondengine.batch import _bonds_for
    bonds = {"A": SPEC, "B": SPEC, "BAD": InvalidMarketDataError("x")}
    quotes = [Quote("A", "", "", ""), Quote("BAD", "", "", ""), Quote("ZZZ", "", "", ""), Quote(["A"], "", "", "")]
    assert _bonds_for(bonds, quotes) == {"A": SPEC, "BAD": bonds["BAD"]}


def test_no_result_depends_on_the_callers_decimal_context():
    # The engine runs its own context everywhere. A caller at 5 digits rounding down must get
    # the same digits. (A draft of the throughput pass leaked the default 28-digit context
    # into the final cash flow; only the byte-for-byte comparison caught it.)
    from decimal import ROUND_DOWN, localcontext
    from bondengine.pricing import dirty_price_unrounded, price_flows
    from bondengine.yield_solver import solve_yield

    bonds, quotes = _mixed_settlement_market(seed=5)   # test data, built in the default context

    def everything():
        return [*map(repr, price_batch(bonds, quotes, CALS)),
                *map(repr, price_batch(bonds, quotes, CALS, use_cache=False)),
                repr(price_flows(SPEC, FLOWS, SETTLE, "0.0613")),
                repr(dirty_price_unrounded(SPEC, FLOWS, SETTLE, Decimal("0.0613"))),
                repr(solve_yield(SPEC, FLOWS, SETTLE, "97.125")),
                repr(risk_measures(SPEC, FLOWS, SETTLE, "0.0613"))]
    expected = everything()
    with localcontext(prec=5, rounding=ROUND_DOWN):
        assert everything() == expected
