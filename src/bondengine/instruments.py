"""Term-sheet definition (BondSpec). Validated on construction so bad input fails at the
boundary with a typed error instead of deep inside pricing."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from enum import Enum

from .calendar import BusinessDayConvention
from .dates import parse_date
from .daycount import DayCount
from .errors import InvalidBondSpecError, UnknownConventionError
from .limits import COUPON_RATE_MAX, FACE_MAX

ALLOWED_FREQUENCIES = (1, 2, 4, 12)


class CouponRule(Enum):
    """How a coupon amount is derived from the annual rate (see cashflows.coupon_fraction).

    ACCRUAL_FRACTION: coupon = face x rate x DCF(start, end). Varies per period under ACT/360.
    FIXED_PER_PERIOD: coupon = face x rate / f for a regular period; a stub is prorated by the
                      bond's day count within each quasi-coupon period.
    """
    ACCRUAL_FRACTION = "ACCRUAL_FRACTION"
    FIXED_PER_PERIOD = "FIXED_PER_PERIOD"

    @classmethod
    def parse(cls, value) -> "CouponRule":
        if isinstance(value, cls):
            return value
        try:
            return cls(str(value).strip().upper())
        except ValueError:
            raise UnknownConventionError(f"unknown coupon rule {value!r}", code="UNKNOWN_COUPON_RULE") from None


def _decimal_field(name: str, value) -> Decimal:
    code = f"INVALID_{name.upper()}"
    if isinstance(value, float):
        raise InvalidBondSpecError(f"{name}: floats not accepted, pass a str or Decimal", code=code)
    try:
        result = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        raise InvalidBondSpecError(f"{name}: not a number: {value!r}", code=code) from None
    if not result.is_finite():
        raise InvalidBondSpecError(f"{name}: must be finite, got {value!r}", code=code)
    return result


@dataclass(frozen=True)
class BondSpec:
    """A fixed-rate bullet bond.

    frequency is the number of coupons per year. For a zero-coupon bond (coupon_rate == 0)
    it is still required: it sets the yield compounding frequency and the quasi-coupon
    grid that the street price formula counts periods on.
    """

    bond_id: str
    face: Decimal
    coupon_rate: Decimal
    issue_date: date
    maturity_date: date
    frequency: int
    day_count: DayCount
    business_day_convention: BusinessDayConvention
    calendar: str = "WEEKENDS_ONLY"
    end_of_month: bool = False
    first_coupon_date: date | None = None
    coupon_rule: CouponRule = CouponRule.ACCRUAL_FRACTION

    def __post_init__(self):
        # Normalise loosely-typed input (CSV strings) in place; frozen requires object.__setattr__.
        set_ = object.__setattr__
        set_(self, "face", _decimal_field("face", self.face))
        set_(self, "coupon_rate", _decimal_field("coupon_rate", self.coupon_rate))
        set_(self, "issue_date", parse_date(self.issue_date))
        set_(self, "maturity_date", parse_date(self.maturity_date))
        if self.first_coupon_date is not None:
            set_(self, "first_coupon_date", parse_date(self.first_coupon_date))
        set_(self, "day_count", DayCount.parse(self.day_count))
        set_(self, "business_day_convention", BusinessDayConvention.parse(self.business_day_convention))
        set_(self, "coupon_rule", CouponRule.parse(self.coupon_rule))
        try:
            set_(self, "frequency", int(self.frequency))
        except (TypeError, ValueError):
            raise InvalidBondSpecError(f"frequency: not an integer: {self.frequency!r}",
                                       code="INVALID_FREQUENCY") from None

        if not 0 < self.face <= FACE_MAX:
            raise InvalidBondSpecError(f"{self.bond_id}: face must be in (0, {FACE_MAX}], got {self.face}",
                                       code="INVALID_FACE")
        if not 0 <= self.coupon_rate <= COUPON_RATE_MAX:
            raise InvalidBondSpecError(
                f"{self.bond_id}: coupon_rate must be in [0, {COUPON_RATE_MAX}], got {self.coupon_rate}",
                code="INVALID_COUPON_RATE")
        if self.frequency not in ALLOWED_FREQUENCIES:
            raise InvalidBondSpecError(
                f"{self.bond_id}: frequency must be one of {ALLOWED_FREQUENCIES}, got {self.frequency}",
                code="INVALID_FREQUENCY")
        if self.maturity_date <= self.issue_date:
            raise InvalidBondSpecError(
                f"{self.bond_id}: maturity {self.maturity_date} must be after issue {self.issue_date}",
                code="INVALID_MATURITY")
        fcd = self.first_coupon_date
        if fcd is not None and not (self.issue_date < fcd <= self.maturity_date):
            raise InvalidBondSpecError(
                f"{self.bond_id}: first_coupon_date {fcd} must be in (issue, maturity]",
                code="INVALID_FIRST_COUPON_DATE")

    @property
    def is_zero_coupon(self) -> bool:
        return self.coupon_rate == 0

    @property
    def months_per_period(self) -> int:
        return 12 // self.frequency
