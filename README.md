# Tenorly: a deterministic fixed-rate bond pricing engine

Tenorly is the product name; the Python package and the command are `bondengine`
(`python -m bondengine …`).

Yubi Engineering Campus Challenge, Problem Statement 1. Python 3.12, **standard library only at
run time**, `Decimal` arithmetic with an explicit context. QuantLib is used only in tests, as an
independent oracle.

## Quick start

```bash
make install   # uv sync --frozen: Python 3.12.15 venv, pinned test tools from uv.lock
make test      # 286 tests: golden, QuantLib cross-check, Hypothesis, edge, adversarial, hostile
make run       # end-to-end demo: sample data, hostile data, a seeded 10,000-bond market (~1 s)
make bench     # 100,000-bond benchmark -> out/bench_results.{md,json}
```

Without uv or make, use Docker (base images pinned by digest, dependencies from `uv.lock`):

```bash
docker build -t yubi-bondengine .
docker run --rm yubi-bondengine                                  # the demo (`make run`)
docker run --rm yubi-bondengine pytest                           # the test suite
docker run --rm yubi-bondengine python -m bondengine bench       # the benchmark
```

## Web UI: live pricing

`web/` is the Tenorly site, a Next.js app with four pages on top of the engine.
- **`/`, the overview.** What the engine does, with its own output on screen: a live pricer
  (nine term sheets, priced by the engine on a click, with a yield slider), the schedule,
  solver and risk steps as you scroll, and what the test suite checks. Built with the
  taste-skill kit (MIT: the 21 files it uses and its licence are vendored in
  `web/public/assets`). The skill's finish gate passes, with two waivers for the kit's own
  64 px hero button.
- **Motion and interaction (both pages).** Picking a bond slides the highlight to its row and
  swaps each figure with a short slide and blur; dragging the yield slider updates them
  instantly, since the numbers follow your hand. Click any result to copy the exact digits.
  Buttons and chips press (scale 0.97, 160 ms, one strong ease-out), hover lifts only on
  devices with a pointer, charts re-draw in 250 ms, and the OS reduced-motion setting keeps the
  fades and drops the movement. Numbers are never tweened: an in-between value would be a
  price the engine never produced.
- **`/test`, the test page.** You enter a term sheet and a yield or clean price, or pick a
  preset (zero coupon, monthly short stub, negative yield, a distressed price quote). It
  shows prices, risk and demand, a price–yield chart with an approximation-error view, the
  cash flows with their present values, and each flow's share of the duration.
- **`/batch`, price a file.** Upload a bonds CSV and a quotes CSV (or load the sample or
  hostile files). The engine prices every quote and returns the results file, byte for byte
  what `bondengine price` writes, with a summary, a price-against-yield scatter, the spread of
  modified durations, rejected rows by reason, and every row in a filterable table.
  Limits follow Vercel's 4.5 MB request and response limit for functions: 4 MB of files and
  10,000 quotes (a 2.1 MB results file), and the response is measured before it is sent.
  Above that the page and the API's 413 message point to the command line.
  `tests/test_webapi_batch.py` checks the bytes against the CLI and every limit.
- **`/docs`.** The pages, the three CSV formats, the limits, every error code, the
  conventions, the HTTP API and the command line, in one page.
- **Behind all of them.** `web/api/price.py` and `web/api/batch.py`, Vercel Python functions
  with no dependencies, wrap `bondengine/webapi.py`. It calls `batch.analyse` for one bond and
  `price_batch` for a file, the functions every CSV row goes through.
- **Exactness.** Numbers travel as strings and are parsed with `parse_float=Decimal`, so the
  pages show the engine's exact digits. `tests/test_webapi.py` checks they match the CSV
  path. Every figure on the overview is the engine's output or a measured number from this
  README.

```bash
cd web && npm install && npm run dev      # http://localhost:3000 and /test (starts the Python API too)
```

Deployment notes, including the part not yet verified on Vercel, are in `web/README.md`.

## Command line

`python -m bondengine <command>` (or `uv run --frozen python -m bondengine ...`):

