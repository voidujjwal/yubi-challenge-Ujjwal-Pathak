from pathlib import Path

import pytest

from bondengine.calendar import load_calendars
from bondengine.instruments import BondSpec

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture(scope="session")
def calendars():
    return load_calendars(DATA_DIR / "holidays.json")


def make_spec(**overrides) -> BondSpec:
    """A plain 5y semiannual bond; tests override only the fields they care about."""
    fields = dict(
        bond_id="TEST",
        face="100",
        coupon_rate="0.05",
        issue_date="2020-06-15",
        maturity_date="2025-06-15",
        frequency=2,
        day_count="ACT_ACT_ISMA",
        business_day_convention="FOLLOWING",
        calendar="SAMPLE",
    )
    fields.update(overrides)
    return BondSpec(**fields)
