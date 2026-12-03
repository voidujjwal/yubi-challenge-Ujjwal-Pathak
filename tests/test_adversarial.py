"""Malformed term sheets must raise a clear, typed error at construction time."""

import pytest

from bondengine.errors import (BondEngineError, InvalidBondSpecError, InvalidDateError,
                               UnknownConventionError)
from conftest import make_spec


@pytest.mark.parametrize("overrides, error", [
    (dict(face="-100"), InvalidBondSpecError),
    (dict(face="0"), InvalidBondSpecError),
    (dict(face="abc"), InvalidBondSpecError),
    (dict(face="NaN"), InvalidBondSpecError),
    (dict(face=100.0), InvalidBondSpecError),               # floats refused for money
    (dict(coupon_rate="-0.01"), InvalidBondSpecError),
    (dict(frequency=3), InvalidBondSpecError),
    (dict(frequency="semi"), InvalidBondSpecError),
    (dict(maturity_date="2019-01-01"), InvalidBondSpecError),   # maturity before issue
    (dict(maturity_date="2020-06-15"), InvalidBondSpecError),   # maturity == issue
    (dict(first_coupon_date="2030-01-01"), InvalidBondSpecError),
    (dict(issue_date="2023-02-29"), InvalidDateError),
    (dict(maturity_date="15/06/2025"), InvalidDateError),
    (dict(day_count="ACT_ACT_ISDA"), UnknownConventionError),
    (dict(business_day_convention="NEAREST"), UnknownConventionError),
])
def test_bad_term_sheet_raises_typed_error(overrides, error):
    with pytest.raises(error) as excinfo:
        make_spec(**overrides)
    assert isinstance(excinfo.value, BondEngineError)