| command | what it does |
|---|---|
| `price --bonds B.csv --quotes Q.csv [--out out/results.csv] [--elasticity -1.5 \| --fit-elasticity orders.csv] [--workers N] [--no-cache]` | price every quote, write one result row per quote, in input order |
| `generate --n 1000 --seed 42 [--types K] [--out-dir out/generated]` | new random bonds and quotes from a seed (out-of-sample data, no hard-coded answers) |
| `elasticity --orders orders.csv` | fit the price elasticity of demand E with a 95% interval |
| `demo [--n 10000 --seed 42]` | elasticity fit, then sample pricing, then a fresh generated market |
| `bench [--n 100000 --seed 12345 --workers W]` | throughput and latency benchmark |

**Bonds CSV**: `bond_id, face, coupon_rate, issue_date, maturity_date, frequency (1/2/4/12),
day_count (ACT_360 | ACT_365F | THIRTY_360_US | ACT_ACT_ISMA), business_day_convention
(UNADJUSTED | FOLLOWING | MODIFIED_FOLLOWING | PRECEDING | MODIFIED_PRECEDING), calendar
(SAMPLE | WEEKENDS_ONLY), end_of_month, first_coupon_date (optional), coupon_rule
(ACCRUAL_FRACTION | FIXED_PER_PERIOD)`. Rates are decimals (`0.05` = 5%).

**Quotes CSV**: `bond_id, settlement_date, quote_type (YIELD | CLEAN_PRICE), value`.

**Results CSV**: the quote, `status` (`OK` or the error class), `error_code`, ytm, clean, dirty,
accrued (per 100 and for the face), Macaulay and modified duration, convexity, DV01 (per 100 and for
the position), `qty_change_pct_per_bp`, `linear_valid_bp`, solver iterations, error message.

**Bad rows.** A bad row never stops a batch: it becomes an error row. The *class* says what kind
of failure it is (`InvalidDateError`, `InvalidBondSpecError`, `SettlementError`,
`UnknownConventionError`, `UnknownBondError`, `InvalidMarketDataError`, `NoYieldSolutionError`,
`YieldNotConvergedError`, all subclasses of `BondEngineError`). The `error_code` says exactly which
rule was broken, for example `INVALID_MATURITY`, `SETTLEMENT_BEFORE_ISSUE`, `DUPLICATE_BOND_ID`,
`YIELD_OUT_OF_RANGE` or `PRICE_IMPLIES_YIELD_ABOVE_RANGE`. `price` prints `OK n` and one
`REJECTED_<code> n` line per reason. Two more classes cover what validation should never let
through: an arithmetic blow-up becomes `NumericalError`, and an unexpected bug becomes
`InternalError`. Both are error rows, so the batch survives either way.

**Hostile data.** `data/hostile_bonds.csv` and `data/hostile_quotes.csv` (31 bonds, 55 quotes) are
malformed or absurd on purpose. They include NaN and negative prices, maturity before issue,
zero, negative or text frequency, unknown conventions, duplicate ids, malformed and impossible
dates, extreme yields and 1e400 inputs. Each quote row states its `expected_result`. `make run`
prices them and prints the rejection breakdown, and `tests/test_hostile.py` asserts every row.

Holiday calendars are in `data/holidays.json` (fixed annual dates plus one-off dates).

## Conventions (the specification)

**Day counts.** ACT/360, ACT/365F, 30/360 US (SIA rules in order: both last-of-Feb → D2 = 30;
D1 last-of-Feb → D1 = 30; D2 = 31 and D1 ≥ 30 → D2 = 30; D1 = 31 → D1 = 30), ACT/ACT ISMA
(days / (f × days in the quasi-coupon period), summed over quasi periods for stubs).

**Schedule.** Generated backward from maturity; each date is computed directly from maturity
(`maturity − k × tenor`), so day-of-month never drifts. Short front stub by default; a long stub
by giving `first_coupon_date`, which must lie on the grid. End-of-month rule only when the
maturity is a month-end and `end_of_month` is true. **Accrual uses unadjusted dates; payment
dates are adjusted** by the business-day convention and calendar.

**Coupon amount** (per bond, `coupon_rule`):
- `ACCRUAL_FRACTION` (default): coupon = 100 × rate × day-count fraction of the period.
- `FIXED_PER_PERIOD`: coupon = 100 × rate / f; a stub gets that amount prorated by the bond's day
  count within each quasi-coupon period.

**Price** (street / ICMA convention, per 100 face):

