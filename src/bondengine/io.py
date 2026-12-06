"""CSV reading and writing. Numbers are read as Decimal strings, never as floats.

Bad rows do not abort a file: an invalid bond is stored as its typed error under its id
(quotes for it then report that error), and quote fields are validated at pricing time.
"""

import csv
import io
from decimal import Decimal
from pathlib import Path

from .errors import BondEngineError, InvalidBondSpecError, UnknownBondError
from .instruments import BondSpec

ORDER_FIELDS = ("order_id", "price", "quantity")
BOND_FIELDS = ("bond_id", "face", "coupon_rate", "issue_date", "maturity_date", "frequency",
               "day_count", "business_day_convention", "calendar", "end_of_month",
               "first_coupon_date", "coupon_rule")
QUOTE_FIELDS = ("bond_id", "settlement_date", "quote_type", "value")
RESULT_FIELDS = ("bond_id", "settlement_date", "quote_type", "quote_value", "status", "error_code",
                 "ytm", "clean_price", "dirty_price", "accrued_interest", "accrued_amount",
                 "macaulay_duration", "modified_duration", "convexity", "dv01", "dv01_position",
                 "qty_change_pct_per_bp", "linear_valid_bp", "solver_iterations", "error_message")


def _writer(path, header):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    fh = open(path, "w", newline="")
    writer = csv.writer(fh, lineterminator="\n")
    writer.writerow(header)
    return fh, writer


# ---------- orders ----------

def write_orders(path, rows) -> None:
    fh, writer = _writer(path, ORDER_FIELDS)
    with fh:
        for order_id, price, quantity in rows:
            writer.writerow((order_id, str(price), str(quantity)))


def read_orders(path):
    """-> (prices, quantities) as lists of Decimal."""
    prices, quantities = [], []
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            prices.append(Decimal(row["price"]))
            quantities.append(Decimal(row["quantity"]))
    return prices, quantities


# ---------- bonds ----------

def _parse_bool(text: str) -> bool:
    value = (text or "").strip().lower()
    if value in ("true", "1", "yes"):
        return True
    if value in ("false", "0", "no", ""):
        return False
    raise InvalidBondSpecError(f"end_of_month must be true/false, got {text!r}", code="INVALID_END_OF_MONTH")


def bond_from_row(row: dict) -> BondSpec:
    fields = {k: (row.get(k) or "").strip() for k in BOND_FIELDS}
    return BondSpec(
        bond_id=fields["bond_id"], face=fields["face"], coupon_rate=fields["coupon_rate"],
        issue_date=fields["issue_date"], maturity_date=fields["maturity_date"],
        frequency=fields["frequency"], day_count=fields["day_count"],
        business_day_convention=fields["business_day_convention"],
        calendar=fields["calendar"] or "WEEKENDS_ONLY",
        end_of_month=_parse_bool(fields["end_of_month"]),
        first_coupon_date=fields["first_coupon_date"] or None,
        coupon_rule=fields["coupon_rule"] or "ACCRUAL_FRACTION",
    )


def read_bonds(path) -> dict:
    """-> {bond_id: BondSpec or the BondEngineError explaining why that row is invalid}."""
    with open(path, newline="") as fh:
        return bonds_from_csv(fh)


def bonds_from_csv(fh) -> dict:
    """read_bonds on an open text stream: the file path and the web upload share it."""
    bonds = {}
    for row in csv.DictReader(fh):
        bond_id = (row.get("bond_id") or "").strip()
        if bond_id in bonds:
            bonds[bond_id] = UnknownBondError(f"bond_id {bond_id!r} appears more than once",
                                              code="DUPLICATE_BOND_ID")
            continue
        try:
            bonds[bond_id] = bond_from_row(row)
        except BondEngineError as exc:
            bonds[bond_id] = exc
    return bonds


def write_bonds(path, specs) -> None:
    fh, writer = _writer(path, BOND_FIELDS)
    with fh:
        for s in specs:
            writer.writerow((s.bond_id, str(s.face), str(s.coupon_rate), s.issue_date.isoformat(),
                             s.maturity_date.isoformat(), s.frequency, s.day_count.value,
                             s.business_day_convention.value, s.calendar,
                             "true" if s.end_of_month else "false",
                             s.first_coupon_date.isoformat() if s.first_coupon_date else "",
                             s.coupon_rule.value))


# ---------- quotes and results ----------

def read_quotes(path) -> list:
    with open(path, newline="") as fh:
        return quotes_from_csv(fh)


def quotes_from_csv(fh) -> list:
    """read_quotes on an open text stream: the file path and the web upload share it."""
    from .batch import Quote
    return [Quote(bond_id=(r.get("bond_id") or "").strip(),
                  settlement_date=(r.get("settlement_date") or "").strip(),
                  quote_type=(r.get("quote_type") or "").strip(),
                  value=(r.get("value") or "").strip())
            for r in csv.DictReader(fh)]


def write_quotes(path, quotes) -> None:
    fh, writer = _writer(path, QUOTE_FIELDS)
    with fh:
        for q in quotes:
            writer.writerow((q.bond_id, str(q.settlement_date), getattr(q.quote_type, "value", q.quote_type),
                             str(q.value)))


def _cell(value) -> str:
    return "" if value is None else str(value)


def write_results(path, rows) -> None:
    fh, writer = _writer(path, RESULT_FIELDS)
    with fh:
        _write_result_rows(writer, rows)


def results_csv(rows) -> str:
    """The text write_results puts in the file, as a string (the web upload's download)."""
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(RESULT_FIELDS)
    _write_result_rows(writer, rows)
    return out.getvalue()


def _write_result_rows(writer, rows) -> None:
    for row in rows:
        q, r = row.quote, row.result
        head = (q.bond_id, str(q.settlement_date), getattr(q.quote_type, "value", q.quote_type), str(q.value))
        if r is None:
            writer.writerow(head + (row.error_type, row.error_code) + ("",) * 13 + (row.error_message,))
        else:
            writer.writerow(head + ("OK", "") + tuple(_cell(v) for v in (
                r.ytm, r.clean_price, r.dirty_price, r.accrued_interest, r.accrued_amount,
                r.macaulay_duration, r.modified_duration, r.convexity, r.dv01, r.dv01_position,
                r.qty_change_pct_per_bp, r.linear_valid_bp, r.solver_iterations)) + ("",))
