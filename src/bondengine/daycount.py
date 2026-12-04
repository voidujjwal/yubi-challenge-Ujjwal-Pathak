"""Day-count conventions: the year fraction between two dates, as a Decimal.

The fraction is a ratio of integers. When it terminates (180/360 = 0.5) the Decimal is exact;
when it does not (1/365) it is correctly rounded to the engine's 34 significant digits, an
error of ~1e-34, far below the 1e-10 output quantum. So year fractions are additive to
within a few units in the 34th digit, not bit-for-bit (see test_actual_conventions_are_additive).

ACT/360        actual days / 360
ACT/365F       actual days / 365
30/360 US      SIA rules (also QuantLib Thirty360.USA), applied in this order:
                 1. if D1 and D2 are both the last day of February -> D2 = 30
                 2. if D1 is the last day of February               -> D1 = 30
                 3. if D2 == 31 and D1 >= 30                         -> D2 = 30
                 4. if D1 == 31                                      -> D1 = 30
               then (360*(Y2-Y1) + 30*(M2-M1) + (D2-D1)) / 360.
               The February rules apply unconditionally (not only to EOM bonds).
ACT/ACT ISMA   (ICMA Rule 251) days / (frequency * days in the reference period).
               A stub is split over the regular "quasi-coupon" periods that cover it
               (Period.ref_dates); each piece is measured against its own period length.
               A regular period is therefore always exactly 1/frequency.
"""

from datetime import date
from decimal import Decimal
from enum import Enum

from .dates import is_end_of_month
from .decimal_ctx import engine_context
from .errors import InvalidDateError, UnknownConventionError


class DayCount(Enum):
    ACT_360 = "ACT_360"
    ACT_365F = "ACT_365F"
    THIRTY_360_US = "THIRTY_360_US"
    ACT_ACT_ISMA = "ACT_ACT_ISMA"

    @classmethod
    def parse(cls, value) -> "DayCount":
        if isinstance(value, cls):
            return value
        try:
            return cls(str(value).strip().upper())
        except ValueError:
            raise UnknownConventionError(f"unknown day count {value!r}", code="UNKNOWN_DAY_COUNT") from None


def _is_last_of_february(d: date) -> bool:
    return d.month == 2 and is_end_of_month(d)


def thirty_360_us_days(start: date, end: date) -> int:
    """Day count numerator under 30/360 US (SIA rule order, see module docstring)."""
    d1, d2 = start.day, end.day
    if _is_last_of_february(start) and _is_last_of_february(end):
        d2 = 30
    if _is_last_of_february(start):
        d1 = 30
    if d2 == 31 and d1 >= 30:
        d2 = 30
    if d1 == 31:
        d1 = 30
    return 360 * (end.year - start.year) + 30 * (end.month - start.month) + (d2 - d1)


def _isma(start: date, end: date, ref_dates: tuple, frequency: int) -> Decimal:
    """Sum, over each quasi-coupon period [a, b] in ref_dates, of
    (days of [start, end] that fall inside [a, b]) / (frequency * days in [a, b])."""
    if ref_dates is None or len(ref_dates) < 2 or frequency is None:
        raise InvalidDateError("ACT/ACT ISMA needs ref_dates (>= 2 dates) and a frequency")
    if start < ref_dates[0] or end > ref_dates[-1]:
        raise InvalidDateError(f"[{start}, {end}] is outside reference dates {ref_dates}")
    total = Decimal(0)
    for a, b in zip(ref_dates, ref_dates[1:]):
        overlap = (min(end, b) - max(start, a)).days
        if overlap > 0:
            total += Decimal(overlap) / (frequency * (b - a).days)
    return total


def year_fraction(day_count: DayCount, start: date, end: date,
                  ref_dates: tuple = None, frequency: int = None) -> Decimal:
    """Year fraction from start to end (end >= start).
    ref_dates and frequency are only used by ACT/ACT ISMA."""
    if end < start:
        raise InvalidDateError(f"end {end} is before start {start}")
    with engine_context():
        if day_count is DayCount.ACT_360:
            return Decimal((end - start).days) / 360
        if day_count is DayCount.ACT_365F:
            return Decimal((end - start).days) / 365
        if day_count is DayCount.THIRTY_360_US:
            return Decimal(thirty_360_us_days(start, end)) / 360
        if day_count is DayCount.ACT_ACT_ISMA:
            return _isma(start, end, ref_dates, frequency)
    raise UnknownConventionError(f"unhandled day count {day_count!r}")
