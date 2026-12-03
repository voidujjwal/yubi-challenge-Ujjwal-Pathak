"""Term-sheet definition (BondSpec). Validated on construction so bad input fails at the
boundary with a typed error instead of deep inside pricing."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

from .calendar import BusinessDayConvention
from .dates import parse_date
from .daycount import DayCount
from .errors import InvalidBondSpecError

ALLOWED_FREQUENCIES = (1, 2, 4, 12)


def _decimal_field(name: str, value) -> Decimal:
    if isinstance(value, float):
        raise InvalidBondSpecError(f"{name}: floats not accepted, pass a str or Decimal")
    try:
        result = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        raise InvalidBondSpecError(f"{name}: not a number: {value!r}") from None
    if not result.is_finite():
        raise InvalidBondSpecError(f"{name}: must be finite, got {value!r}")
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
        try:
            set_(self, "frequency", int(self.frequency))
        except (TypeError, ValueError):
            raise InvalidBondSpecError(f"frequency: not an integer: {self.frequency!r}") from None

        if self.face <= 0:
            raise InvalidBondSpecError(f"{self.bond_id}: face must be positive, got {self.face}")
        if self.coupon_rate < 0:
            raise InvalidBondSpecError(f"{self.bond_id}: coupon_rate must be >= 0, got {self.coupon_rate}")
        if self.frequency not in ALLOWED_FREQUENCIES:
            raise InvalidBondSpecError(
                f"{self.bond_id}: frequency must be one of {ALLOWED_FREQUENCIES}, got {self.frequency}")
        if self.maturity_date <= self.issue_date:
            raise InvalidBondSpecError(
                f"{self.bond_id}: maturity {self.maturity_date} must be after issue {self.issue_date}")
        fcd = self.first_coupon_date
        if fcd is not None and not (self.issue_date < fcd <= self.maturity_date):
            raise InvalidBondSpecError(
                f"{self.bond_id}: first_coupon_date {fcd} must be in (issue, maturity]")

    @property
    def is_zero_coupon(self) -> bool:
        return self.coupon_rate == 0

    @property
    def months_per_period(self) -> int:
        return 12 // self.frequency
