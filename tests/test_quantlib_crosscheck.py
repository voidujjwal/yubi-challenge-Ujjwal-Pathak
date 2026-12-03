"""Cross-check against QuantLib, used ONLY here as an independent oracle.

Tolerance: day counts must match to a RELATIVE 1e-15. QuantLib returns a double (~16
significant digits), so a fraction near 36 years carries ~7e-15 of float error; an absolute
tolerance would flag pure float rounding as a mismatch. Observed worst case: 1.9e-16 relative.
Inputs come from a seeded RNG so failures are reproducible.
"""

import random
from datetime import date, timedelta
from decimal import Decimal

import pytest

ql = pytest.importorskip("QuantLib")

from bondengine.dates import add_months, days_in_month
from bondengine.daycount import DayCount as DC, year_fraction

SEED = 20261204
N = 3000
REL_TOL = Decimal("1e-15")


def close(ours: Decimal, theirs: float) -> bool:
    theirs = Decimal(repr(theirs))
    return abs(ours - theirs) <= REL_TOL * max(Decimal(1), abs(theirs))


def qd(d: date):
    return ql.Date(d.day, d.month, d.year)


def random_date(rng):
    d = date(1995, 1, 1) + timedelta(days=rng.randrange(0, 365 * 60))
    if rng.random() < 0.3:  # bias towards month-ends, where 30/360 rules bite
        d = d.replace(day=days_in_month(d.year, d.month))
    return d


def random_pairs():
    rng = random.Random(SEED)
    for _ in range(N):
        a, b = random_date(rng), random_date(rng)
        yield (a, b) if a <= b else (b, a)


ORACLES = {
    DC.ACT_360: ql.Actual360(),
    DC.ACT_365F: ql.Actual365Fixed(),
    DC.THIRTY_360_US: ql.Thirty360(ql.Thirty360.USA),
}


@pytest.mark.parametrize("dc", list(ORACLES))
def test_simple_day_counts_match_quantlib(dc):
    mismatches = []
    for a, b in random_pairs():
        ours = year_fraction(dc, a, b)
        theirs = ORACLES[dc].yearFraction(qd(a), qd(b))
        if not close(ours, theirs):
            mismatches.append((a, b, ours, theirs))
    assert not mismatches, f"{len(mismatches)} mismatches, first: {mismatches[:5]}"


@pytest.mark.parametrize("a, b", [
    # The February / 31st edge cases from the golden tests, checked against QuantLib too:
    # the order the 30/360 US rules are applied in matters for exactly these.
    (date(2025, 1, 31), date(2025, 3, 31)),
    (date(2025, 2, 28), date(2025, 8, 31)),
    (date(2025, 2, 28), date(2025, 3, 31)),
    (date(2024, 2, 29), date(2025, 2, 28)),
    (date(2024, 2, 28), date(2024, 3, 31)),
    (date(2024, 2, 29), date(2024, 3, 31)),
])
def test_thirty_360_us_february_edges_match_quantlib(a, b):
    assert close(year_fraction(DC.THIRTY_360_US, a, b), ORACLES[DC.THIRTY_360_US].yearFraction(qd(a), qd(b)))


def test_isma_matches_quantlib_inside_a_reference_period():
    oracle = ql.ActualActual(ql.ActualActual.ISMA)
    rng = random.Random(SEED + 1)
    for _ in range(N):
        months = rng.choice([1, 3, 6, 12])
        ref_start = random_date(rng)
        ref_end = add_months(ref_start, months)
        n = (ref_end - ref_start).days
        a = ref_start + timedelta(days=rng.randrange(0, n + 1))
        b = a + timedelta(days=rng.randrange(0, (ref_end - a).days + 1))
        ours = year_fraction(DC.ACT_ACT_ISMA, a, b, (ref_start, ref_end), 12 // months)
        theirs = oracle.yearFraction(qd(a), qd(b), qd(ref_start), qd(ref_end))
        assert close(ours, theirs), (a, b, ref_start, ref_end, ours, theirs)
