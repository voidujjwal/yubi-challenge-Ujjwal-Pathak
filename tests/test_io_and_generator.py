"""CSV round trips and generator determinism (shipped sample files reproduce from seeds)."""

from decimal import Decimal

from bondengine.errors import InvalidBondSpecError
from bondengine.generator import generate_market
from bondengine.io import read_bonds, read_quotes, write_bonds, write_quotes
from conftest import DATA_DIR

SAMPLE_SEED, SAMPLE_N, SAMPLE_TYPES = 20261207, 200, 40


def test_bond_csv_round_trip(tmp_path):
    specs, _ = generate_market(seed=3, n_bonds=100)
    write_bonds(tmp_path / "b.csv", specs)
    assert read_bonds(tmp_path / "b.csv") == {s.bond_id: s for s in specs}


def test_quote_csv_round_trip(tmp_path):
    _, quotes = generate_market(seed=3, n_bonds=50)
    write_quotes(tmp_path / "q.csv", quotes)
    back = read_quotes(tmp_path / "q.csv")
    assert [(q.bond_id, str(q.settlement_date), q.quote_type.value, str(q.value)) for q in quotes] == \
           [(q.bond_id, q.settlement_date, q.quote_type, q.value) for q in back]


def test_invalid_end_of_month_flag_is_a_typed_bond_error(tmp_path):
    path = tmp_path / "b.csv"
    path.write_text("bond_id,face,coupon_rate,issue_date,maturity_date,frequency,day_count,"
                    "business_day_convention,calendar,end_of_month,first_coupon_date,coupon_rule\n"
                    "X,100,0.05,2020-01-15,2030-01-15,2,ACT_360,FOLLOWING,SAMPLE,maybe,,\n")
    assert isinstance(read_bonds(path)["X"], InvalidBondSpecError)


def test_generator_is_deterministic_and_seed_sensitive():
    assert generate_market(5, 200) == generate_market(5, 200)
    assert generate_market(5, 200) != generate_market(6, 200)


def test_shipped_sample_files_reproduce_from_their_seed():
    specs, quotes = generate_market(SAMPLE_SEED, SAMPLE_N, n_types=SAMPLE_TYPES)
    assert read_bonds(DATA_DIR / "sample_bonds.csv") == {s.bond_id: s for s in specs}
    shipped = read_quotes(DATA_DIR / "sample_quotes.csv")
    assert [(q.bond_id, q.quote_type.value, str(q.value)) for q in quotes] == \
           [(q.bond_id, q.quote_type, q.value) for q in shipped]


def test_generated_market_is_valid_and_mixed():
    specs, quotes = generate_market(seed=9, n_bonds=2000)
    assert all(s.issue_date <= q.settlement_date < s.maturity_date for s, q in zip(specs, quotes))
    kinds = {q.quote_type.value for q in quotes}
    assert kinds == {"YIELD", "CLEAN_PRICE"}
    assert any(s.is_zero_coupon for s in specs) and any(not s.is_zero_coupon for s in specs)
    assert len({(s.issue_date, s.maturity_date, s.coupon_rate) for s in specs}) == 100  # n/20 types
