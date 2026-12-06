import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";
import AppNav from "@/components/AppNav";
import { CodeBlock, DocsToc, ErrorExplorer, Tabs } from "@/components/docs/DocsKit";

export const metadata: Metadata = {
  title: "Tenorly: docs",
  description: "How to use Tenorly: the pages, the file formats, the limits, the error codes, the API and the command line.",
};

// Every figure on this page comes from the engine's source (limits.py, errors.py, io.py,
// webapi.py) or the README; the upload limits are the ones webapi.py enforces.

const TOC = [
  ["start", "Four ways in"],
  ["upload", "Price a file"],
  ["limits", "Web limits"],
  ["files", "File formats"],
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

const ROUTES = [
  { href: "/", name: "Overview", input: "pick one of nine bonds, move the yield" },
  { href: "/test", name: "Price a bond", input: "a term sheet and a yield or clean price" },
  { href: "/batch", name: "Price a file", input: "a bonds CSV and a quotes CSV, up to 4 MB" },
  { href: "#cli", name: "Command line", input: "the same two CSVs, any size, every core" },
];

/** Four ways in, one function out: the routes run into batch.analyse. */
function RouteMap() {
  return (
    <figure aria-label="Every route calls the same engine function" className="rounded-2xl border border-line bg-surface-1 p-5 md:p-6">
      <div className="grid grid-cols-1 items-center gap-4 md:grid-cols-[minmax(0,1fr)_auto_minmax(0,15rem)] md:gap-0">
        <ul className="relative grid auto-rows-fr gap-2">
          {ROUTES.map((r, i) => (
            <li key={r.name} className="flex items-center">
              <Link href={r.href}
                className="group block min-w-0 flex-1 rounded-xl border border-line bg-background px-4 py-2.5 transition-[border-color,background-color,scale] duration-150 hover:border-accent/40 hover:bg-surface-2/50 active:scale-[0.99] md:max-w-[19rem]">
                <span className="block text-sm text-ink">{r.name}</span>
                <span className="block text-xs text-ink-2">{r.input}</span>
              </Link>
              <span aria-hidden="true" className="route-wire hidden min-w-8 flex-1 md:block" style={{ ["--d" as string]: `${i * 0.7}s` }} />
            </li>
          ))}
          {/* the rail the four wires join */}
          <span aria-hidden="true" className="absolute inset-y-[12.5%] right-0 hidden w-px bg-line md:block" />
        </ul>
        <div className="flex items-center">
          <span aria-hidden="true" className="route-wire hidden w-10 md:block" style={{ ["--d" as string]: "2.1s" }} />
          <div className="flex-1 rounded-xl bg-accent px-5 py-4 text-accent-ink md:flex-none">
            <code className="num block text-base">batch.analyse</code>
            <span className="block text-xs opacity-80">one function prices every row</span>
          </div>
          <span aria-hidden="true" className="route-wire hidden w-10 md:block" style={{ ["--d" as string]: "2.4s" }} />
        </div>
        <div className="rounded-xl border border-line bg-background px-4 py-3 text-sm text-ink-2">
          <span className="block text-ink">Same digits everywhere</span>
          price, yield, accrued, durations, convexity, DV01, demand response, or a rejected row with its reason
        </div>
      </div>
    </figure>
  );
}

const MB = 1_000_000;
const CEILING = 4.5 * MB;
const LIMITS: [string, number, string, string][] = [
  ["bonds CSV + quotes CSV", 4 * MB, "4 MB", "FILE_TOO_LARGE"],
  ["whole request", 4.4 * MB, "4.4 MB", "BODY_TOO_LARGE"],
  ["whole response", 4.4 * MB, "4.4 MB", "RESULT_TOO_LARGE"],
  ["results for 10,000 quotes", 2.07 * MB, "2.07 MB", "TOO_MANY_ROWS above 10,000"],
];

/** Each web limit drawn against Vercel's 4.5 MB body ceiling. */
function LimitsMeter() {
  return (
    <div className="rounded-xl border border-line bg-surface-1 p-4">
      <div className="mb-3 flex items-baseline justify-between text-xs text-ink-2">
        <span>Against the 4.5 MB function body limit</span>
        <span className="num">4.5 MB</span>
      </div>
      <ul className="flex flex-col gap-3">
        {LIMITS.map(([what, bytes, label, code]) => (
          <li key={what} className="grid gap-1 text-sm">
            <div className="flex flex-wrap items-baseline justify-between gap-x-3">
              <span className="text-ink">{what}</span>
              <span className="text-xs text-ink-2"><span className="num text-ink">{label}</span> · over it: <code className="num">{code}</code></span>
            </div>
            <div className="relative h-2 rounded-full bg-surface-2" role="img" aria-label={`${label} of 4.5 MB`}>
              <div className="absolute inset-y-0 left-0 rounded-full bg-accent" style={{ width: `${(bytes / CEILING) * 100}%` }} />
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

const linkCls = "text-ink underline decoration-line underline-offset-4 transition-colors hover:decoration-accent";

export default function DocsPage() {
  return (
    <main className="mx-auto flex w-full max-w-[1500px] flex-col gap-6 px-4 py-8 md:px-8">
      <AppNav />
      <header className="flex flex-col gap-6">
        <div>
          <h1 className="text-3xl font-medium tracking-tight md:text-5xl">Tenorly docs</h1>
          <p className="mt-3 max-w-[68ch] text-base leading-relaxed text-ink-2">
            Tenorly prices fixed-rate bonds from a term sheet and a yield or a clean price, in 34-digit decimal
            arithmetic. It returns clean and dirty price, accrued interest, the yield, Macaulay and modified duration,
            convexity, DV01 and the demand response. The same function prices every row, whether it comes from this site
            or from the command line.
          </p>
        </div>
      </header>

      <div className="grid grid-cols-1 gap-10 lg:grid-cols-[220px_minmax(0,1fr)]">
        <DocsToc items={TOC} />

        <div className="flex min-w-0 max-w-4xl flex-col gap-12">
          <Section id="start" title="Four ways in">
            <RouteMap />
            <p className="max-w-[68ch]">
              Every route calls <C>batch.analyse</C>. The tests check that the web pages and the command line give the
              same digits, and that the file upload returns the command line&apos;s results file byte for byte.
            </p>
          </Section>

          <Section id="upload" title="Price a file">
            <ol className="grid gap-3 sm:grid-cols-2">
              {[
                ["Add the files", <>Open <Link href="/batch" className={linkCls}>Price a file</Link>. Drop the bonds CSV on the first slot and the quotes CSV on the second, or load the repository&apos;s sample market (200 quotes) or hostile file (55 quotes, 50 bad on purpose).</>],
                ["Checked in your browser", "The page reads each file locally and shows its size and row count. It warns about a missing column and refuses a file over the limits before sending anything."],
                ["Price", "Set the elasticity E if you need one other than −1.5, then press Price."],
                ["Read and download", <>A summary, a chart of clean price against yield, the spread of modified durations, rejected rows by reason, and every row in a table. results.csv is the same bytes <C>bondengine price</C> writes.</>],
              ].map(([t, body], i) => (
                <li key={i} className="rounded-xl border border-line bg-surface-1 p-4">
                  <span className="mb-1 block text-sm font-medium text-ink">{t}</span>
                  <span className="block text-sm">{body}</span>
                </li>
              ))}
            </ol>
            <p className="max-w-[68ch]">A bad row never fails the file. It comes back as a rejected row with its error class, code and message,
              exactly as on the command line.</p>
          </Section>

          <Section id="limits" title="Web limits">
            <p className="max-w-[68ch]">
              The site runs its engine in a Vercel Function, which accepts request and response bodies up to 4.5 MB
              (Vercel&apos;s documented limit for functions that do not stream). A result row is about 206 bytes against
              about 37 for its quote, so the response is the side that binds. Over a limit the API answers 413.
            </p>
            <LimitsMeter />
            <p><b className="text-ink">Above the limits, use the command line.</b> It reads files of any size and can use every core:</p>
            <CodeBlock code="python -m bondengine price --bonds bonds.csv --quotes quotes.csv --out results.csv --workers 8" />
            <p className="max-w-[68ch]">One process prices about 8,000 full rows a second, and 8 workers about 24,800 on an Apple M1. At 1 million
              rows the batch needs about 8 GB of memory, because it keeps every result before writing.</p>
          </Section>

          <Section id="files" title="File formats">
            <p className="max-w-[68ch]">Two files go in, one comes out. Rates are decimals: <C>0.05</C> is 5%. Values are read as exact decimal
              text, never as floats.</p>
            <Tabs id="formats" tabs={[
              { id: "bonds", label: "Bonds", content: <>
                <p>One row per bond, with a header.</p>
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
                <CodeBlock label="bonds.csv" code={`bond_id,face,coupon_rate,issue_date,maturity_date,frequency,day_count,business_day_convention,calendar,end_of_month,first_coupon_date,coupon_rule
B000000,10000,0.0494,2022-07-29,2030-07-28,1,ACT_360,FOLLOWING,WEEKENDS_ONLY,false,,ACCRUAL_FRACTION`} />
              </> },
              { id: "quotes", label: "Quotes", content: <>
                <p>One row per quote. A bond can have many quotes. Results come back in the order of this file.</p>
                <Table head={["Column", "Values"]} rows={[
                  [<C key="a">bond_id</C>, "a bond_id from the bonds file"],
                  [<C key="b">settlement_date</C>, "YYYY-MM-DD, on or after issue and before maturity"],
                  [<C key="c">quote_type</C>, "YIELD or CLEAN_PRICE"],
                  [<C key="d">value</C>, "a yield as a decimal (0.0425 is 4.25%, −10% to 100%), or a clean price per 100"],
                ]} />
                <CodeBlock label="quotes.csv" code={`bond_id,settlement_date,quote_type,value
B000000,2026-12-07,CLEAN_PRICE,116.5266
B000001,2026-12-07,YIELD,0.017000`} />
              </> },
              { id: "results", label: "Results", content: <>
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
              </> },
            ]} />
          </Section>

          <Section id="errors" title="Rejected rows">
            <p className="max-w-[68ch]">Every error is a subclass of <C>BondEngineError</C>. The class says what kind of failure it is; the code
              says which rule was broken. The command line prints one <C>REJECTED_&lt;code&gt; n</C> line per code, and the
              upload page charts the same counts.</p>
            <ErrorExplorer errors={ERRORS} />
          </Section>

          <Section id="conventions" title="Conventions">
            <dl className="grid gap-px overflow-hidden rounded-xl border border-line bg-line sm:grid-cols-2">
              {[
                ["Day counts", "ACT/360, ACT/365F, 30/360 US (SIA end-of-February rules), ACT/ACT ISMA (per quasi-coupon period for stubs)"],
                ["Schedule", "built backward from maturity, each date directly from maturity so the day never drifts; short front stub by default, long stub through first_coupon_date"],
                ["Dates", "accrual on unadjusted dates; payments moved by the business-day convention and calendar"],
                ["Coupon", "ACCRUAL_FRACTION: 100 × rate × day-count fraction. FIXED_PER_PERIOD: 100 × rate / f, a stub prorated"],
                ["Price", "street (ICMA) convention: Dirty = Σ CF·v^(w+k−1), v = 1/(1 + y/f), w = DSC/E with DSC = E − A, as QuantLib"],
                ["Yield", "safeguarded Newton in a bracket; accepted only if the yield rounded to 1e-12 re-prices within 1e-8 per 100"],
                ["Risk", "Macaulay = Σ (t/f)·PV/P; Modified = Macaulay/(1 + y/f); DV01 = Modified · P · 0.0001"],
                ["Market range", "yields from −10% to 100%; coupon 0% to 100%; face up to 1e15"],
              ].map(([k, v]) => (
                <div key={k} className="bg-surface-1 p-4">
                  <dt className="mb-1 text-sm font-medium text-ink">{k}</dt>
                  <dd className="text-sm">{v}</dd>
                </div>
              ))}
            </dl>
          </Section>

          <Section id="elasticity" title="Elasticity">
            <p className="max-w-[68ch]">E is the price elasticity of demand, %ΔQ / %ΔP. A yield move changes the price by about −D_mod·Δy, so
              <C>qty_change_pct_per_bp = −E · D_mod · 0.01</C>. With E = −1.5 and a modified duration of 7, a +1 bp move
              raises the quantity demanded by 0.105%.</p>
            <p className="max-w-[68ch]">E is −1.5 by default. The pages and <C>--elasticity</C> set it. <C>--fit-elasticity orders.csv</C> fits it on
              the command line by least squares on ln Q = a + E ln P; the sample orders give −1.4279 (s.e. 0.0773).</p>
          </Section>

          <Section id="precision" title="Precision">
            <div className="grid gap-3 sm:grid-cols-3">
              {[["34", "significant digits in every Decimal"], ["1.1e-11", "price agreement with QuantLib 1.44"], ["286", "tests run by make test"]].map(([n, t]) => (
                <div key={t} className="rounded-xl border border-line bg-surface-1 p-4">
                  <span className="num block text-2xl text-ink">{n}</span>
                  <span className="block text-sm">{t}</span>
                </div>
              ))}
            </div>
            <p className="max-w-[68ch]">Every price, rate, cash flow and risk figure is a Python Decimal with 34 significant digits, rounded half
              to even; results are rounded to 1e-10. Floats are refused as inputs. Numbers travel between the browser
              and the engine as text, in both directions, so no digit changes on the way.</p>
            <p className="max-w-[68ch]">Floats appear in three places only: the yield solver&apos;s search steps (the answer is checked in Decimal),
              the random generator, and timing. The charts on this site draw with floats; every tooltip, table and
              download shows the engine&apos;s exact text.</p>
            <p className="max-w-[68ch]">Checked against QuantLib 1.44: prices agree to 1.1e-11 and yields to 5e-13, with six documented
              convention differences.</p>
          </Section>

          <Section id="api" title="HTTP API">
            <Table head={["Endpoint", "Does"]} rows={[
              [<C key="a">GET /api/price</C>, "the calendars and conventions the engine accepts"],
              [<C key="b">POST /api/price</C>, "price one bond: result, cash flows, a price curve ±300 bp"],
              [<C key="c">GET /api/batch</C>, "the upload limits"],
              [<C key="d">POST /api/batch</C>, "price two CSV files: the results file and its summary"],
            ]} />
            <p>Every number is a string, both ways: a JSON number would be a binary float in most clients.</p>
            <Tabs id="api" tabs={[
              { id: "price", label: "Price one bond", content: <CodeBlock label="POST /api/price" code={`{"bond": {"face": "1000000", "coupon_rate": "0.05", "issue_date": "2020-06-15",
          "maturity_date": "2030-06-15", "frequency": 2, "day_count": "ACT_ACT_ISMA",
          "business_day_convention": "FOLLOWING", "calendar": "SAMPLE"},
 "settlement_date": "2025-09-01", "quote_type": "CLEAN_PRICE", "value": "97.125",
 "elasticity": "-1.5"}

200 {"result": {"ytm": "0.056925254577", "clean_price": "97.1250000000",
                "dirty_price": "98.1905737705", ...},
     "cash_flows": [...], "curve": [...], "engine_ms": 0.15}`} /> },
              { id: "batch", label: "Price a file", content: <CodeBlock label="POST /api/batch" code={`{"bonds_csv": "<the bonds file's text>", "quotes_csv": "<the quotes file's text>",
 "elasticity": "-1.5"}

200 {"results_csv": "bond_id,settlement_date,...",   // byte for byte the CLI's file
     "rows": 55, "ok": 5,
     "rejected": [{"code": "DUPLICATE_BOND_ID", "type": "UnknownBondError", "count": 1}, ...],
     "bonds": 30, "elasticity": "-1.5", "engine_ms": 2.8}`} /> },
            ]} />
            <Table head={["Status", "Meaning", "Body"]} rows={[
              ["200", "priced (a batch may contain rejected rows)", "the result"],
              ["400", "malformed request: not JSON, a missing or unknown field", <C key="a">{`{"error": {"type", "code", "message"}}`}</C>],
              ["413", "over a web limit (see above); the message names the CLI command", "the same"],
              ["422", "/api/price only: the engine rejected the bond or the quote", "the same, with the codes above"],
              ["500", "a bug; the server stays up", "the same"],
            ]} />
          </Section>

          <Section id="cli" title="Command line">
            <p className="max-w-[68ch]">Python 3.12, standard library only. <C>make install</C> creates the environment from the lockfile; then
              run <C>python -m bondengine &lt;command&gt;</C> through <C>uv run --frozen</C>.</p>
            <CodeBlock code={`make install
uv run --frozen python -m bondengine price --bonds data/hostile_bonds.csv --quotes data/hostile_quotes.csv`} />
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
            <CodeBlock label="output" code={`priced 55 quotes in 0.00s (...) -> out/results.csv
  OK                                                5
  REJECTED_DUPLICATE_BOND_ID                        1  (UnknownBondError)
  REJECTED_IMPOSSIBLE_DATE                          2  (InvalidDateError)
  REJECTED_INVALID_COUPON_RATE                      5  (InvalidBondSpecError)
  ...`} />
          </Section>

          <Section id="scope" title="What it does not do">
            <ul className="grid gap-3 sm:grid-cols-3">
              {["One yield per bond: no zero curve.",
                "Fixed-rate bullet bonds only: no floaters, calls, sinking funds or ex-dividend periods.",
                "The web upload stops at 4 MB and 10,000 quotes; the command line does not."].map((t) => (
                <li key={t} className="rounded-xl border border-dashed border-line p-4 text-sm">{t}</li>
              ))}
            </ul>
          </Section>
        </div>
      </div>
    </main>
  );
}
