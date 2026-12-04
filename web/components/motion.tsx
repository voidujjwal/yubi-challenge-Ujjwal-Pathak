"use client";

// Shared motion pieces for both pages: one curve, the engine's number swap, and copy-on-click.

import { AnimatePresence, motion } from "motion/react";
import { useRef, useState, type ReactNode } from "react";
import { plain } from "@/lib/decimal";

/** Strong ease-out for anything entering or answering a click (Emil Kowalski's UI curve). */
export const EASE_OUT = [0.23, 1, 0.32, 1] as const;

/** The engine's exact string, swapped with a short slide and blur. Never tweened: an in-between
 *  number would be a number the engine never produced. `still` swaps instantly (direct
 *  manipulation, such as a slider drag, where the number must follow the hand). */
export function Value({ text, still = false, className = "" }: { text: string; still?: boolean; className?: string }) {
  if (still) return <span className={`num ${className}`}>{plain(text)}</span>;
  return (
    // inline styles, not utility classes: the landing page has no Tailwind
    <span className={className} style={{ position: "relative", display: "inline-flex", maxWidth: "100%", overflow: "hidden" }}>
      <AnimatePresence mode="popLayout" initial={false}>
        <motion.span
          key={text}
          initial={{ y: "70%", opacity: 0, filter: "blur(4px)" }}
          animate={{ y: 0, opacity: 1, filter: "blur(0px)" }}
          exit={{ y: "-70%", opacity: 0, filter: "blur(4px)" }}
          transition={{ duration: 0.22, ease: EASE_OUT }}
          className="num"
        >
          {plain(text)}
        </motion.span>
      </AnimatePresence>
    </span>
  );
}

/** Wraps a result so a click copies the engine's exact digits; the label crossfades to "Copied". */
export function CopyValue({ text, label, className = "", children }: {
  text: string; label: ReactNode; className?: string; children: ReactNode;
}) {
  const [copied, setCopied] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const copy = () => {
    navigator.clipboard?.writeText(plain(text)).then(() => {
      setCopied(true);
      if (timer.current) clearTimeout(timer.current);
      timer.current = setTimeout(() => setCopied(false), 1200);
    }, () => {});
  };
  return (
    <button type="button" onClick={copy} className={`copy-value ${className}`}
      aria-label={`Copy ${typeof label === "string" ? label : "value"} ${plain(text)}`}>
      <span className="copy-value__label">
        <span data-on={!copied}>{label}</span>
        <span data-on={copied} aria-hidden={!copied}>Copied</span>
      </span>
      {children}
      <span className="sr-only" role="status">{copied ? "Copied" : ""}</span>
    </button>
  );
}
