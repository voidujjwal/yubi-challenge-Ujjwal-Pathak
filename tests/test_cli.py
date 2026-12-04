"""End-to-end CLI runs on the shipped sample data and on freshly generated data."""

import csv

from bondengine.cli import main
from conftest import DATA_DIR


def _rows(path):
    with open(path, newline="") as fh:
        return list(csv.DictReader(fh))


def test_price_sample_data(tmp_path, capsys):
    out = tmp_path / "results.csv"
    assert main(["price", "--bonds", str(DATA_DIR / "sample_bonds.csv"),
                 "--quotes", str(DATA_DIR / "sample_quotes.csv"),
                 "--calendars", str(DATA_DIR / "holidays.json"), "--out", str(out)]) == 0
    rows = _rows(out)
    assert len(rows) == 200 and all(r["status"] == "OK" for r in rows)
    assert "priced 200 quotes" in capsys.readouterr().out


def test_generate_then_price_with_fitted_elasticity(tmp_path, capsys):
    gen = tmp_path / "gen"
    assert main(["generate", "--n", "120", "--seed", "77", "--out-dir", str(gen)]) == 0
    out = tmp_path / "results.csv"
    assert main(["price", "--bonds", str(gen / "bonds.csv"), "--quotes", str(gen / "quotes.csv"),
                 "--calendars", str(DATA_DIR / "holidays.json"), "--out", str(out),
                 "--fit-elasticity", str(DATA_DIR / "sample_orders.csv"), "--workers", "2"]) == 0
    assert "elasticity fitted" in capsys.readouterr().out
    assert len(_rows(out)) == 120


def test_elasticity_command(capsys):
    assert main(["elasticity", "--orders", str(DATA_DIR / "sample_orders.csv")]) == 0
    assert "E   = -1.4279" in capsys.readouterr().out
