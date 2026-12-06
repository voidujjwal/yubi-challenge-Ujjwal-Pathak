"use client";

import { useRef, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { EASE_OUT } from "../motion";

export interface PickedFile {
  name: string;
  text: string;
  bytes: number;
  rows: number;
  missing: string[];        // required header columns the file lacks
}

/** Decimal units (1 MB = 1,000,000 bytes), as Vercel states its 4.5 MB limit. */
export function formatBytes(n: number): string {
  if (n < 1000) return `${n} B`;
  if (n < 1_000_000) return `${(n / 1000).toFixed(1)} KB`;
  return `${(n / 1_000_000).toFixed(2).replace(/\.?0+$/, "")} MB`;
}

/** One CSV slot: drop a file on it, or click to choose one. Reading happens in the browser;
 *  nothing is sent until the user presses Price. */
export default function DropZone({ label, hint, file, problem, onFile, onClear }: {
  label: string;
  hint: string;
  file: PickedFile | null;
  problem: string | null;
  onFile: (f: File) => void;
  onClear: () => void;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const take = (list: FileList | null) => { if (list?.[0]) onFile(list[0]); };

  return (
    <div>
      <div className="mb-1.5 flex items-baseline justify-between text-xs text-ink-2">
        <span>{label}</span>
        <span className="num">{hint}</span>
      </div>
      <AnimatePresence mode="popLayout" initial={false}>
        {file ? (
          <motion.div key="file" initial={{ opacity: 0, scale: 0.98 }} animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 0.98 }} transition={{ duration: 0.18, ease: EASE_OUT }}
            className={`flex items-center gap-3 rounded-xl border p-3 ${problem ? "border-critical/50 bg-[#fbf1ee]" : "border-line bg-surface-2/60"}`}>
            <span aria-hidden="true" className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-surface-1 text-[11px] font-medium text-ink ring-1 ring-line">CSV</span>
            <div className="min-w-0 flex-1">
              <div className="truncate text-sm text-ink">{file.name}</div>
              <div className="num text-xs text-ink-2">{formatBytes(file.bytes)} · {file.rows.toLocaleString("en-US")} rows</div>
              {problem && <div className="mt-1 text-xs text-critical">{problem}</div>}
            </div>
            <button type="button" onClick={onClear} aria-label={`Remove ${file.name}`}
              className="rounded-md px-2 py-1 text-xs text-ink-2 transition-[background-color,scale] duration-150 hover:bg-surface-1 hover:text-ink active:scale-[0.97]">
              Remove
            </button>
          </motion.div>
        ) : (
          <motion.button key="drop" type="button"
            initial={{ opacity: 0, scale: 0.98 }} animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 0.98 }} transition={{ duration: 0.18, ease: EASE_OUT }}
            onClick={() => input.current?.click()}
            onDragOver={(e) => { e.preventDefault(); setOver(true); }}
            onDragLeave={() => setOver(false)}
            onDrop={(e) => { e.preventDefault(); setOver(false); take(e.dataTransfer.files); }}
            className={`flex w-full flex-col items-center justify-center gap-1 rounded-xl border border-dashed px-4 py-6 text-center transition-[background-color,border-color,scale] duration-150 active:scale-[0.99] ${
              over ? "border-accent bg-accent/5" : "border-line bg-surface-2/40 hover:border-accent/50 hover:bg-surface-2/70"}`}>
            <span className="text-sm text-ink">{over ? "Drop to read it" : "Drop a CSV here, or choose a file"}</span>
            <span className="text-xs text-ink-2">Read in your browser; sent only when you press Price</span>
          </motion.button>
        )}
      </AnimatePresence>
      <input ref={input} type="file" accept=".csv,text/csv" className="sr-only" tabIndex={-1}
        onChange={(e) => { take(e.target.files); e.target.value = ""; }} />
    </div>
  );
}
