"""Coupon schedule generation.

Rules (see README "Conventions"):
  * Dates are generated BACKWARD from maturity on a regular grid of 12/frequency months.
    Each grid date is computed directly from maturity (maturity - k*months), never by
    stepping from the previous date. Stepping lets a clamped day drift:
    Aug 31 -> Feb 28 -> Aug 28 (wrong). Direct computation gives Aug 31, Feb 28, Aug 31.
  * The front period runs from issue to the first coupon date. It is a stub unless the
    issue date sits exactly on the grid one period before the first coupon.
    - No first_coupon_date: the first coupon is the earliest grid date after issue, so the
      stub is SHORT.
    - Explicit first_coupon_date (must lie on the grid): the stub may be SHORT or LONG.
  * Accrual uses UNADJUSTED dates; payment dates are business-day ADJUSTED.
    So a coupon paid late because of a holiday is still the same amount.
  * Each period carries `ref_dates`: the regular grid dates covering it. A regular period has
    (start, end). A stub starts at the notional grid date on or before issue, e.g. a long stub
    has three: (notional, notional, first_coupon). ACT/ACT ISMA uses these to measure a stub
    in quasi-coupon periods.
"""

from dataclasses import dataclass
from datetime import date

from .calendar import HolidayCalendar
from .dates import add_months, is_end_of_month
from .errors import InvalidBondSpecError
from .instruments import BondSpec


@dataclass(frozen=True)
class Period:
    accrual_start: date   # unadjusted
    accrual_end: date     # unadjusted (the coupon date)
    payment_date: date    # accrual_end adjusted by the business-day convention
    ref_dates: tuple      # regular grid dates covering [accrual_start, accrual_end], ascending
    is_stub: bool


def grid_date(spec: BondSpec, k: int) -> date:
    """The k-th regular date counting back from maturity (k=0 is maturity itself)."""
    eom = spec.end_of_month and is_end_of_month(spec.maturity_date)
    return add_months(spec.maturity_date, -k * spec.months_per_period, eom)


def build_schedule(spec: BondSpec, calendar: HolidayCalendar) -> tuple:
    """Return the Periods from issue to maturity, in ascending date order."""
    boundary = spec.first_coupon_date or spec.issue_date

    # 1. Regular coupon dates: every grid date strictly after the boundary...
    coupon_dates = []
    k = 0
    while grid_date(spec, k) > boundary:
        coupon_dates.append(grid_date(spec, k))
        k += 1
    # ...plus the explicit first coupon date, which must land exactly on the grid.
    if spec.first_coupon_date is not None:
        if grid_date(spec, k) != spec.first_coupon_date:
            raise InvalidBondSpecError(
                f"{spec.bond_id}: first_coupon_date {spec.first_coupon_date} is not on the "
                f"{spec.months_per_period}-month grid back from maturity {spec.maturity_date}",
                code="INVALID_FIRST_COUPON_DATE")
        coupon_dates.append(spec.first_coupon_date)
        k += 1
    coupon_dates.reverse()
    first_coupon_k = len(coupon_dates) - 1  # grid index of the first coupon date

    # 2. Extend the grid back to (or before) issue: these notional dates define the stub.
    while grid_date(spec, k) > spec.issue_date:
        k += 1
    front_refs = tuple(grid_date(spec, i) for i in range(k, first_coupon_k - 1, -1))
    front_is_regular = len(front_refs) == 2 and front_refs[0] == spec.issue_date

    # 3. Build the periods.
    bdc = spec.business_day_convention
    first = coupon_dates[0]
    periods = [Period(spec.issue_date, first, calendar.adjust(first, bdc),
                      front_refs, not front_is_regular)]
    for start, end in zip(coupon_dates, coupon_dates[1:]):
        periods.append(Period(start, end, calendar.adjust(end, bdc), (start, end), False))
    return tuple(periods)