```
Dirty = Σ CF_k · v^(w + k − 1),   v = 1 / (1 + y/f),   w = DSC / E
Clean = Dirty − Accrued            (each rounded to 1e-10 first, so clean + accrued = dirty exactly)
```

E = days in the current coupon period, A = days accrued, both in the bond's day count, and
**DSC = E − A**. For ACT day counts this equals the days to the next coupon. For 30/360 it can
differ by a day when a date is the 31st or end of February: counting 15 Apr → 31 Aug directly
gives 136, but E − A = 180 − 45 = 135. We use E − A, as QuantLib does, so that w = 1 − accrued
fraction always holds; golden bond G4 pins this. Discounting is to unadjusted coupon dates, and
a coupon still belongs to the buyer while its coupon date is after settlement.

**Yield to maturity.** The solver works in float: safeguarded Newton inside a bracket, with
bisection when a Newton step leaves it. Max 100 iterations, step tolerance 1e-13, search range
1 + y/f > 1e-12 up to y = 1e4. The answer is accepted in Decimal: ytm rounded to 1e-12 is
re-priced, and the residual must be ≤ 1e-8 per 100, else `YieldNotConvergedError`. A price no
yield can reach raises `NoYieldSolutionError`. Price is strictly decreasing in y for positive
flows, so the root is unique.

**Risk** (t = periods to each flow, P = dirty):

```
Macaulay  = Σ (t/f) · PV_t / P          Modified = Macaulay / (1 + y/f)
Convexity = Σ t(t+1) · PV_t / (f² (1 + y/f)² P)
DV01      = Modified · P · 0.0001       (first order, per 100; position DV01 = × face/100)
```

## Market and term-sheet limits (`limits.py`)

A result can be mathematically right and economically meaningless: a yield of 1e6 gives a clean
price of −1.06. Such results are refused, not reported as OK.

| limit | value | where it is checked | if broken |
|---|---|---|---|
| coupon rate | 0 ≤ c ≤ 100% a year | `BondSpec` | `InvalidBondSpecError` / `INVALID_COUPON_RATE` |
| face | 0 < face ≤ 1e15 | `BondSpec` | `InvalidBondSpecError` / `INVALID_FACE` |
| quoted yield | −10% ≤ y ≤ 100% | batch, YIELD quotes | `InvalidMarketDataError` / `YIELD_OUT_OF_RANGE` |
| solved yield | −10% ≤ y ≤ 100% | batch, CLEAN_PRICE quotes | `NoYieldSolutionError` / `PRICE_IMPLIES_YIELD_*_RANGE` |

The core functions (`price_flows`, `solve_yield`) still accept the whole mathematical domain
1 + y/f > 0; the market range is a policy applied where quotes enter. A Hypothesis test (3,000
examples during development) found no yield inside the range that gives a clean price ≤ 0.

## Elasticity model

E is the **price elasticity of demand**: E = %ΔQ / %ΔP. A yield move changes price by
%ΔP ≈ −D_mod · Δy, so the expected change in quantity demanded is

```
%ΔQ ≈ E · (−D_mod · Δy)      ->  qty_change_pct_per_bp = −E · D_mod · 0.01
```

With E = −1.5 and D_mod = 7, a +1bp move gives %ΔP = −0.07% and %ΔQ = +0.105%. In words: as yield
rises the bond gets cheaper, so more is demanded.

**Where the linear rule holds.** The price change has a convexity term:
%ΔP ≈ −D·Δy + ½C·Δy². The linear term's relative error is C·|Δy| / (2D). We report
`linear_valid_bp = 0.1 · D / C × 10,000`, the largest move (in bp) where that error is ≤ 5%.
For a 10-year 5% bond priced at par (D = 7.79, C = 73.6) this is ±106bp.

**Where E comes from.** By default E = −1.5. `--elasticity` sets it, and `--fit-elasticity`
estimates it by least squares on ln Q = a + E ln P from an order file. The sample orders are
generated with true E = −1.5 and 10% noise, and the fit gives −1.428 (s.e. 0.077).

## Numerics: Decimal, and exactly where floats are used

