"use client";

import { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { conventions as fetchConventions, price } from "@/lib/api";
import type { Conventions, EngineError, FormState, PriceResponse } from "@/lib/types";
import BondForm, { FALLBACK_CONVENTIONS, formProblems } from "./BondForm";
import Charts from "./Charts";
import Metrics from "./Metrics";
import { PRESETS, DEFAULT_FORM } from "./presets";
import { Card, spring } from "./ui";

const DEBOUNCE_MS = 300;

export default function PricingApp() {
  const [form, setForm] = useState<FormState>(DEFAULT_FORM);
  const [preset, setPreset] = useState<number | null>(0);
  const [conventions, setConventions] = useState<Conventions>(FALLBACK_CONVENTIONS);
  const [data, setData] = useState<PriceResponse | null>(null);
  const [error, setError] = useState<(EngineError & { status: number }) | null>(null);
  const [busy, setBusy] = useState(false);
  const [roundTrip, setRoundTrip] = useState<number | null>(null);
  const inflight = useRef<AbortController | null>(null);

  useEffect(() => {
    fetchConventions().then((c) => c && setConventions(c));
  }, []);

  // Live pricing: every edit re-prices after a short pause; a newer edit cancels the older
  // request, so a slow answer can never overwrite a newer one.
  const problems = formProblems(form);
  useEffect(() => {
    if (problems.length) return;
    const timer = setTimeout(async () => {
      inflight.current?.abort();
      const controller = new AbortController();
      inflight.current = controller;
      setBusy(true);
      try {
        const outcome = await price(form, controller.signal);
        if (controller.signal.aborted) return;
        if (outcome.ok) {
          setData(outcome.data);
          setRoundTrip(outcome.roundTripMs);
          setError(null);
        } else {
          setError({ ...outcome.error, status: outcome.status });
        }
      } catch {
        /* aborted by a newer edit */
      } finally {
        if (inflight.current === controller) setBusy(false);
      }
    }, DEBOUNCE_MS);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [JSON.stringify(form), problems.length]);

  const edit = (f: FormState) => { setForm(f); setPreset(null); };

  return (
    <main className="mx-auto flex w-full max-w-[1500px] flex-col gap-6 px-4 py-8 md:px-8">
      <motion.header initial={{ opacity: 0, y: -12 }} animate={{ opacity: 1, y: 0 }} transition={spring}
        className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-xs uppercase tracking-[0.2em] text-s1">
            <span className="relative flex h-2 w-2">
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-s3 opacity-60" />
              <span className="relative inline-flex h-2 w-2 rounded-full bg-s3" />
            </span>
            live pricing
          </div>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight md:text-4xl">
            bond<span className="text-s1">engine</span>
          </h1>
          <p className="mt-1 max-w-xl text-sm text-ink-2">
            Fixed-rate bonds priced by a deterministic Decimal engine (34 significant digits, half-even).
            Every digit below comes from the Python engine unchanged.
          </p>
        </div>
        <div className="flex items-center gap-2 text-xs">
          <Badge>{busy ? "pricing…" : data ? `engine ${data.engine_ms.toFixed(2)} ms` : "waiting"}</Badge>
          {roundTrip != null && <Badge>round trip {roundTrip.toFixed(0)} ms</Badge>}
        </div>
      </motion.header>

      <div className="grid gap-6 lg:grid-cols-[400px_1fr]">
        <BondForm form={form} setForm={edit} conventions={conventions} activePreset={preset}
          onPreset={(i) => { setForm(PRESETS[i].form); setPreset(i); }} />

        <div className="flex min-w-0 flex-col gap-5">
          <AnimatePresence>
            {(error || problems.length > 0) && (
              <motion.div key="err" initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: "auto" }}
                exit={{ opacity: 0, height: 0 }} transition={spring}>
                <div role="alert" className="rounded-2xl border border-critical/50 bg-critical/10 p-4 text-sm">
                  {problems.length > 0 ? (
                    <><b className="text-ink">Check the form:</b> <span className="text-ink-2">{problems.join(", ")}</span></>
                  ) : error && (
                    <>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-medium text-ink">⚠ {error.type}</span>
                        <code className="rounded bg-critical/20 px-1.5 py-0.5 text-xs text-ink">{error.code}</code>
                        {error.status > 0 && <span className="text-xs text-ink-2">HTTP {error.status}</span>}
                      </div>
                      <p className="mt-1 text-ink-2">{error.message}</p>
                      {data && <p className="mt-1 text-xs text-ink-2">Showing the last valid result.</p>}
                    </>
                  )}
                </div>
              </motion.div>
            )}
          </AnimatePresence>

          {data ? (
            <motion.div animate={{ opacity: error || busy ? 0.55 : 1 }} transition={{ duration: 0.2 }}
              className="flex flex-col gap-5">
              <Metrics data={data} />
              <Charts data={data} />
            </motion.div>
          ) : (
            <Card><div className="h-64 animate-pulse rounded-xl bg-surface-2" /></Card>
          )}
        </div>
      </div>

      <footer className="pb-4 text-xs text-ink-2">
        Numbers travel as strings both ways; the browser never does arithmetic on a price. Charts plot floats for
        drawing only; tooltips and the table show the engine&apos;s exact values.
      </footer>
    </main>
  );
}

function Badge({ children }: { children: React.ReactNode }) {
  return (
    <motion.span layout transition={spring}
      className="num rounded-full border border-line bg-surface-1/80 px-3 py-1 text-ink-2 backdrop-blur">
      {children}
    </motion.span>
  );
}
