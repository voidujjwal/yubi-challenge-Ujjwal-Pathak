"""CSV reading and writing. Numbers are read as Decimal strings, never as floats."""

import csv
from decimal import Decimal
from pathlib import Path

ORDER_FIELDS = ("order_id", "price", "quantity")


def write_orders(path, rows) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(ORDER_FIELDS)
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
