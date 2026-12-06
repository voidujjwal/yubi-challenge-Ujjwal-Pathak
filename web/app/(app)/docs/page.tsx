import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";
import AppNav from "@/components/AppNav";

export const metadata: Metadata = {
  title: "bondengine: docs",
  description: "How to use bondengine: the pages, the file formats, the limits, the error codes, the API and the command line.",
};

// Every figure on this page comes from the engine's source (limits.py, errors.py, io.py,
// webapi.py) or the README; the upload limits are the ones webapi.py enforces.

const TOC = [
  ["start", "Four ways in"],
  ["upload", "Price a file"],
  ["limits", "Web limits"],
  ["bonds-csv", "Bonds file"],
  ["quotes-csv", "Quotes file"],
  ["results-csv", "Results file"],
  ["errors", "Rejected rows"],
  ["conventions", "Conventions"],
  ["elasticity", "Elasticity"],
  ["precision", "Precision"],
  ["api", "HTTP API"],
  ["cli", "Command line"],
  ["scope", "What it does not do"],
] as const;

function Section({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return (
    <section id={id} className="scroll-mt-6 border-t border-line pt-8">
      <h2 className="mb-4 text-2xl font-medium tracking-tight text-ink">{title}</h2>
      <div className="flex flex-col gap-4 text-[15px] leading-relaxed text-ink-2">{children}</div>
    </section>
  );
}

function Table({ head, rows }: { head: string[]; rows: ReactNode[][] }) {
  return (
    <div className="overflow-x-auto rounded-xl border border-line bg-surface-1">
      <table className="w-full text-left text-sm">
        <thead className="bg-surface-2 text-ink-2">
          <tr>{head.map((h) => <th key={h} className="whitespace-nowrap px-3 py-2 font-normal">{h}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className="border-t border-line align-top">
              {r.map((c, j) => <td key={j} className={`px-3 py-2 ${j === 0 ? "text-ink" : ""}`}>{c}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const C = ({ children }: { children: ReactNode }) => (
  <code className="num rounded bg-surface-2 px-1 py-0.5 text-[13px] text-ink">{children}</code>
);

function Pre({ children }: { children: string }) {
  return <pre className="num overflow-x-auto rounded-xl border border-line bg-surface-1 p-4 text-[13px] leading-relaxed text-ink">{children}</pre>;
}

const ERRORS: [string, string, string][] = [
  ["InvalidDateError", "MALFORMED_DATE", "a date is not YYYY-MM-DD"],
  ["InvalidDateError", "IMPOSSIBLE_DATE", "a well-formed date that does not exist, such as 2023-02-29"],
  ["InvalidBondSpecError", "INVALID_FACE", "face is not in (0, 1e15]"],
  ["InvalidBondSpecError", "INVALID_COUPON_RATE", "coupon_rate is not in [0, 1] (0% to 100% a year)"],
  ["InvalidBondSpecError", "INVALID_FREQUENCY", "frequency is not 1, 2, 4 or 12"],
  ["InvalidBondSpecError", "INVALID_MATURITY", "maturity is not after issue"],
  ["InvalidBondSpecError", "INVALID_FIRST_COUPON_DATE", "first_coupon_date is outside (issue, maturity] or off the coupon grid"],
  ["InvalidBondSpecError", "INVALID_END_OF_MONTH", "end_of_month is not true/false (or 1/0, yes/no)"],
  ["SettlementError", "SETTLEMENT_BEFORE_ISSUE", "settlement is before the issue date"],
  ["SettlementError", "SETTLEMENT_AT_OR_AFTER_MATURITY", "settlement is on or after maturity"],
  ["UnknownConventionError", "UNKNOWN_DAY_COUNT", "day_count is not one of the four supported"],
  ["UnknownConventionError", "UNKNOWN_BUSINESS_DAY_CONVENTION", "business_day_convention is not one of the five supported"],
  ["UnknownConventionError", "UNKNOWN_CALENDAR", "calendar is not SAMPLE or WEEKENDS_ONLY"],
  ["UnknownConventionError", "UNKNOWN_COUPON_RULE", "coupon_rule is not ACCRUAL_FRACTION or FIXED_PER_PERIOD"],
  ["UnknownConventionError", "UNKNOWN_QUOTE_TYPE", "quote_type is not YIELD or CLEAN_PRICE"],
  ["UnknownBondError", "UNKNOWN_BOND_ID", "the quote names a bond_id the bonds file does not have"],
  ["UnknownBondError", "DUPLICATE_BOND_ID", "the bonds file has that bond_id more than once"],
  ["InvalidMarketDataError", "INVALID_YIELD", "a YIELD value is not a finite number"],
  ["InvalidMarketDataError", "INVALID_PRICE", "a CLEAN_PRICE value is not a finite number"],
  ["InvalidMarketDataError", "YIELD_OUT_OF_RANGE", "the quoted yield is outside −10% to 100%"],
  ["NoYieldSolutionError", "PRICE_IMPLIES_YIELD_ABOVE_RANGE", "the price is so low that the yield would be above 100%"],
  ["NoYieldSolutionError", "PRICE_IMPLIES_YIELD_BELOW_RANGE", "the price is so high that the yield would be below −10%"],
  ["NoYieldSolutionError", "NON_POSITIVE_DIRTY_PRICE", "clean + accrued is zero or negative"],
  ["NoYieldSolutionError", "PRICE_INSENSITIVE_TO_YIELD", "no time is left to any payment, so the price does not depend on the yield"],
  ["YieldNotConvergedError", "YIELD_NOT_CONVERGED", "the solver failed its 1e-8 re-pricing check (not seen in testing)"],
  ["NumericalError", "NUMERIC_OUT_OF_RANGE", "an input so large or small that a 34-digit result cannot hold it"],
  ["InternalError", "INTERNAL_ERROR", "a bug: the row reports it and the file carries on"],
];

export default function DocsPage() {
  return (
    <main className="mx-auto flex w-full max-w-[1500px] flex-col gap-6 px-4 py-8 md:px-8">
      <AppNav />
      <header>
        <h1 className="text-3xl font-medium tracking-tight md:text-4xl">bondengine docs</h1>
        <p className="mt-2 max-w-2xl text-base text-ink-2">
          bondengine prices fixed-rate bonds from a term sheet and a yield or a clean price, in 34-digit decimal
          arithmetic. It returns clean and dirty price, accrued interest, the yield, Macaulay and modified duration,
          convexity, DV01 and the demand response. The same function prices every row, whether it comes from this site
          or from the command line.
        </p>
      </header>

      <div className="grid grid-cols-1 gap-10 lg:grid-cols-[220px_minmax(0,1fr)]">
        <nav aria-label="On this page" className="lg:sticky lg:top-6 lg:self-start">
          <ol className="flex flex-wrap gap-x-4 gap-y-1 text-sm lg:flex-col">
            {TOC.map(([id, label]) => (
              <li key={id}><a href={`#${id}`} className="text-ink-2 underline-offset-4 hover:text-ink hover:underline">{label}</a></li>
            ))}
          </ol>
        </nav>

        <div className="flex min-w-0 max-w-4xl flex-col gap-10">
          <Section id="start" title="Four ways in">
            <Table head={["Where", "Input", "Output", "Use it for"]} rows={[
              [<Link key="o" href="/" className="underline underline-offset-4">Overview (/)</Link>, "pick one of nine bonds, move the yield",
                "price, yield and risk, a price curve", "seeing what the engine does"],
              [<Link key="t" href="/test" className="underline underline-offset-4">Price a bond (/test)</Link>, "a term sheet and a yield or clean price",
                "every figure, charts of the price curve, cash flows and duration", "one bond, every field, edge cases"],
              [<Link key="b" href="/batch" className="underline underline-offset-4">Price a file (/batch)</Link>, "a bonds CSV and a quotes CSV",
                "summary, charts, every row in a table, results.csv", `files up to 4 MB and 10,000 quotes`],
              [<a key="c" href="#cli" className="underline underline-offset-4">Command line</a>, "the same two CSVs",
                "results.csv and a summary", "any size, every core, scripts"],
            ]} />
            <p>
              Every route calls <C>batch.analyse</C>. The tests check that the web pages and the command line give the
              same digits, and that the file upload returns the command line&apos;s results file byte for byte.
            </p>
          </Section>

          <Section id="upload" title="Price a file">
            <ol className="list-decimal space-y-1 pl-5">
              <li>Open <Link href="/batch" className="underline underline-offset-4">Price a file</Link>.</li>
              <li>Drop the bonds CSV on the first slot and the quotes CSV on the second, or click a slot to choose a
                file. Or load the repository&apos;s sample market (200 quotes) or hostile file (55 quotes, 50 bad on
                purpose).</li>
              <li>The page reads each file in your browser and shows its size and row count. It warns about a missing
                column and refuses a file over the limits before sending anything.</li>
              <li>Set the elasticity E if you need one other than −1.5, then press Price.</li>
              <li>You get a summary (quotes, priced, rejected, bonds, engine time), a chart of clean price against yield,
                the spread of modified durations, the rejected rows by reason, and every row in a table you can filter
                by status and search by bond id or error code.</li>
              <li>Download results.csv: the same bytes <C>bondengine price</C> writes for the same two files and E.</li>
            </ol>
            <p>A bad row never fails the file. It comes back as a rejected row with its error class, code and message,
              exactly as on the command line.</p>
          </Section>

          <Section id="limits" title="Web limits">
            <p>
              The site runs its engine in a Vercel Function, which accepts request and response bodies up to 4.5 MB
              (Vercel&apos;s documented limit for functions that do not stream). A result row is about 206 bytes against
              about 37 for its quote, so the response is the side that binds. The limits sit under 4.5 MB with room to
              spare:
            </p>
            <Table head={["Limit", "Value", "Over it"]} rows={[
              ["bonds CSV + quotes CSV", "4,000,000 bytes (4 MB)", <C key="1">413 FILE_TOO_LARGE</C>],
              ["quotes", "10,000 rows (a 2.1 MB results file)", <C key="2">413 TOO_MANY_ROWS</C>],
              ["whole request", "4,400,000 bytes", <C key="3">413 BODY_TOO_LARGE</C>],
              ["whole response", "4,400,000 bytes (error rows repeat their input, so it is measured)", <C key="4">413 RESULT_TOO_LARGE</C>],
            ]} />
            <p><b className="text-ink">Above the limits, use the command line.</b> It reads files of any size and can use every core:</p>
            <Pre>{`python -m bondengine price --bonds bonds.csv --quotes quotes.csv --out results.csv --workers 8`}</Pre>
            <p>One process prices about 8,000 full rows a second, and 8 workers about 24,800 on an Apple M1. At 1 million
              rows the batch needs about 8 GB of memory, because it keeps every result before writing.</p>
          </Section>

          <Section id="bonds-csv" title="Bonds file">
            <p>One row per bond, with a header. Rates are decimals: <C>0.05</C> is 5%. Values are read as exact decimal
              text, never as floats.</p>
            <Table head={["Column", "Required", "Values"]} rows={[
              [<C key="a">bond_id</C>, "yes", "any text, unique in the file"],
              [<C key="b">face</C>, "yes", "0 < face ≤ 1e15"],
              [<C key="c">coupon_rate</C>, "yes", "0 to 1 (0% to 100% a year)"],
              [<C key="d">issue_date</C>, "yes", "YYYY-MM-DD"],
              [<C key="e">maturity_date</C>, "yes", "YYYY-MM-DD, after issue"],
              [<C key="f">frequency</C>, "yes", "1, 2, 4 or 12 coupons a year"],
              [<C key="g">day_count</C>, "yes", "ACT_360, ACT_365F, THIRTY_360_US, ACT_ACT_ISMA"],
              [<C key="h">business_day_convention</C>, "yes", "UNADJUSTED, FOLLOWING, MODIFIED_FOLLOWING, PRECEDING, MODIFIED_PRECEDING"],
              [<C key="i">calendar</C>, "no (WEEKENDS_ONLY)", "SAMPLE (weekends and its holiday list) or WEEKENDS_ONLY"],
              [<C key="j">end_of_month</C>, "no (false)", "true/false, 1/0, yes/no"],
              [<C key="k">first_coupon_date</C>, "no", "YYYY-MM-DD on the coupon grid, for a long first stub"],
              [<C key="l">coupon_rule</C>, "no (ACCRUAL_FRACTION)", "ACCRUAL_FRACTION or FIXED_PER_PERIOD"],
            ]} />
            <Pre>{`bond_id,face,coupon_rate,issue_date,maturity_date,frequency,day_count,business_day_convention,calendar,end_of_month,first_coupon_date,coupon_rule
B000000,10000,0.0494,2022-07-29,2030-07-28,1,ACT_360,FOLLOWING,WEEKENDS_ONLY,false,,ACCRUAL_FRACTION`}</Pre>
          </Section>

          <Section id="quotes-csv" title="Quotes file">
            <p>One row per quote. A bond can have many quotes. Results come back in the order of this file.</p>
            <Table head={["Column", "Values"]} rows={[
              [<C key="a">bond_id</C>, "a bond_id from the bonds file"],
              [<C key="b">settlement_date</C>, "YYYY-MM-DD, on or after issue and before maturity"],
              [<C key="c">quote_type</C>, "YIELD or CLEAN_PRICE"],
              [<C key="d">value</C>, "a yield as a decimal (0.0425 is 4.25%, −10% to 100%), or a clean price per 100"],
            ]} />
            <Pre>{`bond_id,settlement_date,quote_type,value
B000000,2026-12-07,CLEAN_PRICE,116.5266
B000001,2026-12-07,YIELD,0.017000`}</Pre>
          </Section>

          <Section id="results-csv" title="Results file">
            <p>One row per quote, in input order. A priced row has <C>status</C> OK; a rejected row has its error class in
              <C>status</C>, its code in <C>error_code</C>, empty figures and a message. Prices are per 100 face unless
              the column says otherwise; figures are rounded to 1e-10.</p>
            <Table head={["Column", "Meaning"]} rows={[
              [<C key="a">bond_id, settlement_date, quote_type, quote_value</C>, "the quote, as given"],
              [<C key="b">status, error_code</C>, "OK, or the error class and code"],
              [<C key="c">ytm</C>, "yield to maturity, a decimal (quoted, or solved from the price)"],
              [<C key="d">clean_price, dirty_price, accrued_interest</C>, "per 100; clean + accrued = dirty exactly"],
              [<C key="e">accrued_amount</C>, "accrued interest for the bond's face"],
              [<C key="f">macaulay_duration, modified_duration</C>, "in years"],
              [<C key="g">convexity</C>, "in years squared"],
              [<C key="h">dv01, dv01_position</C>, "price change for a 1 bp fall in yield, per 100 and for the face"],
              [<C key="i">qty_change_pct_per_bp</C>, "% change in quantity demanded for +1 bp of yield"],
              [<C key="j">linear_valid_bp</C>, "largest yield move where the linear demand rule is within 5%"],
              [<C key="k">solver_iterations</C>, "Newton steps for a CLEAN_PRICE quote; 0 for a YIELD quote"],
              [<C key="l">error_message</C>, "what was wrong, for a rejected row"],
            ]} />
          </Section>

          <Section id="errors" title="Rejected rows">
            <p>Every error is a subclass of <C>BondEngineError</C>. The class says what kind of failure it is; the code
              says which rule was broken. The command line prints one <C>REJECTED_&lt;code&gt; n</C> line per code, and the
              upload page charts the same counts.</p>
            <Table head={["Code", "Class", "When"]} rows={ERRORS.map(([cls, code, when]) => [<C key={code}>{code}</C>, cls, when])} />
          </Section>

          <Section id="conventions" title="Conventions">
            <Table head={["Topic", "Rule"]} rows={[
              ["Day counts", "ACT/360, ACT/365F, 30/360 US (SIA end-of-February rules), ACT/ACT ISMA (per quasi-coupon period for stubs)"],
              ["Schedule", "built backward from maturity, each date directly from maturity so the day never drifts; short front stub by default, long stub through first_coupon_date"],
              ["Dates", "accrual on unadjusted dates; payments moved by the business-day convention and calendar"],
              ["Coupon", "ACCRUAL_FRACTION: 100 × rate × day-count fraction. FIXED_PER_PERIOD: 100 × rate / f, a stub prorated"],
              ["Price", "street (ICMA) convention: Dirty = Σ CF·v^(w+k−1), v = 1/(1 + y/f), w = DSC/E with DSC = E − A, as QuantLib"],
              ["Yield", "safeguarded Newton in a bracket; accepted only if the yield rounded to 1e-12 re-prices within 1e-8 per 100"],
              ["Risk", "Macaulay = Σ (t/f)·PV/P; Modified = Macaulay/(1 + y/f); DV01 = Modified · P · 0.0001"],
              ["Market range", "yields from −10% to 100%; coupon 0% to 100%; face up to 1e15"],
            ]} />
          </Section>

          <Section id="elasticity" title="Elasticity">
            <p>E is the price elasticity of demand, %ΔQ / %ΔP. A yield move changes the price by about −D_mod·Δy, so
              <C>qty_change_pct_per_bp = −E · D_mod · 0.01</C>. With E = −1.5 and a modified duration of 7, a +1 bp move
              raises the quantity demanded by 0.105%.</p>
            <p>E is −1.5 by default. The pages and <C>--elasticity</C> set it. <C>--fit-elasticity orders.csv</C> fits it on
              the command line by least squares on ln Q = a + E ln P; the sample orders give −1.4279 (s.e. 0.0773).</p>
          </Section>

          <Section id="precision" title="Precision">
            <p>Every price, rate, cash flow and risk figure is a Python Decimal with 34 significant digits, rounded half
              to even; results are rounded to 1e-10. Floats are refused as inputs. Numbers travel between the browser
              and the engine as text, in both directions, so no digit changes on the way.</p>
            <p>Floats appear in three places only: the yield solver&apos;s search steps (the answer is checked in Decimal),
              the random generator, and timing. The charts on this site draw with floats; every tooltip, table and
              download shows the engine&apos;s exact text.</p>
            <p>Checked against QuantLib 1.44: prices agree to 1.1e-11 and yields to 5e-13, with six documented
              convention differences. 286 tests run with <C>make test</C>.</p>
          </Section>

          <Section id="api" title="HTTP API">
            <Table head={["Endpoint", "Does"]} rows={[
              [<C key="a">GET /api/price</C>, "the calendars and conventions the engine accepts"],
              [<C key="b">POST /api/price</C>, "price one bond: result, cash flows, a price curve ±300 bp"],
              [<C key="c">GET /api/batch</C>, "the upload limits"],
              [<C key="d">POST /api/batch</C>, "price two CSV files: the results file and its summary"],
            ]} />
            <p>Every number is a string, both ways: a JSON number would be a binary float in most clients.</p>
            <Pre>{`POST /api/price
{"bond": {"face": "1000000", "coupon_rate": "0.05", "issue_date": "2020-06-15",
          "maturity_date": "2030-06-15", "frequency": 2, "day_count": "ACT_ACT_ISMA",
          "business_day_convention": "FOLLOWING", "calendar": "SAMPLE"},
 "settlement_date": "2025-09-01", "quote_type": "CLEAN_PRICE", "value": "97.125",
 "elasticity": "-1.5"}

200 {"result": {"ytm": "0.056925254577", "clean_price": "97.1250000000",
                "dirty_price": "98.1905737705", ...},
     "cash_flows": [...], "curve": [...], "engine_ms": 0.15}`}</Pre>
            <Pre>{`POST /api/batch
{"bonds_csv": "<the bonds file's text>", "quotes_csv": "<the quotes file's text>",
 "elasticity": "-1.5"}

200 {"results_csv": "bond_id,settlement_date,...",   // byte for byte the CLI's file
     "rows": 55, "ok": 5,
     "rejected": [{"code": "DUPLICATE_BOND_ID", "type": "UnknownBondError", "count": 1}, ...],
     "bonds": 30, "elasticity": "-1.5", "engine_ms": 2.8}`}</Pre>
            <Table head={["Status", "Meaning", "Body"]} rows={[
              ["200", "priced (a batch may contain rejected rows)", "the result"],
              ["400", "malformed request: not JSON, a missing or unknown field", <C key="a">{`{"error": {"type", "code", "message"}}`}</C>],
              ["413", "over a web limit (see above); the message names the CLI command", "the same"],
              ["422", "/api/price only: the engine rejected the bond or the quote", "the same, with the codes above"],
              ["500", "a bug; the server stays up", "the same"],
            ]} />
          </Section>

          <Section id="cli" title="Command line">
            <p>Python 3.12, standard library only. <C>make install</C> creates the environment from the lockfile; then
              run <C>python -m bondengine &lt;command&gt;</C> through <C>uv run --frozen</C>.</p>
            <Table head={["Command", "Does"]} rows={[
              [<C key="a">price --bonds B.csv --quotes Q.csv [--out out/results.csv] [--elasticity -1.5 | --fit-elasticity orders.csv] [--workers N] [--no-cache]</C>,
                "price every quote; write one result row per quote, in input order; print OK and REJECTED_ counts"],
              [<C key="b">generate --n 1000 --seed 42 [--types K] [--out-dir out/generated]</C>, "write a new random bonds and quotes file from a seed"],
              [<C key="c">elasticity --orders orders.csv</C>, "fit E with a 95% interval"],
              [<C key="d">demo [--n 10000 --seed 42]</C>, "fit E, price the sample and hostile files, then a fresh 10,000-bond market"],
              [<C key="e">bench [--n 100000 --seed 12345 --workers W]</C>, "throughput and latency, written to out/bench_results.md and .json"],
            ]} />
            <Table head={["Make target", "Runs"]} rows={[
              [<C key="a">make install</C>, "uv sync --frozen"],
              [<C key="b">make test</C>, "the full test suite"],
              [<C key="c">make run</C>, "the demo (under 3 minutes)"],
              [<C key="d">make bench</C>, "the 100,000-bond benchmark"],
              [<C key="e">make docker-run</C>, "the demo in Docker"],
            ]} />
            <Pre>{`$ python -m bondengine price --bonds data/hostile_bonds.csv --quotes data/hostile_quotes.csv
priced 55 quotes in 0.00s (...) -> out/results.csv
  OK                                                5
  REJECTED_DUPLICATE_BOND_ID                        1  (UnknownBondError)
  REJECTED_IMPOSSIBLE_DATE                          2  (InvalidDateError)
  REJECTED_INVALID_COUPON_RATE                      5  (InvalidBondSpecError)
  ...`}</Pre>
          </Section>

          <Section id="scope" title="What it does not do">
            <ul className="list-disc space-y-1 pl-5">
              <li>One yield per bond: no zero curve.</li>
              <li>Fixed-rate bullet bonds only: no floaters, calls, sinking funds or ex-dividend periods.</li>
              <li>The web upload stops at 4 MB and 10,000 quotes; the command line does not.</li>
            </ul>
          </Section>
        </div>
      </div>
    </main>
  );
}