Every price, rate, cash flow and analytic is a `Decimal` computed inside `engine_context()`.
That context uses 34 significant digits, ROUND_HALF_EVEN, and traps InvalidOperation,
DivisionByZero and Overflow. Outputs are rounded to 1e-10. Floats passed as money or rate inputs
are rejected (`to_decimal(0.1)` raises), because 0.1 has no exact binary value.

Floats are used only in these places:
1. **The yield solver's search.** Newton steps run in float for speed. Correctness is still
   decided in Decimal: the rounded yield must re-price within 1e-8 per 100.
2. **The generator**, to draw random numbers. Every drawn value is rounded to a fixed number of
   decimals before it becomes a Decimal input, and clean-price quotes come from a float
   approximation. The engine always solves the exact yield from whatever quote it gets.
3. **Benchmark timing.**

Day-count fractions such as 1/365 are correctly rounded to 34 digits, not exact. Because of that,
fraction additivity is tested to 1e-32.

## Architecture

```
src/bondengine/
  errors.py        typed errors (BondEngineError hierarchy)
  decimal_ctx.py   engine context, to_decimal (rejects floats), quantize
  dates.py         strict ISO parsing, month arithmetic with end-of-month rule
  calendar.py      holiday calendars, business-day conventions
  daycount.py      the four day counts
  instruments.py   BondSpec (validated, frozen), CouponRule
  schedule.py      backward schedule, stubs, adjusted payment dates, quasi-coupon dates
  cashflows.py     coupon amounts, remaining flows, accrued interest
  pricing.py       SettledFlows (the yield-independent part), dirty/clean/accrued from a yield
  yield_solver.py  yield from a clean price
  analytics.py     Macaulay, modified, convexity, DV01
  elasticity.py    demand response, validity band, E estimator
  batch.py         quote batches: caches, grouping, process pool, error rows, input order kept
  generator.py     seeded random bonds, markets and orders
  webapi.py        JSON in/out for the web page: exact string numbers, typed HTTP errors
  io.py, cli.py    CSV formats and the command line
  bench.py         benchmark
```

The pipeline is pure functions: spec → schedule → cash flows (per 100, cached by term sheet) →
settled view → price or yield → risk → demand response. The only mutable state is caches,
and each holds a pure function of its key, so a cache can only skip work, never change a
digit:

- **Term sheet → cash flows.** The economic terms are every field except `bond_id` and
  `face`, so positions in the same issue share one schedule.
- **One `SettledFlows` slot per cache**, for the (term sheet, settlement) in progress. It
  holds everything that depends on the date but not the yield: remaining amounts, times, `w`
  and accrued. Rows arrive grouped, so one slot hits as often as one per term sheet would,
  and memory stays at one view.
- **`SettledFlows` → present values of the last yield.** The solver's Decimal check, the
  price and the risk measures of one quote share one discounting pass. Before, a YIELD quote
  took two passes and a CLEAN_PRICE quote three.

Quotes are processed grouped by (term sheet, settlement), so these caches hit even when dates
are mixed. Rows still come back in input order. Worker processes each get their own caches.
Each chunk of quotes carries only the specs it names, and rows come back as one string of
their Decimal fields. `str` → `Decimal` is exact, keeping digits, exponent and sign.

## Testing

- **Golden values** (`tests/test_golden.py`): seven bonds worked by hand in the comments (one per
  day count, both coupon rules, short and long stubs, a zero coupon), plus Microsoft Excel's
  documented `PRICE` example. Expected values come from an independent exact-fraction
  calculation, not from the engine.
- **QuantLib 1.44 cross-check** (`tests/test_quantlib_crosscheck.py`): 3,000 seeded date pairs per
  day count, plus schedules, coupons, accrued, price, yield and risk on random bonds.
  Worst-case differences: dirty price 1.1e-11 per 100, yield 5e-13, risk 2.6e-14 relative.
- **Hypothesis invariants** (`tests/test_properties.py`, `test_analytics.py`, `test_yield_solver.py`):
  clean + accrued = dirty exactly; price falls as yield rises; par on coupon dates when coupon =
  yield; accrued is 0 on coupon dates and equals the coupon at period end; price↔yield round
  trip; modified duration and convexity match numerical derivatives; DV01 matches a 1bp bump.
- **Edge and adversarial cases**: settlement on a coupon date or one day before maturity,
  February and 31st rules, negative yields, zero coupons, impossible dates, float inputs,
  unreachable prices, unknown conventions. Each must raise its typed error.
