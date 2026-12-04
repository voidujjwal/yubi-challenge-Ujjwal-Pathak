"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { AnimatePresence, MotionConfig, motion } from "motion/react";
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
    // reducedMotion="user": with the OS setting on, Motion keeps the fades and drops every movement
    <MotionConfig reducedMotion="user">
    <main className="mx-auto flex w-full max-w-[1500px] flex-col gap-6 px-4 py-8 md:px-8">
      <nav className="flex items-center justify-between border-b border-line pb-4" aria-label="Main">
        <Link href="/" className="text-xl font-medium tracking-tight">bondengine</Link>
        <Link href="/" className="text-sm text-ink-2 underline-offset-4 hover:text-ink hover:underline">Back to the overview</Link>
      </nav>
      <motion.header initial={{ opacity: 0, y: -12 }} animate={{ opacity: 1, y: 0 }} transition={spring}
        className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-medium tracking-tight md:text-4xl">Price a bond</h1>
          <p className="mt-2 max-w-xl text-base text-ink-2">
            Pick a preset or type a term sheet. Each edit goes to the Python engine, and every digit
            below is its output, unchanged: 34-digit decimals, rounded half-even.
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
                <div role="alert" className="rounded-2xl border border-critical/40 bg-[#fbf1ee] p-4 text-sm">
                  {problems.length > 0 ? (
                    <><b className="text-ink">Check the form:</b> <span className="text-ink-2">{problems.join(", ")}</span></>
                  ) : error && (
                    <>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-medium text-critical">{error.type}</span>
                        <code className="rounded bg-critical/10 px-1.5 py-0.5 text-xs text-ink">{error.code}</code>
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
            <motion.div animate={{ opacity: error || busy ? 0.55 : 1 }} transition={{ duration: 0.15, ease: "easeOut" }}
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
    </MotionConfig>
  );
}

function Badge({ children }: { children: React.ReactNode }) {
  return (
    <motion.span layout transition={spring}
      className="num rounded-full border border-line bg-surface-1 px-3 py-1 text-ink-2">
      {children}
    </motion.span>
  );
}
