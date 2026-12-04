"""Holiday calendars and business-day adjustment.

A calendar is data, not code: weekends (Sat/Sun) plus
  - fixed annual holidays given as "MM-DD" (e.g. "12-25"), applied to every year, and
  - one-off dates given as "YYYY-MM-DD" (moveable feasts, ad-hoc closures).
Calendars are loaded from data/holidays.json. Adding a market means adding data.
"""

import json
from dataclasses import dataclass
from datetime import date, timedelta
from enum import Enum
from pathlib import Path

from .dates import parse_date
from .errors import InvalidDateError, UnknownConventionError


class BusinessDayConvention(Enum):
    UNADJUSTED = "UNADJUSTED"
    FOLLOWING = "FOLLOWING"                    # next business day
    MODIFIED_FOLLOWING = "MODIFIED_FOLLOWING"  # next, unless that changes the month -> previous
    PRECEDING = "PRECEDING"                    # previous business day
    MODIFIED_PRECEDING = "MODIFIED_PRECEDING"  # previous, unless that changes the month -> next

    @classmethod
    def parse(cls, value) -> "BusinessDayConvention":
        if isinstance(value, cls):
            return value
        try:
            return cls(str(value).strip().upper())
        except ValueError:
            raise UnknownConventionError(f"unknown business-day convention {value!r}",
                                         code="UNKNOWN_BUSINESS_DAY_CONVENTION") from None


@dataclass(frozen=True)
class HolidayCalendar:
    name: str
    fixed_annual: frozenset = frozenset()   # {(month, day), ...}
    dates: frozenset = frozenset()          # {date, ...}

    def is_business_day(self, d: date) -> bool:
        if d.weekday() >= 5:  # 5 = Saturday, 6 = Sunday
            return False
        return (d.month, d.day) not in self.fixed_annual and d not in self.dates

    def adjust(self, d: date, convention: BusinessDayConvention) -> date:
        if convention is BusinessDayConvention.UNADJUSTED or self.is_business_day(d):
            return d
        if convention is BusinessDayConvention.FOLLOWING:
            return self._roll(d, +1)
        if convention is BusinessDayConvention.PRECEDING:
            return self._roll(d, -1)
        if convention is BusinessDayConvention.MODIFIED_FOLLOWING:
            rolled = self._roll(d, +1)
            return rolled if rolled.month == d.month else self._roll(d, -1)
        if convention is BusinessDayConvention.MODIFIED_PRECEDING:
            rolled = self._roll(d, -1)
            return rolled if rolled.month == d.month else self._roll(d, +1)
        raise UnknownConventionError(f"unhandled convention {convention!r}")

    def add_business_days(self, d: date, n: int) -> date:
        """Move forward n business days (used for T+n settlement)."""
        while n > 0:
            d = self._roll(d + timedelta(days=1), +1)
            n -= 1
        return d

    def _roll(self, d: date, step: int) -> date:
        while not self.is_business_day(d):
            d += timedelta(days=step)
        return d


WEEKENDS_ONLY = HolidayCalendar("WEEKENDS_ONLY")


def _parse_month_day(text: str) -> tuple:
    try:
        month, day = (int(p) for p in text.split("-"))
        date(2000, month, day)  # 2000 is a leap year, so "02-29" is accepted
    except (ValueError, TypeError):
        raise InvalidDateError(f"expected MM-DD for fixed holiday, got {text!r}") from None
    return month, day


def load_calendars(path) -> dict:
    """Read holidays.json -> {name: HolidayCalendar}. WEEKENDS_ONLY is always present."""
    raw = json.loads(Path(path).read_text())
    calendars = {WEEKENDS_ONLY.name: WEEKENDS_ONLY}
    for name, spec in raw.items():
        calendars[name] = HolidayCalendar(
            name=name,
            fixed_annual=frozenset(_parse_month_day(s) for s in spec.get("fixed_annual", [])),
            dates=frozenset(parse_date(s) for s in spec.get("dates", [])),
        )
    return calendars


def get_calendar(calendars: dict, name: str) -> HolidayCalendar:
    try:
        return calendars[name]
    except KeyError:
        raise UnknownConventionError(f"unknown calendar {name!r}", code="UNKNOWN_CALENDAR") from None
