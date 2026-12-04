"""Economic sanity limits: where a result stops being mathematically valid and starts being
meaningless. One module, so every bound is in one place and can be defended in one place.

TERM SHEET (checked in BondSpec, so they hold for every caller):
  COUPON_RATE_MAX  100% a year. No fixed-rate bond pays more; anything larger is a data error
                   (a coupon of 5 entered as 5 instead of 0.05, or 1e400).
  FACE_MAX         1e15. With prices below ~1e4 per 100, every position amount then fits in
                   34 significant digits with 10 decimals, so Decimal never runs out of room.

MARKET (checked where quotes enter: batch.analyse):
  YIELD_MIN  -10%. The most negative sovereign yields on record are around -1% to -3%;
             -10% leaves room for any real market and still rejects the pole at y = -f.
  YIELD_MAX  100%. Above this a bond is distressed and trades on price (recovery), not yield;
             a 1,000%+ yield is almost always a mis-keyed price.
  A YIELD quote outside the range is InvalidMarketDataError. A CLEAN_PRICE quote is solved
  only inside the range; if no yield in it reproduces the price -> NoYieldSolutionError.
The core functions (price_flows, solve_yield) stay valid on the whole mathematical domain
1 + y/f > 0; the property tests use them there.
"""

from decimal import Decimal

COUPON_RATE_MAX = Decimal("1")
FACE_MAX = Decimal("1e15")
YIELD_MIN = Decimal("-0.10")
YIELD_MAX = Decimal("1.00")
