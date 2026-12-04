"""The single Decimal context used by the engine.

prec=34 matches IEEE decimal128 (34 significant digits), far more than any price needs,
so intermediate rounding never reaches the 10th decimal place we report.
ROUND_HALF_EVEN (banker's rounding) avoids the upward bias of ROUND_HALF_UP over many sums.
Traps turn silent NaN/Infinity into exceptions.

Every public engine function runs inside `engine_context()` so results do not depend on
whatever global context the caller happens to have set.
"""

from decimal import (
    ROUND_HALF_EVEN,
    Context,
    Decimal,
    DivisionByZero,
    InvalidOperation,
    Overflow,
    localcontext,
)

ENGINE_CONTEXT = Context(
    prec=34,
    rounding=ROUND_HALF_EVEN,
    traps=[InvalidOperation, DivisionByZero, Overflow],
)

# Reported values (prices, accrued per 100 face) are quantized to this step.
OUTPUT_QUANTUM = Decimal("1e-10")


def engine_context():
    """Context manager: `with engine_context(): ...`"""
    return localcontext(ENGINE_CONTEXT)


def to_decimal(value) -> Decimal:
    """Convert int/str/Decimal to Decimal. Floats are rejected on purpose: a float like 0.1
    is not 0.1, and silently importing its binary error into money arithmetic is the bug
    this whole module exists to prevent. Convert floats via str() explicitly if you must."""
    if isinstance(value, float):
        raise TypeError("floats are not accepted for money/rates; pass a str or Decimal")
    return Decimal(value)


# quantize() passes its context explicitly instead of entering one: the same prec, rounding
# and traps, without a localcontext() per call (it runs ~10 times per priced quote). A
# private copy, so the flags it collects never leak into ENGINE_CONTEXT or its copies.
_QUANTIZE_CONTEXT = ENGINE_CONTEXT.copy()


def quantize(value: Decimal) -> Decimal:
    """Round a reported value to OUTPUT_QUANTUM with the engine's rounding mode."""
    return value.quantize(OUTPUT_QUANTUM, context=_QUANTIZE_CONTEXT)
