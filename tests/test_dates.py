from datetime import date

import pytest

from bondengine.dates import add_months, days_in_month, is_end_of_month, parse_date
from bondengine.errors import InvalidDateError


def test_parse_valid():
    assert parse_date("2024-02-29") == date(2024, 2, 29)
    assert parse_date(date(2024, 1, 1)) == date(2024, 1, 1)


@pytest.mark.parametrize("bad", ["2023-02-29", "2024-13-01", "2024-02-30", "15/06/2025",
                                 "2024-2-3", "", "20240101", None, 20240101])
def test_parse_rejects_malformed(bad):
    with pytest.raises(InvalidDateError):
        parse_date(bad)


def test_add_months_clamps_to_short_month():
    assert add_months(date(2025, 1, 31), 1) == date(2025, 2, 28)
    assert add_months(date(2024, 1, 31), 1) == date(2024, 2, 29)  # leap year
    assert add_months(date(2025, 3, 31), -1) == date(2025, 2, 28)


def test_add_months_end_of_month_rule():
    # Without EOM, Feb 28 + 6m keeps day 28; with EOM it snaps to the month end.
    assert add_months(date(2025, 2, 28), 6) == date(2025, 8, 28)
    assert add_months(date(2025, 2, 28), 6, end_of_month=True) == date(2025, 8, 31)
    # EOM only applies when the start date is itself month-end.
    assert add_months(date(2025, 2, 27), 6, end_of_month=True) == date(2025, 8, 27)


def test_add_months_crosses_years():
    assert add_months(date(2025, 11, 15), 3) == date(2026, 2, 15)
    assert add_months(date(2025, 2, 15), -14) == date(2023, 12, 15)


def test_is_end_of_month():
    assert is_end_of_month(date(2024, 2, 29))
    assert is_end_of_month(date(2025, 2, 28))
    assert not is_end_of_month(date(2024, 2, 28))


def test_days_in_month_matches_the_stdlib_calendar_for_every_month_of_every_year():
    # The table + leap rule replaced calendar.monthrange; 1900/2100 (not leap) and 2000 (leap)
    # are inside the range.
    import calendar
    assert all(days_in_month(y, m) == calendar.monthrange(y, m)[1]
               for y in range(1, 10_000) for m in range(1, 13))