- **Hostile dataset** (`tests/test_hostile.py`): every row gets its stated class and code with 1
  and 3 workers, and the results file is byte-identical across worker counts and cache settings.
- **Caches and pool** (`tests/test_batch.py`):
  - Quotes at mixed settlement dates (before issue, at and after maturity, impossible,
    malformed) and bad values are priced with the cache on and off and with 1 and 3 workers.
    The rows must match by `repr`, so digits and exponents must agree, not just values.
  - The settled view is rebuilt whenever the term sheet or the date changes.
  - Pool wire rows round-trip `-0`, `1E+2`, `0E-10` and a 34-digit value.
  - No result depends on the caller's Decimal context: everything is re-priced at 5 digits,
    rounding down, and must still match.

### Six known differences from QuantLib

We investigated each against the convention's definition, and each is pinned by a test.

1. **Discount dates.** QuantLib discounts to adjusted payment dates. We discount to unadjusted
   coupon dates (street convention: a holiday roll does not change the price). Price checks
   therefore use unadjusted bonds.
2. **Coupon entitlement.** QuantLib drops a coupon once its *payment* date ≤ settlement. We use
   the *coupon* date. They differ only when PRECEDING moves a payment earlier and settlement
   falls in between. QuantLib then reports 0 accrued; we keep the coupon and charge accrued
   for 180 of 182 days (pinned by a test).
3. **ActualActual(ISMA, schedule)** returns a wrong fraction for a single-period schedule
   (0.3608 instead of 153/362 = 0.4227). This is a QuantLib limitation; the test passes the
   reference period explicitly instead.
4. **Stub reference period.** QuantLib takes first coupon − one tenor. We take the bond's own
   grid date (the ICMA quasi-coupon date). They differ only when the grid day was clamped
   (maturity on the 29th–31st without the end-of-month rule).
5. **DV01.** QuantLib's `basisPointValue` is second order (−D·P·bp + ½C·P·bp²) and has the opposite
   sign. Ours is first order, as specified. They agree to 4e-14 once the convexity term is
   removed.
6. **30/360 discount time.** For 30/360 bonds, QuantLib's discount time is the day-count year
   fraction, so a period of 29 30/360-days (29 Jan → 28 Feb with maturity on the 29th) counts as
   29/30 of a monthly period. We count each coupon period as exactly one, which is the street
   (SIA) convention used by Excel `PRICE`. Coupon amounts agree exactly; only discounting
   differs. In the cross-check this affects 226 of 1,200 cases, by up to 0.31 per 100 on long
   monthly bonds. Re-implementing QuantLib's time rule reproduces its price to 1e-9 in every
   case, so the whole gap is this one convention. An earlier version of the test capped 30/360
   maturities at the 27th, which hid these cases, and its comment wrongly claimed QuantLib
   matched our period count.

## Performance

`make bench` generates 100,000 bonds (seed 12345, 5,000 distinct term sheets). Latency is
measured single-process per call, with cash flows already built.

**Apple M1 (4 performance + 4 efficiency cores), macOS 15.6.1, Python 3.12.15, not Docker**

| operation | bonds/s | p50 µs | p95 µs | p99 µs |
|---|---:|---:|---:|---:|
| price from yield | 15,364 | 56 | 125 | 159 |
| yield from clean price | 6,654 | 108 | 465 | 652 |

**Same machine in Docker** (Linux 6.10 aarch64 VM, 8 vCPU, Python 3.12.15; the report says only
"aarch64" because ARM Linux exposes no CPU model name)

| operation | bonds/s | p50 µs | p95 µs | p99 µs |
|---|---:|---:|---:|---:|
| price from yield | 14,007 | 61 | 137 | 180 |
| yield from clean price | 5,747 | 125 | 529 | 757 |

Full analytics rows (price or yield, plus risk and demand), same runs:

| change | before /s | after /s | speed-up |
|---|---:|---:|---:|
| cash-flow cache off → on (20k rows, 1 process, macOS) | 2,541 | 4,944 | 1.95x |
| process pool 1 → 8 workers (100k rows, macOS, spawn) | 8,150 | 24,803 | 3.04x |
| process pool 1 → 8 workers (100k rows, Docker/Linux, fork) | 7,010 | 18,781 | 2.68x |

