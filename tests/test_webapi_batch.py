"""The file-upload endpoint (POST /api/batch): the CLI's `price` command over HTTP.

Its results CSV must be the CLI's results file byte for byte, its rejection counts the CLI's
REJECTED_ lines, and every Vercel-sized limit must answer with a typed error, never a crash."""

import json

import pytest

from bondengine import webapi
from bondengine.calendar import load_calendars
from bondengine.cli import main
from bondengine.generator import generate_market
from bondengine.io import write_bonds, write_quotes
from bondengine.webapi import BATCH_LIMITS, MAX_BATCH_QUOTES, handle_batch_json
from conftest import DATA_DIR

CALS = load_calendars(DATA_DIR / "holidays.json")


def upload(bonds_csv: str, quotes_csv: str, **extra):
    status, response = handle_batch_json(
        json.dumps({"bonds_csv": bonds_csv, "quotes_csv": quotes_csv, **extra}).encode(), CALS)
    json.dumps(response)                    # always serialisable
    return status, response


@pytest.mark.parametrize("stem, elasticity", [("sample", None), ("hostile", None), ("sample", "-1.2")])
def test_results_are_the_cli_file_byte_for_byte(tmp_path, capsys, stem, elasticity):
    bonds, quotes = DATA_DIR / f"{stem}_bonds.csv", DATA_DIR / f"{stem}_quotes.csv"
    out = tmp_path / "results.csv"
    argv = ["price", "--bonds", str(bonds), "--quotes", str(quotes), "--out", str(out)]
    assert main(argv + (["--elasticity", elasticity] if elasticity else [])) == 0
    cli_lines = capsys.readouterr().out.splitlines()

    status, web = upload(bonds.read_text(), quotes.read_text(), **({"elasticity": elasticity} if elasticity else {}))
    assert status == 200, web
    assert web["results_csv"].encode() == out.read_bytes()

    # the summary is the CLI's: OK n, then REJECTED_<code> n (class), in the same order
    assert f"  {'OK':<44} {web['ok']:>6}" in cli_lines
    printed = [ln for ln in cli_lines if "REJECTED_" in ln]
    assert printed == [f"  {'REJECTED_' + r['code']:<44} {r['count']:>6}  ({r['type']})" for r in web["rejected"]]
    assert web["ok"] + sum(r["count"] for r in web["rejected"]) == web["rows"]


def test_windows_line_endings_read_like_the_cli(tmp_path, capsys):
    bonds = (DATA_DIR / "sample_bonds.csv").read_text().replace("\n", "\r\n")
    quotes = (DATA_DIR / "sample_quotes.csv").read_text().replace("\n", "\r\n")
    (tmp_path / "b.csv").write_bytes(bonds.encode())
    (tmp_path / "q.csv").write_bytes(quotes.encode())
    out = tmp_path / "r.csv"
    assert main(["price", "--bonds", str(tmp_path / "b.csv"), "--quotes", str(tmp_path / "q.csv"),
                 "--out", str(out)]) == 0
    status, web = upload(bonds, quotes)
    assert status == 200 and web["results_csv"].encode() == out.read_bytes()


def test_ten_thousand_quotes_fit_and_one_more_is_refused(tmp_path):
    specs, quotes = generate_market(7, MAX_BATCH_QUOTES)
    write_bonds(tmp_path / "b.csv", specs)
    write_quotes(tmp_path / "q.csv", quotes)
    bonds_csv, quotes_csv = (tmp_path / "b.csv").read_text(), (tmp_path / "q.csv").read_text()
    status, web = upload(bonds_csv, quotes_csv)
    assert status == 200 and web["rows"] == MAX_BATCH_QUOTES
    assert len(json.dumps(web).encode()) < BATCH_LIMITS["max_response_bytes"]

    one_more = quotes_csv + quotes_csv.splitlines()[1] + "\n"
    status, web = upload(bonds_csv, one_more)
    assert (status, web["error"]["code"]) == (413, "TOO_MANY_ROWS")
    assert "python -m bondengine price" in web["error"]["message"]


def test_files_over_the_byte_limit_point_to_the_cli():
    big = "bond_id\n" + "x" * BATCH_LIMITS["max_file_bytes"]
    status, web = upload(big, "bond_id,settlement_date,quote_type,value\nA,2025-01-01,YIELD,0.05\n")
    assert (status, web["error"]["code"]) == (413, "FILE_TOO_LARGE")
    assert "python -m bondengine price" in web["error"]["message"]


def test_body_over_the_vercel_sized_limit():
    status, web = handle_batch_json(b"x" * (BATCH_LIMITS["max_body_bytes"] + 1), CALS)
    assert (status, web["error"]["code"]) == (413, "BODY_TOO_LARGE")


def test_results_over_the_response_limit_are_refused(monkeypatch):
    monkeypatch.setattr(webapi, "MAX_BATCH_RESPONSE_BYTES", 1_000)
    status, web = upload((DATA_DIR / "sample_bonds.csv").read_text(), (DATA_DIR / "sample_quotes.csv").read_text())
    assert (status, web["error"]["code"]) == (413, "RESULT_TOO_LARGE")


@pytest.mark.parametrize("body, status, code", [
    (b"not json", 400, "INVALID_JSON"),
    (b"[]", 400, "BAD_REQUEST"),
    (json.dumps({"bonds_csv": "bond_id\n"}).encode(), 400, "MISSING_FIELD"),
    (json.dumps({"bonds_csv": "bond_id\n", "quotes_csv": "   "}).encode(), 400, "MISSING_FIELD"),
    (json.dumps({"bonds_csv": "bond_id\n", "quotes_csv": "bond_id,value\n"}).encode(), 400, "EMPTY_FILE"),
    (json.dumps({"bonds_csv": "bond_id\n", "quotes_csv": "bond_id\nA\n", "elasticity": "abc"}).encode(),
     400, "INVALID_ELASTICITY"),
])
def test_malformed_uploads(body, status, code):
    got_status, web = handle_batch_json(body, CALS)
    assert (got_status, web["error"]["code"]) == (status, code)


def test_garbage_rows_are_error_rows_not_a_failed_request():
    status, web = upload("bond_id,face\nA,abc\n", "bond_id,settlement_date,quote_type,value\nA,x,YIELD,y\nB,,,\n")
    assert status == 200 and web["ok"] == 0 and web["rows"] == 2
