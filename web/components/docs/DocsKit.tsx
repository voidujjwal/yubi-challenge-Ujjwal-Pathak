"use client";

import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { AnimatePresence, motion, MotionConfig } from "motion/react";
import { EASE_OUT } from "../motion";
import { Segmented } from "../ui";

/** Contents list that follows the reader: the section on screen gets a sliding marker. */
export function DocsToc({ items }: { items: readonly (readonly [string, string])[] }) {
  const [active, setActive] = useState(items[0][0]);
  useEffect(() => {
    const seen = new Map<string, number>();
    const io = new IntersectionObserver((entries) => {
      for (const e of entries) seen.set(e.target.id, e.isIntersecting ? e.boundingClientRect.top : Infinity);
      // the topmost section still on screen is the one being read
      const top = [...seen].filter(([, y]) => y !== Infinity).sort((a, b) => a[1] - b[1])[0];
      if (top) setActive(top[0]);
    }, { rootMargin: "-15% 0px -55% 0px" });
    for (const [id] of items) { const el = document.getElementById(id); if (el) io.observe(el); }
    return () => io.disconnect();
  }, [items]);

  return (
    <MotionConfig reducedMotion="user">
      <nav aria-label="On this page" className="lg:sticky lg:top-6 lg:self-start">
        <ol className="flex flex-wrap gap-1 text-sm lg:flex-col lg:gap-0.5">
          {items.map(([id, label]) => {
            const here = id === active;
            return (
              <li key={id} className="relative">
                {here && (
                  <motion.span layoutId="toc-mark" aria-hidden="true"
                    transition={{ type: "spring", stiffness: 520, damping: 40 }}
                    className="absolute inset-0 rounded-lg bg-surface-2" />
                )}
                <a href={`#${id}`} aria-current={here ? "location" : undefined}
                  className={`relative block rounded-lg px-3 py-1.5 transition-colors duration-150 ${here ? "text-ink" : "text-ink-2 hover:text-ink"}`}>
                  {label}
                </a>
              </li>
            );
          })}
        </ol>
      </nav>
    </MotionConfig>
  );
}

/** A code block with a copy button; the text is copied exactly as shown. */
export function CodeBlock({ code, label }: { code: string; label?: string }) {
  const [copied, setCopied] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const copy = () => navigator.clipboard?.writeText(code).then(() => {
    setCopied(true);
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => setCopied(false), 1200);
  }, () => {});
  return (
    <div className="overflow-hidden rounded-xl border border-line bg-surface-1">
      <div className="flex items-center justify-between gap-3 border-b border-line bg-surface-2/60 px-4 py-1.5 text-xs text-ink-2">
        <span className="whitespace-nowrap">{label ?? "shell"}</span>
        <button type="button" onClick={copy} aria-label={`Copy ${label ?? "code"}`}
          style={{ width: "auto" }} className="copy-value rounded-md px-2 py-1 text-xs hover:bg-surface-1 hover:text-ink">
          <span className="copy-value__label">
            <span data-on={!copied}>Copy</span>
            <span data-on={copied} aria-hidden={!copied}>Copied</span>
          </span>
          <span className="sr-only" role="status">{copied ? "Copied" : ""}</span>
        </button>
      </div>
      <pre className="num overflow-x-auto p-4 text-[13px] leading-relaxed text-ink">{code}</pre>
    </div>
  );
}

/** Switch between panels in place; the panel swaps with a short fade. */
export function Tabs({ id, tabs }: { id: string; tabs: { id: string; label: string; content: ReactNode }[] }) {
  const [at, setAt] = useState(tabs[0].id);
  const tab = tabs.find((t) => t.id === at) ?? tabs[0];
  return (
    <MotionConfig reducedMotion="user">
      <div className="flex flex-col gap-4">
        <div className="w-full max-w-md">
          <Segmented id={id} value={at} onChange={setAt} options={tabs.map((t) => ({ value: t.id, label: t.label }))} />
        </div>
        <AnimatePresence mode="wait" initial={false}>
          <motion.div key={tab.id} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -4 }} transition={{ duration: 0.18, ease: EASE_OUT }}
            className="flex min-w-0 flex-col gap-4">
            {tab.content}
          </motion.div>
        </AnimatePresence>
      </div>
    </MotionConfig>
  );
}

/** Every rejection code, filterable by error class and searchable by code or cause. */
export function ErrorExplorer({ errors }: { errors: [string, string, string][] }) {
  const classes = useMemo(() => [...new Set(errors.map((e) => e[0]))], [errors]);
  const [cls, setCls] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const shown = errors.filter(([c, code, when]) =>
    (!cls || c === cls) && (!q || `${code} ${when}`.toLowerCase().includes(q.trim().toLowerCase())));

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-3">
        <input type="search" value={q} onChange={(e) => setQ(e.target.value)}
          placeholder="Find a code or a cause" aria-label="Find a code or a cause"
          className="w-full max-w-xs rounded-lg border border-line bg-surface-1 px-3 py-2 text-sm text-ink outline-none transition-[border-color,box-shadow] duration-150 focus:border-accent focus:ring-2 focus:ring-accent/25" />
        <span className="num text-xs text-ink-2">{shown.length} of {errors.length}</span>
      </div>
      <div className="flex flex-wrap gap-1.5" role="group" aria-label="Error class">
        {[null, ...classes].map((c) => (
          <button key={c ?? "all"} type="button" aria-pressed={cls === c} onClick={() => setCls(c)}
            className={`rounded-full border px-3 py-1 text-xs transition-[background-color,color,border-color,scale] duration-150 active:scale-[0.97] ${
              cls === c ? "border-accent bg-accent text-accent-ink" : "border-line bg-surface-1 text-ink-2 hover:border-accent/40 hover:text-ink"}`}>
            {c ?? "All classes"}
          </button>
        ))}
      </div>
      <ul className="divide-y divide-line overflow-hidden rounded-xl border border-line bg-surface-1">
        {shown.map(([c, code, when]) => (
          <li key={code} className="grid gap-x-4 gap-y-0.5 px-4 py-2.5 sm:grid-cols-[minmax(0,18rem)_minmax(0,1fr)_auto] sm:items-baseline">
            <code className="num break-all text-[13px] text-ink">{code}</code>
            <p className="text-sm text-ink-2">{when}</p>
            <span className="text-xs text-ink-2 sm:text-right">{c}</span>
          </li>
        ))}
        {shown.length === 0 && <li className="px-4 py-6 text-center text-sm text-ink-2">No code matches.</li>}
      </ul>
    </div>
  );
}