### Throughput pass: before and after, same outputs

Before is commit `1841fcf`, benchmarked back-to-back with the new code on the same day. Every
output is byte-identical: ten files covering the `make run` outputs, the 100k bench rows (cache
on, cache off, 8 workers), the core-API prices, yields, iteration counts and residuals, and
35,116 quotes at random settlement dates priced serial, uncached and with 3 workers.

| full rows/s unless stated | before | after | speed-up |
|---|---:|---:|---:|
| yield from clean price (core API, macOS) | 3,730 | 6,477 | 1.74x |
| 1 process (macOS) | 3,525 | 8,351 | 2.37x |
| 8 workers (macOS, spawn) | 7,952 | 23,591 | 2.97x |
| 1 process (Docker, fork) | 3,108 | 7,010 | 2.26x |
| 8 workers (Docker, fork) | 8,476 | 18,781 | 2.22x |
| `make run`, end to end (macOS) | 1.9–2.1 s | 1.0–1.1 s | about 2x |

Price from yield is unchanged within run-to-run noise: 13,908/s before vs 15,015/s after in
these runs, and the old code has reached 15,475/s. Docker varies more: another run of the new
code gave 13,123/s at 8 workers.

**Where the time went, and what changed**:
- **Repeated discounting.** A CLEAN_PRICE row discounted every cash flow three times (solver
  check, price, risk) and a YIELD row twice. Now each discounts once (`SettledFlows`, see
  Architecture).
- **The solver.** It re-derived its float terms on every Newton step. They are now built once
  per settled view, as bit-identical floats.
- **The pool.** The bottleneck was transport, not compute; the ablation is below.
- **Small exact savings.** The schedule computes each grid date once, `quantize` skips a
  context switch, and per-flow times are built only when needed.

The one cost left that cannot be cut without changing digits is the fractional power `v**w`
at 34 digits. At about 30 µs, it is roughly 40% of a serial row.

**The pool, measured by ablation** (100k rows, 8 workers, macOS):

| design | wall |
|---|---:|
| before: whole bond table to every worker, rows returned as pickled objects | 8.44 s |
| each chunk carries only the specs it names | 5.64 s |
| rows returned as one string of Decimal fields | 8.14 s |
| both | 4.26 s |

The parent pickled the 9.3 MB bond table once per worker before any work began. The earlier
explanation in this README (efficiency cores, start-up, cache rebuilds) was incomplete; see
audit item 29. Turning GC off in the parent changed nothing (4.23 s).

## Not done, and limits

- **Zero curve.** Deferred by decision. Pricing uses one yield per bond; a curve would plug in
  where `price_flows` discounts.
- **Fixed-rate bulleted bonds only**: no floaters, calls, sinking funds or ex-dividend periods.
- **What breaks at 10x (1M rows):** memory. The batch keeps every result row before writing.
  At 100k rows (measured) that is 149 MB of rows, a 342 MB traced peak, and 790–805 MB max
  RSS. The pre-pass code measured 663–669 MB RSS the same day with the same traced peak;
  short-lived per-group objects most likely fragment the allocator. So 1M rows needs about
  8 GB. The fix is to stream chunks to the CSV writer. Time stays linear: one process does
  about 8,000 full rows/s, and 8 workers about 24,000/s on the M1.

## AI assistance audit log

All code was written with **Claude Code (Claude Opus 5.5)** under my direction. I set the
specification and made every convention decision: DSC = E − A, the coupon rules,
elasticity option B, and deferring the zero curve. I asked for every AI mistake to be recorded,
and these are the real ones, with diagnosis and fix:

