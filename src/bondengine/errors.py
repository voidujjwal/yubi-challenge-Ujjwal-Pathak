"""Typed exceptions. Every failure the engine reports is a subclass of BondEngineError,
so callers can catch one base class, and tests can assert the precise type."""


class BondEngineError(Exception):
    """Base class for all engine errors."""


class InvalidDateError(BondEngineError, ValueError):
    """A date string could not be parsed, or a date is impossible (e.g. 2023-02-29)."""


class InvalidBondSpecError(BondEngineError, ValueError):
    """The term sheet is inconsistent: non-positive face, maturity <= issue, bad frequency..."""


class SettlementError(BondEngineError, ValueError):
    """Settlement date is outside [issue, maturity)."""


class UnknownConventionError(BondEngineError, ValueError):
    """A day-count, business-day convention or calendar name is not recognised."""


class UnknownBondError(BondEngineError, ValueError):
    """A quote refers to a bond_id that is not in the bond file (or is duplicated there)."""


class InvalidMarketDataError(BondEngineError, ValueError):
    """A yield or price input is unusable (e.g. yield <= -frequency, so 1 + y/f <= 0)."""


class NoYieldSolutionError(BondEngineError, ArithmeticError):
    """No yield in the search bracket reproduces the target price."""


class YieldNotConvergedError(BondEngineError, ArithmeticError):
    """The solver hit its iteration cap or failed the Decimal residual check."""


class NumericalError(BondEngineError, ArithmeticError):
    """A computation left the representable range (decimal Overflow / InvalidOperation /
    DivisionByZero), e.g. an input so large that a 34-digit result cannot hold it.
    The batch converts these into error rows instead of letting them stop the run."""


class InternalError(BondEngineError):
    """An unexpected exception inside the engine: a bug, not bad input. The batch reports it
    as an error row (type and message preserved) so one row cannot kill the whole run."""
