"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { AnimatePresence, MotionConfig, motion } from "motion/react";
import { batchLimits, priceBatch } from "@/lib/api";
import { describeCsv, parseCsv } from "@/lib/csv";
import { isDecimal } from "@/lib/decimal";
import type { BatchLimits, BatchResponse, EngineError } from "@/lib/types";
import AppNav from "../AppNav";
import { EASE_OUT } from "../motion";
import { Card, Field, TextInput } from "../ui";
import BatchCharts, { type ResultRow } from "./BatchCharts";
import DropZone, { formatBytes, type PickedFile } from "./DropZone";
import ResultsTable from "./ResultsTable";

// The API's own limits (GET /api/batch) win; these are the same numbers for when it is down.
const FALLBACK_LIMITS: BatchLimits = {
  max_file_bytes: 4_000_000, max_quotes: 10_000, max_body_bytes: 4_400_000, max_response_bytes: 4_400_000,
};
// Columns without which every row is rejected (calendar, end_of_month, first_coupon_date and
// coupon_rule have defaults, as on the command line).
const NEEDS = {
  bonds: ["bond_id", "face", "coupon_rate", "issue_date", "maturity_date", "frequency", "day_count", "business_day_convention"],
  quotes: ["bond_id", "settlement_date", "quote_type", "value"],
};
const SAMPLES = [
  { label: "Sample market", note: "200 quotes, all valid", stem: "sample" },
  { label: "Hostile file", note: "55 quotes, 50 bad on purpose", stem: "hostile" },
];
const CLI = "python -m bondengine price --bonds bonds.csv --quotes quotes.csv --out results.csv";

type Kind = keyof typeof NEEDS;
type Result = { data: BatchResponse; rows: ResultRow[]; roundTripMs: number };

function pick(kind: Kind, name: string, text: string, bytes: number): PickedFile {
  const { header, rows } = describeCsv(text);
  return { name, text, bytes, rows, missing: NEEDS[kind].filter((c) => !header.includes(c)) };
}

