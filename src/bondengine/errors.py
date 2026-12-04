"""Typed exceptions. Every failure the engine reports is a subclass of BondEngineError,
so callers can catch one base class, and tests can assert the precise type.

Each error also carries a stable reason `code` (e.g. INVALID_MATURITY): the class says what
kind of failure it is, the code says exactly which rule was broken. Codes go into the results
file and the CLI's rejection breakdown. A class's default code is used when a raise site does
not name a more specific one. `code` is an instance attribute, so it survives pickling to
worker processes (BaseException pickles __dict__).
"""


class BondEngineError(Exception):
    """Base class for all engine errors."""
    code = "ENGINE_ERROR"

    def __init__(self, message: str = "", code: str | None = None):
        super().__init__(message)
        if code is not None:
            self.code = code


class InvalidDateError(BondEngineError, ValueError):
    """A date string could not be parsed, or a date is impossible (e.g. 2023-02-29)."""
    code = "INVALID_DATE"


class InvalidBondSpecError(BondEngineError, ValueError):
    """The term sheet is inconsistent: non-positive face, maturity <= issue, bad frequency..."""
    code = "INVALID_BOND_SPEC"


class SettlementError(BondEngineError, ValueError):
    """Settlement date is outside [issue, maturity)."""
    code = "SETTLEMENT_OUT_OF_RANGE"


class UnknownConventionError(BondEngineError, ValueError):
    """A day-count, business-day convention or calendar name is not recognised."""
    code = "UNKNOWN_CONVENTION"


class UnknownBondError(BondEngineError, ValueError):
    """A quote refers to a bond_id that is not in the bond file (or is duplicated there)."""
    code = "UNKNOWN_BOND_ID"


class InvalidMarketDataError(BondEngineError, ValueError):
    """A yield or price input is unusable (e.g. yield <= -frequency, so 1 + y/f <= 0)."""
    code = "INVALID_MARKET_DATA"


class NoYieldSolutionError(BondEngineError, ArithmeticError):
    """No yield in the search bracket reproduces the target price."""
    code = "NO_YIELD_SOLUTION"


class YieldNotConvergedError(BondEngineError, ArithmeticError):
    """The solver hit its iteration cap or failed the Decimal residual check."""
    code = "YIELD_NOT_CONVERGED"


class NumericalError(BondEngineError, ArithmeticError):
    """A computation left the representable range (decimal Overflow / InvalidOperation /
    DivisionByZero), e.g. an input so large that a 34-digit result cannot hold it.
    The batch converts these into error rows instead of letting them stop the run."""
    code = "NUMERIC_OUT_OF_RANGE"


class InternalError(BondEngineError):
    """An unexpected exception inside the engine: a bug, not bad input. The batch reports it
    as an error row (type and message preserved) so one row cannot kill the whole run."""
    code = "INTERNAL_ERROR"
