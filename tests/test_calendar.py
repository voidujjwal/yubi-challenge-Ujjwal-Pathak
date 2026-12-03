"""Business-day adjustment on the SAMPLE calendar (data/holidays.json).
Weekdays verified: 2025-08-15 Fri (holiday), 2025-05-31 Sat, 2025-03-01 Sat, 2025-11-30 Sun."""

from datetime import date

import pytest

from bondengine.calendar import WEEKENDS_ONLY, BusinessDayConvention as BDC, get_calendar
from bondengine.errors import UnknownConventionError


def test_holidays_and_weekends(calendars):
    cal = calendars["SAMPLE"]
    assert not cal.is_business_day(date(2025, 8, 15))   # fixed annual holiday (Fri)
    assert not cal.is_business_day(date(2025, 3, 14))   # one-off holiday (Fri)
    assert not cal.is_business_day(date(2025, 8, 16))   # Saturday
    assert cal.is_business_day(date(2025, 8, 14))
    assert WEEKENDS_ONLY.is_business_day(date(2025, 8, 15))


@pytest.mark.parametrize("bdc, expected", [
    (BDC.UNADJUSTED, date(2025, 8, 15)),
    (BDC.FOLLOWING, date(2025, 8, 18)),           # Fri hol -> Sat -> Sun -> Mon
    (BDC.MODIFIED_FOLLOWING, date(2025, 8, 18)),  # same month, so same as FOLLOWING
    (BDC.PRECEDING, date(2025, 8, 14)),
    (BDC.MODIFIED_PRECEDING, date(2025, 8, 14)),
])
def test_holiday_mid_month(calendars, bdc, expected):
    assert calendars["SAMPLE"].adjust(date(2025, 8, 15), bdc) == expected


@pytest.mark.parametrize("bdc, expected", [
    (BDC.FOLLOWING, date(2025, 6, 2)),            # crosses into June
    (BDC.MODIFIED_FOLLOWING, date(2025, 5, 30)),  # would change month -> go back
    (BDC.PRECEDING, date(2025, 5, 30)),
    (BDC.MODIFIED_PRECEDING, date(2025, 5, 30)),
])
def test_weekend_at_month_end(calendars, bdc, expected):
    assert calendars["SAMPLE"].adjust(date(2025, 5, 31), bdc) == expected


@pytest.mark.parametrize("bdc, expected", [
    (BDC.PRECEDING, date(2025, 2, 28)),           # crosses back into February
    (BDC.MODIFIED_PRECEDING, date(2025, 3, 3)),   # would change month -> go forward
    (BDC.FOLLOWING, date(2025, 3, 3)),
])
def test_weekend_at_month_start(calendars, bdc, expected):
    assert calendars["SAMPLE"].adjust(date(2025, 3, 1), bdc) == expected


def test_modified_following_sunday_month_end(calendars):
    assert calendars["SAMPLE"].adjust(date(2025, 11, 30), BDC.MODIFIED_FOLLOWING) == date(2025, 11, 28)


def test_business_day_on_business_day_is_unchanged(calendars):
    for bdc in BDC:
        assert calendars["SAMPLE"].adjust(date(2025, 9, 1), bdc) == date(2025, 9, 1)


def test_add_business_days_skips_holiday_and_weekend(calendars):
    # Thu 14 Aug + 2bd: 15 hol, 16-17 weekend -> 18 (1), 19 (2)
    assert calendars["SAMPLE"].add_business_days(date(2025, 8, 14), 2) == date(2025, 8, 19)


def test_unknown_calendar_and_convention(calendars):
    with pytest.raises(UnknownConventionError):
        get_calendar(calendars, "NOPE")
    with pytest.raises(UnknownConventionError):
        BDC.parse("NEAREST")
