"""Command line: python -m bondengine <command> ...

  price       price a bond file against a quote file, write a results CSV
  generate    write a new random bond file and quote file from a seed
  elasticity  fit the price elasticity of demand from an order file
  demo        what `make run` does: fit E, price the sample data, the hostile data, then a
              seeded 10,000-bond market
  bench       throughput and latency benchmark (what `make bench` does)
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
    print(f"priced {len(rows)} quotes in {elapsed:.2f}s ({len(rows) / elapsed:,.0f} quotes/s, "
          f"workers={args.workers}, cache={'off' if args.no_cache else 'on'}) -> {args.out}")
    print_breakdown(rows)
    return 0


def print_breakdown(rows) -> None:
    """OK count, then one line per rejection reason: REJECTED_<code> count (error class)."""
    ok = sum(r.result is not None for r in rows)
    rejected = Counter((r.error_code, r.error_type) for r in rows if r.result is None)
    print(f"  {'OK':<44} {ok:>6}")
    for (code, error_type), count in sorted(rejected.items()):
        print(f"  {'REJECTED_' + code:<44} {count:>6}  ({error_type})")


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


def cmd_demo(args) -> int:
    from .batch import default_workers
    print("== 1. elasticity from sample orders")
    cmd_elasticity(argparse.Namespace(orders="data/sample_orders.csv"))
    print("\n== 2. sample bonds and quotes")
    common = dict(calendars="data/holidays.json", elasticity=str(DEFAULT_ELASTICITY),
                  fit_elasticity="data/sample_orders.csv", workers=1, no_cache=False)
    cmd_price(argparse.Namespace(bonds="data/sample_bonds.csv", quotes="data/sample_quotes.csv",
                                 out="out/results.csv", **common))
    print("\n== 3. hostile data: every row is malformed or absurd on purpose, except a few controls")
    cmd_price(argparse.Namespace(bonds="data/hostile_bonds.csv", quotes="data/hostile_quotes.csv",
                                 out="out/hostile_results.csv", **common))
    print(f"\n== 4. out-of-sample market: {args.n:,} new bonds from seed {args.seed}")
    cmd_generate(argparse.Namespace(n=args.n, seed=args.seed, types=None, out_dir="out/generated"))
    common["workers"] = default_workers()
    cmd_price(argparse.Namespace(bonds="out/generated/bonds.csv", quotes="out/generated/quotes.csv",
                                 out="out/generated/results.csv", **common))
    return 0


def cmd_bench(args) -> int:
    from .bench import run
    run(n=args.n, seed=args.seed, workers=args.workers, calendars_path=args.calendars,
        out_dir=args.out_dir, cache_off_n=min(args.n, args.cache_off_n))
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

    d = sub.add_parser("demo", help="end-to-end run on sample + generated data (make run)")
    d.add_argument("--n", type=int, default=10_000)
    d.add_argument("--seed", type=int, default=42)
    d.set_defaults(func=cmd_demo)

    from .batch import default_workers
    b = sub.add_parser("bench", help="benchmark (make bench)")
    b.add_argument("--n", type=int, default=100_000)
    b.add_argument("--seed", type=int, default=12345)
    b.add_argument("--workers", type=int, default=default_workers())
    b.add_argument("--cache-off-n", type=int, default=20_000,
                   help="rows used for the cache on/off comparison")
    b.add_argument("--calendars", default="data/holidays.json")
    b.add_argument("--out-dir", default="out")
    b.set_defaults(func=cmd_bench)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
