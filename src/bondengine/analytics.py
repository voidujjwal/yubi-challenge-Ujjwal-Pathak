"""Risk measures, computed in Decimal from the same (amount, t) pairs as the price.

With t_k in coupon periods, v = 1/(1 + y/f), PV_k = a_k v^t_k and P = sum PV_k (dirty):

  Macaulay duration (years)  D_mac = sum (t_k/f) PV_k / P
  Modified duration          D_mod = D_mac / (1 + y/f)               = -(dP/dy) / P
  Convexity                  C     = sum t_k (t_k + 1) PV_k / (f^2 (1 + y/f)^2 P)
                                                                     = (d2P/dy2) / P
  DV01 (per 100 face)        D_mod * P * 0.0001   (price fall for a +1bp move, first order)
  DV01 (position)            DV01 per 100 * face / 100

The closed forms follow from differentiating P(y) term by term; the property tests check
them against central finite differences of the Decimal price, which is independent of
these formulas.
Durations and convexity are reported rounded to 1e-10 (they are not money, but rounding
keeps output byte-for-byte reproducible); DV01 is rounded like a price.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .decimal_ctx import engine_context, quantize
from .instruments import BondSpec
from .pricing import discount_factor_per_period, flow_times, to_rate

BASIS_POINT = Decimal("0.0001")


@dataclass(frozen=True)
class RiskMeasures:
    macaulay_duration: Decimal   # years
    modified_duration: Decimal   # years
    convexity: Decimal           # years^2
    dv01: Decimal                # per 100 face
    dv01_position: Decimal       # for the bond's face amount


def risk_measures_unrounded(spec: BondSpec, flows: tuple, settlement: date, ytm) -> tuple:
    """(dirty, macaulay, modified, convexity) without output rounding."""
    ytm = to_rate(ytm)
    pairs = flow_times(spec, flows, settlement)
    v = discount_factor_per_period(spec, ytm)
    f = spec.frequency
    with engine_context():
        discount = v ** pairs[0][1]          # one fractional power; then t grows by 1 per flow
        price = time_weighted = convexity_sum = Decimal(0)
        for amount, t in pairs:
            pv = amount * discount
            price += pv
            time_weighted += t * pv
            convexity_sum += t * (t + 1) * pv
            discount *= v
        base = 1 + ytm / f
        macaulay = time_weighted / (f * price)
        modified = macaulay / base
        convexity = convexity_sum / (f * f * base * base * price)
    return price, macaulay, modified, convexity


def risk_measures(spec: BondSpec, flows: tuple, settlement: date, ytm) -> RiskMeasures:
    price, macaulay, modified, convexity = risk_measures_unrounded(spec, flows, settlement, ytm)
    with engine_context():
        dv01 = modified * price * BASIS_POINT
        dv01_position = dv01 * spec.face / 100
    return RiskMeasures(
        macaulay_duration=quantize(macaulay),
        modified_duration=quantize(modified),
        convexity=quantize(convexity),
        dv01=quantize(dv01),
        dv01_position=quantize(dv01_position),
    )
