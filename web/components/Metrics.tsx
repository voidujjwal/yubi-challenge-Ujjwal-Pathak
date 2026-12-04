"use client";

import { AnimatePresence, motion } from "motion/react";
import { plain, rateToPercent } from "@/lib/decimal";
import type { PriceResponse } from "@/lib/types";
import { Card } from "./ui";

/** The engine's exact string, swapped with a slide. Never tweened: an in-between number
 *  would be a number the engine never produced. */
function Value({ text, className = "" }: { text: string; className?: string }) {
  return (
    <span className={`relative inline-flex overflow-hidden ${className}`}>
      <AnimatePresence mode="popLayout" initial={false}>
        <motion.span
          key={text}
          initial={{ y: "70%", opacity: 0, filter: "blur(4px)" }}
          animate={{ y: 0, opacity: 1, filter: "blur(0px)" }}
          exit={{ y: "-70%", opacity: 0, filter: "blur(4px)" }}
          transition={{ type: "spring", stiffness: 420, damping: 34 }}
          className="num"
        >
          {plain(text)}
        </motion.span>
      </AnimatePresence>
    </span>
  );
}

function Tile({ label, value, unit, note }: { label: string; value: string; unit?: string; note?: string }) {
  return (
    <motion.div layout className="rounded-xl border border-line bg-surface-2/60 p-3.5" title={note}>
      <div className="text-[11px] uppercase tracking-wider text-ink-2">{label}</div>
      <div className="mt-1 flex items-baseline gap-1 text-[15px] text-ink">
        <Value text={value} />
        {unit && <span className="text-xs text-ink-2">{unit}</span>}
      </div>
    </motion.div>
  );
}

export default function Metrics({ data }: { data: PriceResponse }) {
  const r = data.result;
  const solved = data.quote_type === "CLEAN_PRICE";
  return (
    <div className="flex flex-col gap-5">
      <Card title="Price" aside={solved ? `yield solved in ${r.solver_iterations} Newton steps` : "priced from the yield"}>
        <div className="grid grid-cols-2 gap-x-4 gap-y-5 2xl:grid-cols-4">
          {[
            ["Clean", r.clean_price, "per 100"],
            ["Dirty", r.dirty_price, "per 100"],
            ["Accrued", r.accrued_interest, "per 100"],
            ["Yield", rateToPercent(r.ytm) ?? r.ytm, "%"],
          ].map(([label, value, unit], i) => (
            <motion.div key={label} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.05 * i }} className="min-w-0">
              <div className="text-xs text-ink-2">{label}</div>
              <div className="mt-1 text-xl font-semibold tracking-tight text-ink xl:text-2xl"><Value text={value} /></div>
              <div className="text-[11px] text-ink-2">{unit}</div>
            </motion.div>
          ))}
        </div>
      </Card>

      <Card title="Risk and demand" aside={`face ${data.bond.face} · E = ${data.elasticity}`}>
        <div className="grid grid-cols-2 gap-3 xl:grid-cols-3 2xl:grid-cols-4">
          <Tile label="Modified duration" value={r.modified_duration} unit="yrs" />
          <Tile label="Macaulay duration" value={r.macaulay_duration} unit="yrs" />
          <Tile label="Convexity" value={r.convexity} />
          <Tile label="DV01" value={r.dv01} unit="per 100" note="price change for a 1bp fall in yield" />
          <Tile label="DV01 position" value={r.dv01_position} note="for the bond's face" />
          <Tile label="Accrued amount" value={r.accrued_amount} note="for the bond's face" />
          <Tile label="Demand per +1bp" value={r.qty_change_pct_per_bp} unit="%"
            note="% change in quantity demanded for +1bp of yield" />
          <Tile label="Linear rule valid to" value={r.linear_valid_bp ?? "—"} unit={r.linear_valid_bp ? "bp" : undefined}
            note="largest yield move with ≤5% error in the linear demand rule" />
        </div>
      </Card>
    </div>
  );
}
