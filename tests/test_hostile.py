"""The hostile dataset (data/hostile_*.csv): every row states the result it must get, and the
engine must reject every bad row with that exact error class and reason code, never misprice
it silently, and never let it stop the batch."""

import csv

import pytest

from bondengine.batch import price_batch
from bondengine.cli import main
from bondengine.io import read_bonds, read_quotes
from conftest import DATA_DIR
from test_batch import CALS

BONDS, QUOTES = DATA_DIR / "hostile_bonds.csv", DATA_DIR / "hostile_quotes.csv"


def _expected():
    with open(QUOTES, newline="") as fh:
        return [r["expected_result"] for r in csv.DictReader(fh)]


def _got(row):
    return "OK" if row.result is not None else f"{row.error_type}/{row.error_code}"


@pytest.mark.parametrize("workers", [1, 3])
def test_every_hostile_row_gets_its_stated_result(workers):
    rows = price_batch(read_bonds(BONDS), read_quotes(QUOTES), CALS, workers=workers, chunk_size=1)
    mismatches = [(r.quote, e, _got(r)) for r, e in zip(rows, _expected()) if _got(r) != e]
    assert not mismatches
    assert sum(r.result is None for r in rows) >= 45     # mostly rejections, by design


def test_results_file_is_byte_identical_for_any_worker_count_and_cache_setting(tmp_path):
    outs = []
    for i, extra in enumerate([[], ["--workers", "3"], ["--no-cache"], ["--workers", "2", "--no-cache"]]):
        out = tmp_path / f"r{i}.csv"
        assert main(["price", "--bonds", str(BONDS), "--quotes", str(QUOTES),
                     "--calendars", str(DATA_DIR / "holidays.json"), "--out", str(out), *extra]) == 0
        outs.append(out.read_bytes())
    assert all(o == outs[0] for o in outs)


def test_cli_prints_a_rejection_breakdown(tmp_path, capsys):
    main(["price", "--bonds", str(BONDS), "--quotes", str(QUOTES),
          "--calendars", str(DATA_DIR / "holidays.json"), "--out", str(tmp_path / "r.csv")])
    out = capsys.readouterr().out
    assert "REJECTED_INVALID_MATURITY" in out and "REJECTED_DUPLICATE_BOND_ID" in out
    assert "REJECTED_YIELD_OUT_OF_RANGE" in out and "(InvalidMarketDataError)" in out
