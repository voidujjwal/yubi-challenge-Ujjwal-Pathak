"""Command line: python -m bondengine <command> ...

  price       price a bond file against a quote file, write a results CSV
  generate    write a new random bond file and quote file from a seed
  elasticity  fit the price elasticity of demand from an order file
"""

import argparse
import sys
import time
from collections import Counter
from decimal import Decimal
from pathlib import Path

from .batch import price_batch
from .calendar import load_calendars
from .elasticity import DEFAULT_ELASTICITY, fit_elasticity
from .generator import generate_market
from .io import read_bonds, read_orders, read_quotes, write_bonds, write_quotes, write_results


def _fmt(x: Decimal, places: int = 4) -> str:
    return f"{x:.{places}f}"


def cmd_price(args) -> int:
    calendars = load_calendars(args.calendars)
    bonds = read_bonds(args.bonds)
    quotes = read_quotes(args.quotes)
    elasticity = Decimal(args.elasticity)
    if args.fit_elasticity:
        fit = fit_elasticity(*read_orders(args.fit_elasticity))
        elasticity = fit.elasticity
        print(f"elasticity fitted from {args.fit_elasticity}: E = {_fmt(fit.elasticity)} "
              f"(s.e. {_fmt(fit.std_error)}, n = {fit.n})")
    start = time.perf_counter()
    rows = price_batch(bonds, quotes, calendars, elasticity, workers=args.workers,
                       use_cache=not args.no_cache)
    elapsed = time.perf_counter() - start
    write_results(args.out, rows)
    status = Counter(r.error_type or "OK" for r in rows)
    print(f"priced {len(rows)} quotes in {elapsed:.2f}s ({len(rows) / elapsed:,.0f} quotes/s, "
          f"workers={args.workers}, cache={'off' if args.no_cache else 'on'}) -> {args.out}")
    for name, count in sorted(status.items()):
        print(f"  {name:<24} {count}")
    return 0


def cmd_generate(args) -> int:
    specs, quotes = generate_market(args.seed, args.n, n_types=args.types)
    out = Path(args.out_dir)
    write_bonds(out / "bonds.csv", specs)
    write_quotes(out / "quotes.csv", quotes)
    print(f"wrote {len(specs)} bonds and {len(quotes)} quotes (seed {args.seed}) to {out}/")
    return 0


def cmd_elasticity(args) -> int:
    fit = fit_elasticity(*read_orders(args.orders))
    low, high = fit.elasticity - 2 * fit.std_error, fit.elasticity + 2 * fit.std_error
    print(f"ln Q = a + E ln P fitted on {fit.n} orders from {args.orders}")
    print(f"  E   = {_fmt(fit.elasticity)}   (s.e. {_fmt(fit.std_error)}, ~95% CI [{_fmt(low)}, {_fmt(high)}])")
    print(f"  a   = {_fmt(fit.intercept)}")
    print(f"  R^2 = {_fmt(fit.r_squared)}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bondengine", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("price", help="price a quote file")
    p.add_argument("--bonds", default="data/sample_bonds.csv")
    p.add_argument("--quotes", default="data/sample_quotes.csv")
    p.add_argument("--calendars", default="data/holidays.json")
    p.add_argument("--out", default="out/results.csv")
    p.add_argument("--elasticity", default=str(DEFAULT_ELASTICITY),
                   help="price elasticity of demand E (default %(default)s)")
    p.add_argument("--fit-elasticity", metavar="ORDERS_CSV",
                   help="estimate E from an order file instead of --elasticity")
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--no-cache", action="store_true", help="rebuild cash flows for every quote")
    p.set_defaults(func=cmd_price)

    g = sub.add_parser("generate", help="generate random bonds and quotes")
    g.add_argument("--n", type=int, default=1000)
    g.add_argument("--seed", type=int, default=42)
    g.add_argument("--types", type=int, default=None, help="distinct term sheets (default n/20)")
    g.add_argument("--out-dir", default="out/generated")
    g.set_defaults(func=cmd_generate)

    e = sub.add_parser("elasticity", help="fit E from an order file")
    e.add_argument("--orders", default="data/sample_orders.csv")
    e.set_defaults(func=cmd_elasticity)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
