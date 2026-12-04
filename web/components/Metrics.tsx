"use client";

import { motion } from "motion/react";
import { rateToPercent } from "@/lib/decimal";
import { CopyValue, EASE_OUT, Value } from "./motion";
import type { PriceResponse } from "@/lib/types";
import { Card } from "./ui";

function Tile({ label, value, unit, note }: { label: string; value: string; unit?: string; note?: string }) {
  return (
    <div title={note}>
      <CopyValue text={value} label={label}
        className="rounded-xl border border-line bg-surface-2/60 p-3.5 text-[13px] text-ink-2 hover:border-accent/40 hover:bg-surface-2">
        <span className="mt-1 flex items-baseline gap-1 text-[15px] text-ink">
          <Value text={value} />
          {unit && <span className="text-xs text-ink-2">{unit}</span>}
        </span>
      </CopyValue>
    </div>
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
              transition={{ duration: 0.3, ease: EASE_OUT, delay: [0, 0.04, 0.07, 0.09][i] }} className="min-w-0">
              <CopyValue text={value} label={label} className="-m-2 rounded-lg p-2 text-xs text-ink-2 hover:bg-surface-2/70">
                <span className="mt-1 block text-xl font-semibold tracking-tight text-ink xl:text-2xl"><Value text={value} /></span>
                <span className="block text-[11px] text-ink-2">{unit}</span>
              </CopyValue>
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
