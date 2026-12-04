"""Price elasticity of demand for a bond, expressed per basis point of yield.

MODEL (constant price elasticity, mapped to yield through modified duration)
    E          = %dQ / %dP            (E < 0: a price rise lowers the quantity demanded)
    %dP        ~ -D_mod * dy          (first-order price response to a yield move dy)
 => %dQ        ~ E * (-D_mod * dy)
 Per +1bp (dy = 0.0001), in percent:
    qty_change_pct_per_bp = -E * D_mod * 0.0001 * 100 = -E * D_mod * 0.01
 Example: E = -1.5, D_mod = 5  ->  +0.075% more quantity demanded per +1bp of yield.

WHERE THE LINEAR STEP IS VALID
 The exact price change is %dP = -D_mod dy + (C/2) dy^2 + ...; the linear form drops the
 convexity term, so its relative error is about  C |dy| / (2 D_mod).
 Keeping that error <= 5% requires |dy| <= 0.1 * D_mod / C. Reported per bond, in bp, as
    linear_valid_bp = 0.1 * D_mod / C * 10,000.
 price_change_pct() also gives the exact repriced change so the two can be compared.

WHERE E COMES FROM
 E is a parameter (default -1.5). fit_elasticity() estimates it by ordinary least squares on
     ln Q = a + E ln P
 from order data. The shipped data/sample_orders.csv is SYNTHETIC: generator.generate_orders
 draws it from a known E plus noise with a fixed seed, so the test can check the estimator
 recovers the truth. It is a demonstration of the method, not a market estimate.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .decimal_ctx import engine_context, quantize
from .errors import InvalidMarketDataError
from .instruments import BondSpec
from .pricing import dirty_price_unrounded, to_rate

DEFAULT_ELASTICITY = Decimal("-1.5")
LINEAR_ERROR_LIMIT = Decimal("0.05")          # 5% relative error of the linear price step
BASIS_POINT = Decimal("0.0001")


@dataclass(frozen=True)
class DemandResponse:
    elasticity: Decimal
    qty_change_pct_per_bp: Decimal        # % change in quantity for +1bp of yield
    linear_valid_bp: Decimal | None       # largest |dy| (bp) with <= 5% linear error; None if C = 0


def demand_response(elasticity: Decimal, modified_duration: Decimal, convexity: Decimal) -> DemandResponse:
    with engine_context():
        per_bp = -elasticity * modified_duration * BASIS_POINT * 100
        if convexity > 0:
            valid = 2 * LINEAR_ERROR_LIMIT * modified_duration / convexity * 10000
        else:
            valid = None
    return DemandResponse(elasticity=elasticity, qty_change_pct_per_bp=quantize(per_bp),
                          linear_valid_bp=None if valid is None else quantize(valid))


def price_change_pct(spec: BondSpec, flows: tuple, settlement: date, ytm, dy_bp,
                     modified_duration: Decimal, convexity: Decimal) -> tuple:
    """(linear, second_order, exact) % change in dirty price for a yield move of dy_bp."""
    ytm = to_rate(ytm)
    with engine_context():
        dy = Decimal(dy_bp) * BASIS_POINT
        linear = -modified_duration * dy * 100
        second = (-modified_duration * dy + convexity * dy * dy / 2) * 100
        p0 = dirty_price_unrounded(spec, flows, settlement, ytm)
        p1 = dirty_price_unrounded(spec, flows, settlement, ytm + dy)
        exact = (p1 / p0 - 1) * 100
    return linear, second, exact


@dataclass(frozen=True)
class ElasticityFit:
    elasticity: Decimal       # slope of ln Q on ln P
    intercept: Decimal
    std_error: Decimal        # standard error of the slope
    r_squared: Decimal
    n: int


def fit_elasticity(prices, quantities) -> ElasticityFit:
    """OLS of ln Q on ln P. Prices and quantities must be positive Decimals (or str)."""
    if len(prices) != len(quantities) or len(prices) < 3:
        raise InvalidMarketDataError("need at least 3 (price, quantity) pairs of equal length")
    try:
        prices = [Decimal(p) for p in prices]
        quantities = [Decimal(q) for q in quantities]
    except ArithmeticError:
        raise InvalidMarketDataError("prices and quantities must be numbers") from None
    # Checked explicitly: Decimal(0).ln() returns -Infinity WITHOUT raising.
    if not all(x.is_finite() and x > 0 for x in prices + quantities):
        raise InvalidMarketDataError("prices and quantities must be positive and finite")
    # Checked on the exact inputs: after 34-digit rounding of the mean, identical prices give
    # sxx ~ 1e-66, not 0, so a test on sxx would not catch this.
    if len(set(prices)) < 2:
        raise InvalidMarketDataError("all prices are equal: elasticity is not identifiable")
    with engine_context():
        xs = [p.ln() for p in prices]
        ys = [q.ln() for q in quantities]
        n = len(xs)
        mean_x, mean_y = sum(xs) / n, sum(ys) / n
        sxx = sum((x - mean_x) ** 2 for x in xs)
        sxy = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
        syy = sum((y - mean_y) ** 2 for y in ys)
        slope = sxy / sxx
        intercept = mean_y - slope * mean_x
        sse = sum((y - intercept - slope * x) ** 2 for x, y in zip(xs, ys))
        std_error = (sse / (n - 2) / sxx).sqrt()
        r_squared = 1 - sse / syy if syy > 0 else Decimal(1)
    return ElasticityFit(elasticity=slope, intercept=intercept, std_error=std_error,
                         r_squared=r_squared, n=n)
