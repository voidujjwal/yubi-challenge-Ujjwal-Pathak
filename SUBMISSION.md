**Submission Header:** Problem 1: Deterministic Bond Pricing Engine
**Candidate Name:** Ujjwal Pathak
**Institution & Roll Identifier:** Vellore Institute of Technology, Bhopal | 23BAI10443
**GitHub Repository Link:** https://github.com/voidujjwal/yubi-challenge-Ujjwal-Pathak
**Target Commit Hash:** 4aaf28d

## 1. Problem Definition
Price fixed-rate bonds deterministically and fast. From a term sheet and a yield or clean price,
return prices, accrued interest, yield, durations, convexity, DV01 and a demand response. Same
inputs give the same digits; bad inputs give a typed error, never a wrong number.

## 2. Solution Approach with Use Case
A desk revalues positions at the close, marked by yield or clean price:
1. Export a bonds CSV (term sheets) and a quotes CSV (bond, settlement, YIELD or CLEAN_PRICE).
2. Run `python -m bondengine price --bonds … --quotes …`, or upload both files on the website.
3. Get one row per quote, in input order; bad rows come back rejected, with class and reason code.
4. Read demand: E = −1.5, D_mod = 7 → +1 bp raises demand 0.105%; `linear_valid_bp` bounds that rule.

**Trade-offs:** Decimal over float (reproducible digits); reject bad rows instead of failing the
file; one yield per bond, no zero curve (it would be guessed data).

## 3. User Interface Design
- **CLI:** `price | generate | elasticity | demo | bench`, via `make` and Docker.
- **Web (Next.js):** a live pricer, a single-bond page with charts, a CSV upload with summary charts and a filterable results table, and docs. All call the same Python function; numbers travel as strings, and the upload returns the CLI's results file byte for byte.

## 4. System Architecture & Technical Approach
- **Formulation:** Dirty = Σ CFₖ·v^(w+k−1), v = 1/(1 + y/f), w = (E − A)/E (ICMA, as QuantLib); Clean = Dirty − Accrued; Modified = Macaulay/(1 + y/f); DV01 = Modified·P·0.0001; %ΔQ ≈ −E·D_mod·Δy.
- **Arithmetic:** standard library only; `Decimal`, 34 digits, ROUND_HALF_EVEN, outputs to 1e-10; float inputs rejected.
- **Algorithms:** schedules built backward, each date from maturity, so days never drift. Yield by safeguarded Newton in a bracket, accepted only if it re-prices within 1e-8 in Decimal.
- **Data structures:** cash flows cached per term sheet, so a quote discounts once; process-pool chunks grouped by term sheet carry only their own specs.

## 5. Invariants, Concurrency & Edge Conditions
- **Invariants (Hypothesis):** clean + accrued = dirty exactly; price strictly falls with yield (unique yield); price↔yield round trip; durations equal numerical derivatives.
- **Correctness:** seven hand-worked golden bonds, Excel's `PRICE` example, QuantLib 1.44 (price to 1.1e-11, yield to 5e-13); six convention differences documented.
- **Concurrency:** workers share nothing; input order kept; parallel output asserted equal to serial.
- **Edges/adversarial:** stubs, month-ends, 30/360 February, negative yields, zero coupons, settlement one day before maturity. A hostile file (NaN prices, duplicate ids, 1e400 inputs) rejects 50 of 55 rows with codes; nothing kills a batch. 286 tests.

## 6. Empirical Benchmarks & Performance Metrics
**Environment:** Apple M1 (4P + 4E), macOS 15.6.1, Python 3.12.15. **Data:** 100,000 bonds,
seed 12345, 5,000 distinct term sheets, 10% zero coupons; latency per call, cash flows built.

| | bonds/s | p50 | p95 | p99 (µs) |
|---|---:|---:|---:|---:|
| price from yield | 15,364 | 56 | 125 | 159 |
| yield from price | 6,654 | 108 | 465 | 652 |

Docker: 14,007/s and 5,747/s. Full rows: 8,150/s on one process, 24,803/s on
8 workers (3.0x); the cash-flow cache alone gives 1.95x. Outputs byte-identical after every optimisation.

## 7. Trade-Off Analysis & Scalability Limits
- **Decimal vs float:** slower arithmetic for reproducible digits and exact identities.
- **Processes vs threads:** Decimal holds the GIL, so threads gain nothing; the cost moves to transport. Shipping the bond table to each worker capped 8 workers at 1.47x; per-chunk specs give 3.0x.
- **At 10x (1M rows), memory breaks first:** results are held before writing (~800 MB at 100k → ~8 GB). Fix: stream finished chunks to the writer; time stays linear (~40 s). The website caps uploads at 4 MB / 10,000 quotes (Vercel's 4.5 MB limit) and sends larger files to the CLI.

## 8. AI Assistance Audit Log
**Tools:** Claude Code (plus its design plugins for the web UI), coding to my specification;
every convention (DSC = E − A, coupon rules, elasticity option B, no zero curve) was my
decision. The README lists 12 mistakes. Key ones:
- **Rounding:** position accrued was rounded per 100 before scaling by face (181.1333333300 instead of 181.1333333333). Fix: round once, after scaling.
- **Elasticity fit:** `Decimal(0).ln()` returns −Infinity without raising, and identical prices gave sxx ≈ 1e-66, not 0. Fix: explicit input checks.
- **Decimal context:** while optimising, one line moved outside the 34-digit context, so the final cash flow rounded at 28 digits. Tests passed; a byte-for-byte output comparison caught it.
