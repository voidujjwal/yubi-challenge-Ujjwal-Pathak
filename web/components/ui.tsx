"use client";

import { motion } from "motion/react";
import type { ReactNode } from "react";

export const spring = { type: "spring", stiffness: 380, damping: 32 } as const;

export function Card({ title, aside, children, className = "", delay = 0 }: {
  title?: ReactNode; aside?: ReactNode; children: ReactNode; className?: string; delay?: number;
}) {
  return (
    <motion.section
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ ...spring, delay }}
      className={`rounded-2xl border border-line bg-surface-1 p-5 ${className}`}
    >
      {(title || aside) && (
        <header className="mb-4 flex items-baseline justify-between gap-3">
          <h2 className="text-sm font-medium tracking-wide text-ink">{title}</h2>
          {aside && <div className="text-xs text-ink-2">{aside}</div>}
        </header>
      )}
      {children}
    </motion.section>
  );
}

export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <label className="flex flex-col gap-1.5">
      <span className="flex items-baseline justify-between text-xs text-ink-2">
        {label}
        {hint && <span className="text-[13px] text-ink-2">{hint}</span>}
      </span>
      {children}
    </label>
  );
}

const control =
  "w-full rounded-lg border border-line bg-surface-2 px-3 py-2 text-sm text-ink outline-none transition-[border-color,box-shadow] duration-150 " +
  "focus:border-accent focus:ring-2 focus:ring-accent/25 aria-[invalid=true]:border-critical";

export function TextInput(props: React.InputHTMLAttributes<HTMLInputElement>) {
  return <input {...props} className={`${control} num ${props.className ?? ""}`} />;
}

export function Select({ options, ...props }: React.SelectHTMLAttributes<HTMLSelectElement> & {
  options: (string | number)[];
}) {
  return (
    <select {...props} className={control}>
      {options.map((o) => (
        <option key={o} value={o}>{String(o).replaceAll("_", " ")}</option>
      ))}
    </select>
  );
}

/** Pill toggle with a sliding highlight (shared layoutId). */
export function Segmented<T extends string>({ id, value, options, onChange }: {
  id: string; value: T; options: { value: T; label: string }[]; onChange: (v: T) => void;
}) {
  return (
    <div className="relative grid grid-flow-col auto-cols-fr rounded-xl border border-line bg-surface-2 p-1">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          onClick={() => onChange(o.value)}
          aria-pressed={value === o.value}
          className={`relative z-10 rounded-lg px-3 py-1.5 text-sm transition-[color,scale] duration-150 ease-[var(--ease-out)] active:scale-[0.97] ${value === o.value ? "text-accent-ink" : "text-ink-2 hover:text-ink"}`}
        >
          {value === o.value && (
            <motion.span layoutId={`seg-${id}`} transition={spring}
              className="absolute inset-0 -z-10 rounded-lg bg-accent" />
          )}
          {o.label}
        </button>
      ))}
    </div>
  );
}
