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
from datetime import date, timedelta
from decimal import Decimal

from .calendar import BusinessDayConvention
from .dates import is_end_of_month
from .daycount import DayCount
from .instruments import BondSpec, CouponRule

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


# ---------- random bonds and markets (out-of-sample testing, sample data, benchmarks) ----------

VALUATION_DATE = date(2026, 12, 7)   # a Monday; every generated quote settles on this date
YIELD_QUANTUM = Decimal("0.000001")
PRICE_QUANTUM = Decimal("0.0001")


def _random_terms(rng: random.Random, settlement: date) -> dict:
    """Economic terms of one bond 'type'. Issue on or before settlement, maturity after it."""
    issue = settlement - timedelta(days=rng.randrange(0, 3650))
    maturity = settlement + timedelta(days=rng.randrange(7, 30 * 365))
    coupon = Decimal(0) if rng.random() < 0.1 else Decimal(rng.randrange(25, 1200)) / 10000
    return dict(
        coupon_rate=coupon,
        issue_date=issue,
        maturity_date=maturity,
        frequency=rng.choice([1, 2, 2, 2, 4, 12]),
        day_count=rng.choice(list(DayCount)),
        business_day_convention=rng.choice(list(BusinessDayConvention)),
        calendar=rng.choice(["SAMPLE", "WEEKENDS_ONLY"]),
        end_of_month=is_end_of_month(maturity) and rng.random() < 0.5,
        coupon_rule=CouponRule.FIXED_PER_PERIOD if rng.random() < 0.2 else CouponRule.ACCRUAL_FRACTION,
    )


def _approx_clean_price(coupon: float, ytm: float, years: float) -> float:
    """Annual-pay approximation, only to make a plausible clean-price QUOTE. Never used to
    price: the engine solves the exact yield from whatever quote it is given."""
    if abs(ytm) < 1e-9:
        return 100.0 * (1 + coupon * years)
    disc = (1 + ytm) ** -years
    return 100.0 * (coupon / ytm * (1 - disc) + disc)


def generate_market(seed: int, n_bonds: int, n_types: int | None = None,
                    settlement: date = VALUATION_DATE):
    """-> (specs, quotes). Bonds are drawn from n_types term sheets (default n_bonds // 20),
    as real markets have many positions in the same issues; ids and face amounts differ.
    Half the quotes are yields (-1% .. 15%), half clean prices."""
    from .batch import Quote, QuoteType
    rng = random.Random(seed)
    n_types = n_types or max(1, n_bonds // 20)
    templates = [_random_terms(rng, settlement) for _ in range(n_types)]
    specs, quotes = [], []
    for i in range(n_bonds):
        terms = rng.choice(templates)
        spec = BondSpec(bond_id=f"B{i:06d}", face=Decimal(rng.choice([1_000, 10_000, 100_000, 1_000_000])),
                        **terms)
        specs.append(spec)
        ytm = rng.randrange(-100, 1500) / 10000
        if rng.random() < 0.5:
            quotes.append(Quote(spec.bond_id, settlement, QuoteType.YIELD, _dec(ytm, YIELD_QUANTUM)))
        else:
            years = (spec.maturity_date - settlement).days / 365.25
            clean = _approx_clean_price(float(spec.coupon_rate), ytm, years)
            quotes.append(Quote(spec.bond_id, settlement, QuoteType.CLEAN_PRICE, _dec(clean, PRICE_QUANTUM)))
    return specs, quotes
