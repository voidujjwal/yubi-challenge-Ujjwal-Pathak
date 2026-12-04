"""Date helpers: strict parsing and month arithmetic. Pure functions on datetime.date."""

import calendar as _stdlib_calendar
import re
from datetime import date

from .errors import InvalidDateError

_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def parse_date(value) -> date:
    """Accept a date or a strict 'YYYY-MM-DD' string. Anything else raises InvalidDateError.
    Strict on purpose: '2024-2-3' or '03/02/2024' are ambiguous across locales."""
    if isinstance(value, date):
        return value
    if not isinstance(value, str) or not _ISO_DATE.match(value):
        raise InvalidDateError(f"expected YYYY-MM-DD, got {value!r}", code="MALFORMED_DATE")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:  # e.g. 2023-02-29, 2024-13-01
        raise InvalidDateError(f"impossible date {value!r}: {exc}", code="IMPOSSIBLE_DATE") from None


_MONTH_DAYS = (0, 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


def days_in_month(year: int, month: int) -> int:
    # Table + leap rule: what calendar.monthrange returns, without also computing a weekday.
    return 29 if month == 2 and _stdlib_calendar.isleap(year) else _MONTH_DAYS[month]


def is_end_of_month(d: date) -> bool:
    return d.day == days_in_month(d.year, d.month)


def add_months(d: date, months: int, end_of_month: bool = False) -> date:
    """Shift d by a whole number of months.

    The day is clamped to the target month's length (Jan 31 + 1m -> Feb 28/29).
    If end_of_month is True and d is the last day of its month, the result is the last
    day of the target month (Feb 28 + 1m -> Mar 31, not Mar 28)."""
    total = d.year * 12 + (d.month - 1) + months
    year, month = divmod(total, 12)
    month += 1
    last = days_in_month(year, month)
    if end_of_month and is_end_of_month(d):
        return date(year, month, last)
    return date(year, month, min(d.day, last))
