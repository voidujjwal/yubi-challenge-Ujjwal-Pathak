"""Benchmark: throughput and latency, reproducible from a seed.

Measured separately, on the same N generated bonds:
  1. price from yield     price_flows  (dirty, clean, accrued)        one call per bond
  2. yield from price     solve_yield  (clean prices from step 1)     one call per bond
  3. full analytics row   price_batch  (price or yield + durations, convexity, DV01,
                                        demand response), mixed quotes, as `price` runs it
Latency = wall time of each call (perf_counter_ns), single process, cash flows pre-built.
Throughput = calls / total time.
Optimisations, before -> after (full analytics rows):
  A. cash-flow cache      off -> on   (single process)
  B. process pool         1 -> W workers (cache on)
Writes out/bench_results.json and out/bench_results.md.
"""

import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

from .batch import QuoteType, flows_for, price_batch
from .calendar import load_calendars
from .generator import VALUATION_DATE, generate_market
from .pricing import price_flows
from .yield_solver import solve_yield


def environment() -> dict:
    cpu = platform.processor() or platform.machine()
    try:
        if sys.platform == "darwin":
            cpu = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"],
                                 capture_output=True, text=True, check=True).stdout.strip()
        elif Path("/proc/cpuinfo").exists():
            for line in Path("/proc/cpuinfo").read_text().splitlines():
                if line.lower().startswith(("model name", "cpu model", "hardware")):
                    cpu = line.split(":", 1)[1].strip()
                    break
    except (OSError, subprocess.SubprocessError):
        pass
    return {
        "cpu": cpu,
        "machine": platform.machine(),
        "logical_cores": os.cpu_count(),
        "python": platform.python_version(),
        "os": platform.platform(),
        "in_docker": Path("/.dockerenv").exists(),
    }


def percentiles(samples_ns: list) -> dict:
    s = sorted(samples_ns)
    def pct(p):  # nearest-rank
        return s[min(len(s) - 1, max(0, round(p / 100 * len(s)) - 1))] / 1000
    return {"p50_us": pct(50), "p95_us": pct(95), "p99_us": pct(99), "max_us": s[-1] / 1000}


def _timed_calls(fn, items) -> tuple:
    latencies = []
    start = time.perf_counter()
    for item in items:
        t0 = time.perf_counter_ns()
        fn(item)
        latencies.append(time.perf_counter_ns() - t0)
    elapsed = time.perf_counter() - start
    return elapsed, latencies


def run(n: int, seed: int, workers: int, calendars_path: str, out_dir: str, cache_off_n: int) -> dict:
    calendars = load_calendars(calendars_path)
    t0 = time.perf_counter()
    specs, quotes = generate_market(seed, n)
    gen_s = time.perf_counter() - t0
    bonds = {s.bond_id: s for s in specs}
    settle = VALUATION_DATE
    cache = {}
    flows = [flows_for(s, calendars, cache) for s in specs]
    yields = [q.value if q.quote_type is QuoteType.YIELD else "0.05" for q in quotes]
    print(f"generated {n:,} bonds ({len(cache):,} distinct term sheets) in {gen_s:.1f}s", flush=True)

    # 1. price from yield
    prices = [None] * n
    def price_one(i):
        prices[i] = price_flows(specs[i], flows[i], settle, yields[i])
    price_s, price_lat = _timed_calls(price_one, range(n))
    print(f"price from yield: {n / price_s:,.0f} bonds/s", flush=True)

    # 2. yield from price (the clean prices just computed: every solve has a true answer)
    def solve_one(i):
        solve_yield(specs[i], flows[i], settle, prices[i].clean)
    solve_s, solve_lat = _timed_calls(solve_one, range(n))
    print(f"yield from price: {n / solve_s:,.0f} bonds/s", flush=True)

    # 3. full analytics rows: optimisation A (cache) and B (workers)
    subset = quotes[:cache_off_n]
    t = time.perf_counter(); price_batch(bonds, subset, calendars, workers=1, use_cache=False)
    nocache_s = time.perf_counter() - t
    t = time.perf_counter(); price_batch(bonds, subset, calendars, workers=1, use_cache=True)
    cache_s = time.perf_counter() - t
    print(f"cache: off {len(subset) / nocache_s:,.0f}/s -> on {len(subset) / cache_s:,.0f}/s", flush=True)
    t = time.perf_counter(); serial = price_batch(bonds, quotes, calendars, workers=1)
    serial_s = time.perf_counter() - t
    t = time.perf_counter(); parallel = price_batch(bonds, quotes, calendars, workers=workers)
    parallel_s = time.perf_counter() - t
    assert serial == parallel, "parallel run must be identical to serial"
    errors = sum(1 for r in serial if r.result is None)
    print(f"workers: 1 -> {workers}: {n / serial_s:,.0f}/s -> {n / parallel_s:,.0f}/s", flush=True)

    report = {
        "environment": environment(),
        "config": {"n_bonds": n, "seed": seed, "workers": workers, "distinct_term_sheets": len(cache),
                   "cache_comparison_n": len(subset)},
        "price_from_yield": {"bonds_per_s": n / price_s, **percentiles(price_lat)},
        "yield_from_price": {"bonds_per_s": n / solve_s, **percentiles(solve_lat)},
        "full_rows": {"serial_per_s": n / serial_s, "parallel_per_s": n / parallel_s,
                      "parallel_speedup": serial_s / parallel_s, "error_rows": errors},
        "cache": {"off_per_s": len(subset) / nocache_s, "on_per_s": len(subset) / cache_s,
                  "speedup": nocache_s / cache_s},
    }
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "bench_results.json").write_text(json.dumps(report, indent=2))
    (out / "bench_results.md").write_text(to_markdown(report))
    print(to_markdown(report))
    return report


def to_markdown(r: dict) -> str:
    e, c = r["environment"], r["config"]
    lines = [
        f"Environment: {e['cpu']} ({e['machine']}), {e['logical_cores']} logical cores, "
        f"Python {e['python']}, {e['os']}, Docker: {'yes' if e['in_docker'] else 'no'}",
        f"Workload: {c['n_bonds']:,} bonds, seed {c['seed']}, {c['distinct_term_sheets']:,} distinct term sheets",
        "",
        "| operation | bonds/s | p50 µs | p95 µs | p99 µs |",
        "|---|---:|---:|---:|---:|",
    ]
    for name, key in (("price from yield", "price_from_yield"), ("yield from clean price", "yield_from_price")):
        m = r[key]
        lines.append(f"| {name} | {m['bonds_per_s']:,.0f} | {m['p50_us']:.0f} | {m['p95_us']:.0f} | {m['p99_us']:.0f} |")
    f, k = r["full_rows"], r["cache"]
    lines += [
        "",
        "| optimisation (full analytics rows) | before /s | after /s | speed-up |",
        "|---|---:|---:|---:|",
        f"| cash-flow cache, off -> on ({c['cache_comparison_n']:,} rows, 1 process) | "
        f"{k['off_per_s']:,.0f} | {k['on_per_s']:,.0f} | {k['speedup']:.2f}x |",
        f"| process pool, 1 -> {c['workers']} workers ({c['n_bonds']:,} rows) | "
        f"{f['serial_per_s']:,.0f} | {f['parallel_per_s']:,.0f} | {f['parallel_speedup']:.2f}x |",
        "",
    ]
    return "\n".join(lines)
