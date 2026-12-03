"""Day-count conventions. (Year-fraction functions are added in the next build step.)"""

from enum import Enum

from .errors import UnknownConventionError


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
            raise UnknownConventionError(f"unknown day count {value!r}") from None
