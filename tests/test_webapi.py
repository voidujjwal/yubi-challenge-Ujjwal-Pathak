"""The JSON endpoint behind the web page: same digits as the CSV path, exact parsing, typed errors."""

import json
from decimal import Decimal

import pytest

from bondengine.batch import Quote, price_batch
from bondengine.calendar import load_calendars
from bondengine.io import read_bonds
from bondengine.webapi import MAX_BODY_BYTES, handle_json
from conftest import DATA_DIR

CALS = load_calendars(DATA_DIR / "holidays.json")
BOND = {"face": "1000000", "coupon_rate": "0.05", "issue_date": "2020-06-15",
        "maturity_date": "2030-06-15", "frequency": 2, "day_count": "ACT_ACT_ISMA",
        "business_day_convention": "FOLLOWING", "calendar": "SAMPLE", "end_of_month": False,
        "first_coupon_date": None, "coupon_rule": "ACCRUAL_FRACTION"}


def call(request, raw=False):
    body = request if raw else json.dumps(request).encode()
    status, response = handle_json(body, CALS)
    json.dumps(response)                    # always serialisable
    return status, response


def priced(quote_type="YIELD", value="0.0613", **overrides):
    request = {"bond": BOND, "settlement_date": "2025-09-01", "quote_type": quote_type, "value": value}
    request.update(overrides)
    status, response = call(request)
    assert status == 200, response
    return response


@pytest.mark.parametrize("quote_type, value", [("YIELD", "0.0613"), ("CLEAN_PRICE", "97.125"),
                                               ("YIELD", "-0.004"), ("CLEAN_PRICE", "131.5")])
def test_same_digits_as_the_csv_batch_path(tmp_path, quote_type, value):
    header = ",".join(["bond_id"] + list(BOND))
    row = ",".join(["WEB"] + ["" if v is None else str(v).lower() if isinstance(v, bool) else str(v)
                              for v in BOND.values()])
    (tmp_path / "b.csv").write_text(f"{header}\n{row}\n")
    batch_row = price_batch(read_bonds(tmp_path / "b.csv"), [Quote("WEB", "2025-09-01", quote_type, value)], CALS)[0]
    web = priced(quote_type, value)["result"]
    for name, expected in vars(batch_row.result).items():
        assert web[name] == (expected if isinstance(expected, int) or expected is None else str(expected)), name


def test_json_numbers_are_parsed_exactly_not_as_floats():
    as_number = call({"bond": {**BOND, "coupon_rate": 0.05, "face": 1000000},
                      "settlement_date": "2025-09-01", "quote_type": "YIELD", "value": 0.0613}, )[1]
    assert as_number["result"] == priced()["result"]


def test_cash_flows_and_curve_are_consistent_with_the_price():
    response = priced()
    result, flows, curve = response["result"], response["cash_flows"], response["curve"]
    remaining = [f for f in flows if f["remaining"]]
    assert 0 < len(remaining) < len(flows)
    assert all(f["pv"] is None for f in flows if not f["remaining"])
    pv_sum = sum(Decimal(f["pv"]) for f in remaining)
    assert abs(pv_sum - Decimal(result["dirty_price"])) <= Decimal("1e-10") * len(remaining)
    assert len(curve) == 41
    middle = curve[20]                     # the reported yield itself
    assert Decimal(middle["yield"]) == Decimal(result["ytm"])
    assert (middle["clean"], middle["dirty"]) == (result["clean_price"], result["dirty_price"])
    assert middle["duration_approx"] == middle["convexity_approx"] == result["dirty_price"]
    cleans = [Decimal(p["clean"]) for p in curve]
    assert cleans == sorted(cleans, reverse=True)          # price falls as yield rises
    for p in curve:                         # convexity: exact >= tangent everywhere
        assert Decimal(p["dirty"]) >= Decimal(p["duration_approx"])
        assert Decimal(p["duration_error"]) >= 0
        # adding the convexity term removes most of the error
        assert abs(Decimal(p["convexity_error"])) <= abs(Decimal(p["duration_error"]))
    assert middle["duration_error"] == middle["convexity_error"] == "0E-10"


def test_curve_is_clipped_to_the_market_yield_range():
    curve = priced(value="-0.09")["curve"]
    assert Decimal(curve[0]["yield"]) == Decimal("-0.10")


def test_clean_price_quote_is_echoed_and_solved():
    result = priced("CLEAN_PRICE", "97.125")["result"]
    assert result["clean_price"] == "97.1250000000"
    assert result["solver_iterations"] > 0


@pytest.mark.parametrize("body, status, code", [
    (b"{not json", 400, "INVALID_JSON"),
    (b"[]", 400, "BAD_REQUEST"),
    (b" " * (MAX_BODY_BYTES + 1), 413, "BODY_TOO_LARGE"),
])
def test_malformed_bodies(body, status, code):
    got_status, response = call(body, raw=True)
    assert (got_status, response["error"]["code"]) == (status, code)


@pytest.mark.parametrize("change, status, code", [
    ({"bond": {k: v for k, v in BOND.items() if k != "face"}}, 400, "MISSING_FIELD"),
    ({"bond": {**BOND, "colour": "red"}}, 400, "UNKNOWN_FIELD"),
    ({"bond": {**BOND, "end_of_month": "yes"}}, 400, "BAD_REQUEST"),
    ({"value": ""}, 400, "MISSING_FIELD"),
    ({"value": True}, 400, "INVALID_VALUE"),
    ({"elasticity": "abc"}, 400, "INVALID_ELASTICITY"),
    ({"value": "5"}, 422, "YIELD_OUT_OF_RANGE"),
    ({"value": "abc"}, 422, "INVALID_YIELD"),
    ({"quote_type": "CLEAN_PRICE", "value": "0"}, 422, "PRICE_IMPLIES_YIELD_ABOVE_RANGE"),
    ({"quote_type": "SPREAD"}, 422, "UNKNOWN_QUOTE_TYPE"),
    ({"settlement_date": "2019-01-01"}, 422, "SETTLEMENT_BEFORE_ISSUE"),
    ({"settlement_date": "2030-06-15"}, 422, "SETTLEMENT_AT_OR_AFTER_MATURITY"),
    ({"settlement_date": "2025-02-30"}, 422, "IMPOSSIBLE_DATE"),
    ({"bond": {**BOND, "maturity_date": "2019-01-01"}}, 422, "INVALID_MATURITY"),
    ({"bond": {**BOND, "frequency": 3}}, 422, "INVALID_FREQUENCY"),
    ({"bond": {**BOND, "coupon_rate": "1e400"}}, 422, "INVALID_COUPON_RATE"),
    ({"bond": {**BOND, "calendar": "MARS"}}, 422, "UNKNOWN_CALENDAR"),
])
def test_rejected_inputs_get_a_typed_error(change, status, code):
    request = {"bond": BOND, "settlement_date": "2025-09-01", "quote_type": "YIELD", "value": "0.0613"}
    request.update(change)
    got_status, response = call(request)
    assert (got_status, response["error"]["code"]) == (status, code), response
    assert response["error"]["message"]
