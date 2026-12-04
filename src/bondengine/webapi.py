"""JSON in, JSON out: the engine behind one HTTP endpoint (web/api/price.py calls it).

Every number crosses the wire as a STRING, in both directions. A JSON number is a binary
float in most clients, so 0.1 would arrive as 0.1000000000000000055... The request is parsed
with json.loads(parse_float=Decimal), which keeps exactly the digits that were sent, and the
response writes str(Decimal), which keeps every digit the engine computed.

The pricing itself is batch.analyse, the same function every CSV row goes through, so the
web page and `bondengine price` give the same digits for the same input. Standard library
only, like the rest of the engine.

Response, on success (HTTP 200):
    result      every PricingResult field (strings; solver_iterations is an int)
    bond        the term sheet as the engine normalised it
    cash_flows  the whole schedule; the remaining flows also carry t (periods) and their PV
                at the reported yield
    curve       clean and dirty price for yields across ytm +/- 300bp (clipped to the market
                range), with the duration and duration+convexity approximations of the dirty
                price around the reported yield and their errors (exact - approximation)
    engine_ms   wall time of the pricing call
On failure: {"error": {"type", "code", "message"}} with 400 (malformed request),
413 (body too large), 422 (the engine rejected the input) or 500 (a bug).
"""

import json
import time
from decimal import Decimal, InvalidOperation

from .batch import PricingResult, QuoteType, analyse
from .calendar import get_calendar
from .cashflows import cash_flows
from .dates import parse_date
from .decimal_ctx import engine_context, quantize
from .elasticity import DEFAULT_ELASTICITY
from .errors import BondEngineError
from .instruments import BondSpec
from .limits import YIELD_MAX, YIELD_MIN
from .pricing import discount_factor_per_period, price_settled, settle_flows
from .schedule import build_schedule

MAX_BODY_BYTES = 16_384
REQUIRED_BOND_FIELDS = ("face", "coupon_rate", "issue_date", "maturity_date", "frequency",
                        "day_count", "business_day_convention")
OPTIONAL_BOND_FIELDS = ("calendar", "end_of_month", "first_coupon_date", "coupon_rule")
CURVE_HALF_WIDTH = Decimal("0.03")
CURVE_STEPS = 40                        # 41 points


class RequestError(BondEngineError):
    """The request itself is malformed: not JSON, a missing or unknown field, a wrong type."""
    code = "BAD_REQUEST"


def _bond_spec(raw) -> BondSpec:
    if not isinstance(raw, dict):
        raise RequestError("'bond' must be an object")
    missing = [f for f in REQUIRED_BOND_FIELDS if raw.get(f) in (None, "")]
    if missing:
        raise RequestError(f"bond is missing {', '.join(missing)}", code="MISSING_FIELD")
    unknown = sorted(set(raw) - set(REQUIRED_BOND_FIELDS) - set(OPTIONAL_BOND_FIELDS))
    if unknown:
        raise RequestError(f"unknown bond field(s): {', '.join(unknown)}", code="UNKNOWN_FIELD")
    fields = {k: v for k, v in raw.items() if v not in (None, "")}
    if not isinstance(fields.get("end_of_month", False), bool):
        raise RequestError("end_of_month must be true or false")
    if not isinstance(fields.get("calendar", ""), str):
        raise RequestError("calendar must be a string")
    return BondSpec(bond_id="WEB", **fields)


def _elasticity(raw) -> Decimal:
    if raw in (None, ""):
        return DEFAULT_ELASTICITY
    try:
        value = Decimal(raw) if isinstance(raw, (str, Decimal, int)) else None
    except InvalidOperation:
        value = None
    if value is None or not value.is_finite():
        raise RequestError(f"elasticity must be a number, got {raw!r}", code="INVALID_ELASTICITY")
    return value


def _string(value):
    return None if value is None else value if isinstance(value, int) else str(value)


def _cash_flow_rows(spec, flows, settlement, settled, ytm) -> list:
    pvs = settled.present_values(discount_factor_per_period(spec, ytm))
    first_remaining = len(flows) - len(pvs)
    rows = []
    for i, cf in enumerate(flows):
        k = i - first_remaining
        rows.append({
            "accrual_start": cf.period.accrual_start.isoformat(),
            "accrual_end": cf.period.accrual_end.isoformat(),
            "payment_date": cf.period.payment_date.isoformat(),
            "is_stub": cf.period.is_stub,
            "coupon": str(quantize(cf.coupon)),
            "principal": str(quantize(cf.principal)),
            "amount": str(quantize(cf.amount)),
            "remaining": k >= 0,
            "t": str(quantize(settled.times[k])) if k >= 0 else None,
            "pv": str(quantize(pvs[k])) if k >= 0 else None,
        })
    return rows