export default function BatchApp() {
  const [limits, setLimits] = useState<BatchLimits>(FALLBACK_LIMITS);
  const [files, setFiles] = useState<Record<Kind, PickedFile | null>>({ bonds: null, quotes: null });
  const [elasticity, setElasticity] = useState("-1.5");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<(EngineError & { status: number }) | null>(null);
  const [result, setResult] = useState<Result | null>(null);

  useEffect(() => { batchLimits().then((l) => l && setLimits(l)); }, []);

  const read = async (kind: Kind, f: File) => {
    setError(null);
    setFiles((s) => ({ ...s, [kind]: null }));
    const text = await f.text();
    setFiles((s) => ({ ...s, [kind]: pick(kind, f.name, text, f.size) }));
  };
  const loadSample = async (stem: string) => {
    setError(null);
    const [b, q] = await Promise.all(["bonds", "quotes"].map((k) => fetch(`/samples/${stem}_${k}.csv`).then((r) => r.text())));
    const bytes = (t: string) => new TextEncoder().encode(t).length;
    setFiles({ bonds: pick("bonds", `${stem}_bonds.csv`, b, bytes(b)), quotes: pick("quotes", `${stem}_quotes.csv`, q, bytes(q)) });
  };

  const total = (files.bonds?.bytes ?? 0) + (files.quotes?.bytes ?? 0);
  const tooBig = total > limits.max_file_bytes;
  const tooMany = (files.quotes?.rows ?? 0) > limits.max_quotes;
  const problem = (kind: Kind): string | null => {
    const f = files[kind];
    if (!f) return null;
    if (f.rows === 0) return "No rows under the header.";
    if (f.missing.length) return `Header lacks ${f.missing.join(", ")}: every row would be rejected.`;
    if (kind === "quotes" && tooMany) return `${f.rows.toLocaleString("en-US")} quotes, over the ${limits.max_quotes.toLocaleString("en-US")} web limit.`;
    return null;
  };
  const elasticityOk = elasticity.trim() === "" || isDecimal(elasticity);
  const ready = !!files.bonds && !!files.quotes && !tooBig && !tooMany && files.quotes.rows > 0 && elasticityOk;

  const run = async () => {
    if (!ready || !files.bonds || !files.quotes) return;
    setBusy(true);
    setError(null);
    const outcome = await priceBatch(files.bonds.text, files.quotes.text, elasticity);
    setBusy(false);
    if (!outcome.ok) return setError({ ...outcome.error, status: outcome.status });
    const [header, ...cells] = parseCsv(outcome.data.results_csv);
    const rows = cells.map((c) => Object.fromEntries(header.map((h, i) => [h, c[i] ?? ""])) as ResultRow);
    setResult({ data: outcome.data, rows, roundTripMs: outcome.roundTripMs });
  };

  const ok = useMemo(() => result?.rows.filter((r) => r.status === "OK") ?? [], [result]);
  const download = () => {
    if (!result) return;
    const url = URL.createObjectURL(new Blob([result.data.results_csv], { type: "text/csv" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: "results.csv" });
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <MotionConfig reducedMotion="user">
      <main className="mx-auto flex w-full max-w-[1500px] flex-col gap-6 px-4 py-8 md:px-8">
        <AppNav />
        <motion.header initial={{ opacity: 0, y: -12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.3, ease: EASE_OUT }}>
          <h1 className="text-3xl font-medium tracking-tight md:text-4xl">Price a file</h1>
          <p className="mt-2 max-w-2xl text-base text-ink-2">
            Upload a bond file and a quote file, the two CSVs the command line reads. The engine prices every quote
            and returns its results file, the same bytes <code className="num text-sm">bondengine price</code> writes.
            Bad rows come back as rejected rows with a reason; they never stop the file.
          </p>
        </motion.header>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-[400px_minmax(0,1fr)]">
          <div className="flex flex-col gap-5">
            <Card title="Files" aside={<span className="num">{formatBytes(total)} of {formatBytes(limits.max_file_bytes)}</span>}>
              <div className="flex flex-col gap-4">
                <DropZone label="Bonds" hint="bond_id, face, coupon_rate, …" file={files.bonds} problem={problem("bonds")}
                  onFile={(f) => read("bonds", f)} onClear={() => setFiles((s) => ({ ...s, bonds: null }))} />
                <DropZone label="Quotes" hint="bond_id, settlement_date, quote_type, value" file={files.quotes}
                  problem={problem("quotes")} onFile={(f) => read("quotes", f)} onClear={() => setFiles((s) => ({ ...s, quotes: null }))} />
                <div>
                  <div className="mb-1.5 text-xs text-ink-2">Or try the repository&apos;s files</div>
                  <div className="grid grid-cols-2 gap-2">
                    {SAMPLES.map((s) => (
                      <button key={s.stem} type="button" onClick={() => loadSample(s.stem)}
                        className="rounded-lg border border-line bg-surface-2/60 px-3 py-2 text-left transition-[background-color,border-color,scale] duration-150 hover:border-accent/40 hover:bg-surface-2 active:scale-[0.97]">
                        <div className="text-sm text-ink">{s.label}</div>
                        <div className="text-xs text-ink-2">{s.note}</div>
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            </Card>

            <Card title="Elasticity">
              <Field label="Price elasticity of demand" hint="E; the CLI's --elasticity">
                <TextInput inputMode="decimal" value={elasticity} aria-invalid={!elasticityOk}
                  onChange={(e) => setElasticity(e.target.value)} />
              </Field>
              <p className="mt-2 text-xs text-ink-2">
                To fit E from an order file, use <code className="num">--fit-elasticity orders.csv</code> on the command line.
              </p>
            </Card>

            <button type="button" onClick={run} disabled={!ready || busy}
              className="relative h-12 overflow-hidden rounded-xl bg-accent text-base font-medium text-accent-ink transition-[scale,opacity] duration-150 enabled:active:scale-[0.97] disabled:opacity-40">
              <AnimatePresence mode="popLayout" initial={false}>
                <motion.span key={busy ? "b" : "r"} className="block"
                  initial={{ y: "60%", opacity: 0, filter: "blur(2px)" }} animate={{ y: 0, opacity: 1, filter: "blur(0px)" }}
                  exit={{ y: "-60%", opacity: 0, filter: "blur(2px)" }} transition={{ duration: 0.2, ease: EASE_OUT }}>
                  {busy ? "Pricing…" : files.quotes?.rows ? `Price ${files.quotes.rows.toLocaleString("en-US")} quotes` : "Price the file"}
                </motion.span>
              </AnimatePresence>
            </button>

            <Card title="Bigger than the web limit?">
              <p className="text-sm text-ink-2">
                The page runs on a Vercel function, which takes at most 4.5 MB in and 4.5 MB out. So the web limit is{" "}
                {formatBytes(limits.max_file_bytes)} of files and {limits.max_quotes.toLocaleString("en-US")} quotes.
                The command line has no limit and can use every core:
              </p>
              <pre className="num mt-3 overflow-x-auto rounded-lg bg-surface-2 p-3 text-xs text-ink">{CLI} --workers 8</pre>
              <Link href="/docs#cli" className="mt-2 inline-block text-xs text-ink-2 underline underline-offset-4 hover:text-ink">The command line, in the docs</Link>
            </Card>
          </div>

          <div className="flex min-w-0 flex-col gap-5">
            <AnimatePresence>
              {(error || tooBig) && (
                <motion.div key="err" initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: "auto" }}
                  exit={{ opacity: 0, height: 0 }} transition={{ duration: 0.25, ease: EASE_OUT }}>
                  <div role="alert" className="rounded-2xl border border-critical/40 bg-[#fbf1ee] p-4 text-sm">
                    {tooBig && !error ? (
                      <p className="text-ink-2"><b className="text-critical">Over the web limit.</b> The two files are {formatBytes(total)};
                        the page takes {formatBytes(limits.max_file_bytes)}. Use the command line for this file.</p>
                    ) : error && (
                      <>
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-medium text-critical">{error.type}</span>
                          <code className="rounded bg-critical/10 px-1.5 py-0.5 text-xs text-ink">{error.code}</code>
                          {error.status > 0 && <span className="text-xs text-ink-2">HTTP {error.status}</span>}
                        </div>
                        <p className="mt-1 text-ink-2">{error.message}</p>
                      </>
                    )}
                  </div>
                </motion.div>
              )}
            </AnimatePresence>

            {result ? (
              <motion.div key={result.data.results_csv.length + result.data.engine_ms} initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: busy ? 0.55 : 1, y: 0 }} transition={{ duration: 0.25, ease: EASE_OUT }}
                className="flex flex-col gap-5">
                <Card title="Summary" aside={
                  <button type="button" onClick={download}
                    className="rounded-lg bg-accent px-3 py-1.5 text-sm text-accent-ink transition-[scale] duration-150 active:scale-[0.97]">
                    Download results.csv
                  </button>}>
                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6">
                    {[
                      ["Quotes", result.data.rows.toLocaleString("en-US")],
                      ["Priced", result.data.ok.toLocaleString("en-US")],
                      ["Rejected", (result.data.rows - result.data.ok).toLocaleString("en-US")],
                      ["Bonds in file", result.data.bonds.toLocaleString("en-US")],
                      ["Engine time", `${result.data.engine_ms.toFixed(1)} ms`],
                      ["Round trip", `${result.roundTripMs.toFixed(0)} ms`],
                    ].map(([label, value], i) => (
                      <motion.div key={label} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}
                        transition={{ duration: 0.25, ease: EASE_OUT, delay: [0, 0.03, 0.05, 0.07, 0.08, 0.09][i] }}
                        className="rounded-xl border border-line bg-surface-2/60 p-3.5">
                        <div className="text-[13px] text-ink-2">{label}</div>
                        <div className={`num mt-1 text-lg ${label === "Rejected" && result.data.ok < result.data.rows ? "text-critical" : "text-ink"}`}>{value}</div>
                      </motion.div>
                    ))}
                  </div>
                  <p className="mt-3 text-xs text-ink-2">
                    E = {result.data.elasticity}. The download is byte for byte the file
                    <code className="num"> bondengine price</code> writes for these two files.
                  </p>
                </Card>
                <BatchCharts data={result.data} ok={ok} />
                <ResultsTable rows={result.rows} />
              </motion.div>
            ) : (
              <Card>
                <div className="flex flex-col items-center gap-2 py-16 text-center">
                  <p className="text-base text-ink">{busy ? "The engine is pricing the file…" : "Results appear here"}</p>
                  <p className="max-w-md text-sm text-ink-2">
                    A summary, a price against yield chart, the spread of durations, every rejected row by reason, and the
                    whole results file as a table you can filter and download.
                  </p>
                </div>
              </Card>
            )}
          </div>
        </div>
      </main>
    </MotionConfig>
  );
}
