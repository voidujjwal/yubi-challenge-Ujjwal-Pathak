"""Deterministic generators of synthetic data from a fixed seed.

Same seed -> same output. random.Random is a fixed algorithm (Mersenne Twister) and every
float it draws is rounded to a fixed number of decimals (repr -> Decimal -> quantize) before
it is stored, so float formatting never leaks into the data. Floats are only used here to
DRAW numbers, never as stored amounts.
Precise limit: math.log / math.exp come from the platform C library, which may differ in the
last bit between platforms. That can only change a value if it lands within ~1e-12 of a
rounding boundary. The shipped sample files are generated once and committed, and a test
checks the generator still reproduces them in the Docker image.
"""

import math
import random
from decimal import Decimal

ORDER_PRICE_QUANTUM = Decimal("0.0001")


def _dec(x: float, quantum: Decimal) -> Decimal:
    return Decimal(repr(x)).quantize(quantum)


def generate_orders(seed: int, n: int, true_elasticity: Decimal, noise_sd: float = 0.10,
                    base_quantity: int = 100_000, price_low: float = 90.0, price_high: float = 110.0):
    """Synthetic orders following ln Q = ln(base) + E ln(P/100) + noise, noise ~ N(0, sd).
    Returns a list of (order_id, price, quantity) with Decimal price (4 dp) and int quantity."""
    rng = random.Random(seed)
    e = float(true_elasticity)
    rows = []
    for i in range(n):
        price = _dec(rng.uniform(price_low, price_high), ORDER_PRICE_QUANTUM)
        ln_q = math.log(base_quantity) + e * math.log(float(price) / 100) + rng.gauss(0.0, noise_sd)
        rows.append((f"ORD{i:05d}", price, max(1, round(math.exp(ln_q)))))
    return rows
