# SUBMISSION: Ujjwal Pathak, PS1 bond pricing engine

## 1. Problem Definition
Price fixed-rate bonds deterministically and fast. From a term sheet and a yield or clean price,
return prices, accrued interest, yield, durations, convexity, DV01 and a demand response. The
same inputs must give the same digits; bad inputs must give a typed error, never a wrong number.

## 2. Solution Approach with Use Case
A desk revalues 100,000 positions at the close, some marked by yield, some by clean price.
`bondengine price` writes one row per quote, in input order; bad rows become error rows. A trader
reads `qty_change_pct_per_bp` (E = −1.5, D_mod = 7: +1bp → +0.105% demand) and
`linear_valid_bp`, the move up to which that linear rule is within 5%.

## 3. UI Design (CLI)
`python -m bondengine price | generate | elasticity | demo | bench`, wrapped by `make` and
`docker run`. Defaults point at sample data, so every command runs without arguments. Output is a
CSV with a `status` column (`OK` or the error class); the CLI prints counts per status.

## 4. System Architecture & Technical Approach
Pure standard-library modules: spec → schedule → cash flows → price/yield → risk → demand.
- **Arithmetic:** `Decimal`, 34 digits, ROUND_HALF_EVEN, trapped errors, outputs to 1e-10. Float
  inputs are rejected. Floats only drive the yield solver's Newton search; the result must
  re-price in Decimal within 1e-8.
- **Schedules:** backward, each date computed from maturity. Accrual on unadjusted dates,
  payment on adjusted dates. w = (E − A)/E.
- **Speed:** cached cash flows per term sheet and one settled view, so a quote discounts
  once. Pool chunks, grouped by term sheet, carry only their specs and return compact rows.

## 5. Invariants, Concurrency & Edge Conditions
- **Invariants (Hypothesis):** clean + accrued = dirty exactly; price strictly falls with yield
  (unique yield); price↔yield round trip; durations equal numerical derivatives.
- **Checks:** seven hand-worked golden bonds, Excel's `PRICE` example, QuantLib 1.44 (price to
  1.1e-11, yield to 5e-13). Six QuantLib differences were investigated and pinned (README).
- **Concurrency:** workers share nothing; results return in input order; the bench asserts
  parallel = serial.
- **Edges/adversarial:** stubs, month-ends, 30/360 February, negative yields, zero coupons,
  settlement one day before maturity. A hostile dataset (NaN prices, maturity before issue,
  zero frequency, duplicate ids, 1e400 inputs…) is part of `make run`: 50 of 55 rows rejected,
  each with its stated class and reason code (`REJECTED_INVALID_MATURITY 2`). Yields must lie
  in −10%…100%; arithmetic blow-ups and bugs become error rows, never a dead batch.

## 6. Empirical Benchmarks (with environment)
`make bench`: 100,000 bonds, seed 12345.
- **Environment:** Apple M1 (4P + 4E cores), macOS 15.6.1, Python 3.12.15, no Docker.

| | bonds/s | p50 | p95 | p99 (µs) |
|---|---:|---:|---:|---:|
| price from yield | 15,364 | 56 | 125 | 159 |
| yield from price | 6,654 | 108 | 465 | 652 |

Docker, same Mac (Linux aarch64, 8 vCPU): 14,007/s and 5,747/s. Full rows: 8,150/s (one
process), 24,803/s (8 workers). Versus the previous commit, same day, byte-identical outputs:
2.4x and 3.0x on macOS, 2.3x and 2.2x in Docker.

## 7. Trade-Off Analysis & Scalability Limits
- **Decimal over float:** slower, but reproducible digits and exact identities.
- **Processes over threads:** Decimal holds the GIL; the cost is transport. Shipping the bond
  table to every worker capped 8 workers at 1.47x serial; per-chunk specs and compact rows give 3.0x.
- **At 10x (1M rows), memory breaks first:** results are held before writing (~800 MB RSS
  measured at 100k → ~8 GB). Fix: stream chunks to the writer. Time stays linear (~40 s at
  24,000 rows/s).
- **Deferred:** the zero curve; one yield per bond.

## 8. AI Assistance Audit Log
Tool: Claude Code (Claude Opus 5.5), writing code to my specification; every convention
(DSC = E − A, coupon rules, elasticity option B, deferring the curve) was my decision. All 38
recorded AI mistakes are in the README. Key ones:
- **Wrong money:** position accrued was rounded per 100 before scaling, giving 181.1333333300
  instead of 181.1333333333 (a 1e-10 rounding × 10,000). Fix: scale unrounded, round once.
- **Silent nonsense:** the elasticity fit accepted identical prices (sxx ≈ 1e-66, not 0), and
  `Decimal(0).ln()` returns −Infinity without raising. Fix: explicit input checks.
- **Crash:** `price_quote` caught only engine errors, so a 1e400 coupon's `InvalidOperation`
  killed a whole batch (now contained).
- **Precision leak:** while optimising, it moved one line outside the Decimal context, so
  the final cash flow was rounded at 28 digits, not 34. Tests passed; a byte-for-byte
  comparison with the old code caught it (a DV01 changed at the 10th decimal).
- **Design flaws:** pool chunks in input order made every worker rebuild every schedule, and
  the bond table was pickled once per worker (missed by its first diagnosis).