def _curve(spec, settled, result: PricingResult) -> list:
    """Exact price across yields, beside the Taylor approximations a trader would use."""
    with engine_context():
        lo = max(YIELD_MIN, result.ytm - CURVE_HALF_WIDTH)
        hi = min(YIELD_MAX, result.ytm + CURVE_HALF_WIDTH)
        step = (hi - lo) / CURVE_STEPS
    points = []
    for i in range(CURVE_STEPS + 1):
        with engine_context():
            y = lo + step * i
            dy = y - result.ytm
        price = price_settled(spec, settled, y)
        with engine_context():
            p0, d, c = result.dirty_price, result.modified_duration, result.convexity
            duration_only = p0 * (1 - d * dy)
            with_convexity = p0 * (1 - d * dy + c * dy * dy / 2)
            duration_error = price.dirty - duration_only
            convexity_error = price.dirty - with_convexity
        points.append({"yield": str(quantize(y)), "clean": str(price.clean), "dirty": str(price.dirty),
                       "duration_approx": str(quantize(duration_only)),
                       "convexity_approx": str(quantize(with_convexity)),
                       "duration_error": str(quantize(duration_error)),
                       "convexity_error": str(quantize(convexity_error))})
    return points


def price_request(request: dict, calendars: dict) -> dict:
    """Price one parsed request. Raises BondEngineError (incl. RequestError) on bad input."""
    if not isinstance(request, dict):
        raise RequestError("request body must be a JSON object")
    spec = _bond_spec(request.get("bond"))
    for name in ("settlement_date", "quote_type", "value"):
        if request.get(name) in (None, ""):
            raise RequestError(f"missing {name}", code="MISSING_FIELD")
    settlement = parse_date(request["settlement_date"])
    quote_type = QuoteType.parse(request["quote_type"])
    value = request["value"]
    if not isinstance(value, (str, Decimal)):
        raise RequestError("value must be a decimal string", code="INVALID_VALUE")
    elasticity = _elasticity(request.get("elasticity"))

    flows = cash_flows(spec, build_schedule(spec, get_calendar(calendars, spec.calendar)))
    start = time.perf_counter()
    result = analyse(spec, flows, settlement, quote_type, value, elasticity)
    engine_ms = (time.perf_counter() - start) * 1000
    settled = settle_flows(spec, flows, settlement)

    bond = {f: _string(getattr(spec, f)) for f in REQUIRED_BOND_FIELDS + OPTIONAL_BOND_FIELDS}
    bond.update(day_count=spec.day_count.value, coupon_rule=spec.coupon_rule.value,
                business_day_convention=spec.business_day_convention.value,
                end_of_month=spec.end_of_month)
    return {
        "result": {f: _string(getattr(result, f)) for f in PricingResult.__dataclass_fields__},
        "bond": bond,
        "settlement_date": settlement.isoformat(),
        "quote_type": quote_type.value,
        "elasticity": str(elasticity),
        "cash_flows": _cash_flow_rows(spec, flows, settlement, settled, result.ytm),
        "curve": _curve(spec, settled, result),
        "engine_ms": round(engine_ms, 3),
    }


def _error(status: int, kind: str, code: str, message: str) -> tuple:
    return status, {"error": {"type": kind, "code": code, "message": message}}


def handle_json(body: bytes, calendars: dict) -> tuple:
    """(HTTP status, response dict) for a raw request body. Never raises."""
    if len(body) > MAX_BODY_BYTES:
        return _error(413, "RequestError", "BODY_TOO_LARGE", f"request body over {MAX_BODY_BYTES} bytes")
    try:
        request = json.loads(body, parse_float=Decimal)
    except (ValueError, UnicodeDecodeError) as exc:
        return _error(400, "RequestError", "INVALID_JSON", f"request body is not JSON: {exc}")
    try:
        return 200, price_request(request, calendars)
    except RequestError as exc:
        return _error(400, type(exc).__name__, exc.code, str(exc))
    except BondEngineError as exc:
        return _error(422, type(exc).__name__, exc.code, str(exc))
    except ArithmeticError as exc:      # decimal Overflow / InvalidOperation
        return _error(422, "NumericalError", "NUMERICAL_ERROR",
                      f"arithmetic out of range ({type(exc).__name__}): an input is too large or too small")
    except Exception as exc:            # a bug: say so, keep the server up
        return _error(500, "InternalError", "INTERNAL_ERROR", f"{type(exc).__name__}: {exc}")