| # | what the AI got wrong | how it was found | fix |
|---|---|---|---|
| 1 | Hypothesis `@given(strategy)` passed positionally bound to the wrong parameter | tests errored | keyword binding |
| 2 | first `build_schedule` draft had a no-op conditional (`j = X if cond else X`) and a docstring cut off mid-sentence | reading it before running | rewritten |
| 3 | QuantLib day-count tolerance absolute 1e-15 | failed at 36-year spans (float error ~7e-15) | relative tolerance; worst observed 1.9e-16 |
| 4 | docstring claimed day-count fractions were "exact" | additivity test: 1/365 + 1/365 ≠ 2/365 in the 34th digit | docstring corrected, tolerance 1e-32 |
| 5 | assumed month addition round-trips | Hypothesis: Nov 29 + 3M = Feb 28, back = Nov 28 → 1-day stub | test bonds built backward from maturity |
| 6 | wrong hand bound in the one-day-to-maturity test | test failed against a correct engine | assert the exact formula |
| 7 | assumed 30/360 days ≤ 28 avoid February effects | Feb 28 is last-of-Feb | ≤ 27 |
| 8 | QuantLib test calendar only populated from 1990 | mismatches on older dates | 1950–2150 |
| 9 | exact `==` on 34-digit Decimals in tests (several times) | 34th-digit failures | compare after quantize |
| 10 | "unreachable low price" test used clean 1e-30, but dirty = clean + accrued is reachable | test failed | used a clean price below −accrued |
| 11 | fixed DV01 bump tolerance | failed for long durations | scales as (D+1)²·bp² |
| 12 | Decimal arithmetic in tests outside `engine_context()` (28 digits) | `x <= x + 1e-30` was False | moved into the context |
| 13 | **engine bug**: `Decimal(0).ln()` returns −Infinity without raising | adversarial test on the elasticity fit | explicit positive-input check |
| 14 | **engine bug**: identical prices left sxx ≈ 1e-66, not 0, so the fit "succeeded" | adversarial test | check for ≥ 2 distinct prices |
| 15 | generator docstring claimed byte-identical output across platforms | review (libm differences) | documented the precise limit |
| 16 | **engine bug**: position accrued rounded per 100 before scaling by face | 181.1333333300 instead of …33333 | scale the unrounded value, round once |
| 17 | **engine bug**: a clean-price quote came back re-priced (116.5265999999) | batch test | echo the quoted clean exactly; dirty = clean + accrued |
| 18 | imports placed mid-file | review | moved to top |
| 19 | **design flaw**: pool chunks cut in input order, so every worker rebuilt nearly every schedule; 8 workers gave 0.63x at 5k rows | benchmark, then profiling | group chunks by term sheet: 1.34x → 2.33x at 100k |
| 20 | first Dockerfile ran `uv run`, which rebuilt the project at container start | build/run log | run the venv's Python directly |
| 21 | profiling script piped through stdin failed under macOS `spawn` | the run failed | script file with a `__main__` guard |
| 22 | first drafts of this README and SUBMISSION.md misdescribed item 2, quoted a 360 MB memory figure nobody had measured, and claimed Decimal is "about 10x slower" than float, also unmeasured | checked every claim against the transcript and a measurement before committing | corrected; memory now measured (152 MB rows / 701 MB RSS at 100k); the 10x claim removed |
| 23 | the QuantLib cross-check capped 30/360 maturities at the 27th to make a February mismatch go away, and its comment claimed QuantLib matched our period count | independent review: 16 of 1,743 rows off by up to 0.29 | cap removed; the mismatch is known difference 6, reproduced exactly by QuantLib's own time rule in all 226 cases |
| 24 | **engine bug**: `price_quote` caught only `BondEngineError`, so `decimal.InvalidOperation` from a 1e400 coupon killed the whole batch before the results file was written | independent review | `NumericalError` / `InternalError` rows; term-sheet limits stop such input earlier |
| 25 | **spec gap**: no market range, so yield 1e6 → clean −1.06 and clean 0 → 1,011% yield were "OK", and clean 1e9 got the wrong error class | independent review | `limits.py` market range; clean 1e9 is now `NoYieldSolutionError` |
| 26 | the new market-range property test used `replace` without importing it | the test failed with `NameError` | import added |
| 27 | the first before/after output comparison ran the old code with default E = −1.5 against `make run` output (fitted E = −1.428), so every row looked changed | the differing column was exactly the elasticity ratio | re-ran with the same command: all values identical; only `solver_iterations` fell on ~2.5% of price quotes |
| 28 | the byte-for-byte comparison script for the throughput pass started a 3-worker pool with no `__main__` guard: a repeat of item 21 | the run hung | stopped it; `main()` with a guard |
| 29 | the earlier pool analysis (this README, SUBMISSION §7) blamed sub-linear scaling on efficiency cores, start-up and cache rebuilds, and called result pickling minor. It missed the main cost: the parent pickled the whole 9.3 MB bond table once per worker before any work began | ablation in the throughput pass: that change alone took 8 workers from 8.44 s to 5.64 s | each chunk carries only its specs; analysis rewritten from measurements |
| 30 | small slips while writing the throughput pass: a sliced generator expression (`TypeError` at import), test error codes guessed (`MALFORMED_NUMBER`) instead of the engine's real ones, and a test floor (25% priced rows) the data did not meet | re-reading the diff before running; checking the codes against the source; the first test run | list; the real codes; a 10% floor, set after printing the per-code row counts |
| 31 | **precision leak**: while making `times` lazy, the AI moved `amounts = tuple(cf.amount …)` out of the `engine_context()` block. `CashFlow.amount` is a property that adds, so the final flow was rounded at Python's default 28 digits instead of 34 | the byte-for-byte comparison: 4 of 10 files differed, residuals in the 17th digit and one DV01 at the 10th decimal (…938 → …937); all 240 tests then in the suite still passed | line moved back; new test prices everything under a caller context of 5 digits rounding down, and fails on the leaky version |
| 32 | **memory regression**: the first version of the new cache kept one settled view per term sheet, so every view outlived its group and the traced peak at 100k rows rose from 343 MB to 501 MB | re-measuring memory for this README before quoting it | one view slot per cache: rows arrive grouped, so the hit rate is unchanged; peak back to 342 MB |
| 33 | first draft of the web UI: the four 10-decimal price tiles overlapped at a 1,024 px window, and the price–yield chart drew three curves (exact, duration, duration + convexity) so close that the dotted line made the exact one look grey and the chart said nothing | rendering the page and looking at it | tiles wrap; the chart gained an approximation-error view, with the errors computed in Decimal by the API |
| 34 | **invented figures**: for the overview's illustrations the AI wrote two intermediate Newton steps (6.1300000000%, 5.6962771804%) and a schedule row the engine never produced | re-reading every number on the page against the API before running any check | each panel rebuilt from `/api/price` output (4 solver steps, final yield, re-priced clean, the real adjusted payment dates) |
| 35 | the overview at 390 px scrolled sideways: the kit sizes the footer wordmark for 8 letters and "bondengine" has 10; at 1024×768 five open FAQ answers ran past one screen and pushed every later section off the screen grid | the skill's gate (27 FAILs in round 1) and its tablet consistency check | wordmark hand-set for phones; FAQ cut to four, the speed answer moved into the checks list; gate PASS in round 3 |
| 36 | pruning the vendored kit, a shell loop split no words under zsh and created a directory named `backgrounds.css`, so the page lost a stylesheet (404) | the browser's resource list after the prune | file moved into place; every kept file compared byte for byte with the kit |
| 37 | the motion pass's "Copied" label sat stacked under each result's name at opacity 0, so the hidden text still overlapped the shown text; and the open cash-flow table pushed the test page 40 px past a 1,024 px window | the skill's gate (`overlap-text`) and measuring the page width after toggling the table | the faded label also turns `visibility: hidden`; the charts column is `minmax(0, 1fr)` |
| 38 | building the file upload: the dev router ran the Vercel handlers' methods on an object without their `_send`, so every local API call failed with 500; the docs' sample CLI output said `DUPLICATE_BOND_ID 2` (the real count is 1); the size cap showed as "3.81 MB" (binary units) beside Vercel's decimal 4.5 MB; and the docs page scrolled sideways on a phone (a grid column grew to its widest table) | the browser's network panel and server log; running the CLI to copy its real output; reading the page; measuring page width at 294 px | handlers' JSON writer shared with the router; the real output pasted; decimal units; `grid-cols-1` and `min-w-0` |
| 39 | renaming to Tenorly and redesigning the docs: the code blocks' Copy button sat against its label instead of the right edge, because the shared `.copy-value` rule (`width: 100%`, outside Tailwind's layers) beat the `w-auto` class; and the first error list put each code's class on a second line, making 27 rows two screens tall | full-page screenshots at 1,440 and 390 px | inline `width: auto`; one line per code with the class at the right |

Times the engine was right and the AI's expectation was wrong, kept as investigations:
- With 30/360 and zero time to payment, the price is flat in that period.
- The six QuantLib differences above.
