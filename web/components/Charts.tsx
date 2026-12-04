"use client";

import { useMemo, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import {
  Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, ReferenceDot, ReferenceLine,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { plain, rateToPercent } from "@/lib/decimal";
import type { PriceResponse } from "@/lib/types";
import { EASE_OUT } from "./motion";
import { Card, Segmented } from "./ui";

// Charts plot floats (pixels need no 34 digits); every tooltip and the table show the
// engine's exact strings.
const C = { s1: "var(--series-1)", s2: "var(--series-2)", s3: "var(--series-3)", grid: "var(--grid)",
  axis: "#4b6468", neutral: "var(--neutral-mark)" };
// Charts re-draw on every re-price, so the morph stays short: the numbers are what you read.
const CHART_MS = 250;
const axisProps = { stroke: C.axis, tick: { fill: C.axis, fontSize: 11 }, tickLine: false, axisLine: { stroke: C.grid } };

type Row = Record<string, string | number | boolean | null>;

function ExactTooltip({ active, payload, rows }: {
  active?: boolean; payload?: { payload: Row }[];
  rows: { key: string; label: string; color?: string; suffix?: string }[];
}) {
  if (!active || !payload?.length) return null;
  const d = payload[0].payload;
  return (
    <div className="rounded-lg border border-line bg-surface-1 px-3 py-2 text-xs shadow-lg">
      <div className="mb-1 font-medium text-ink">{String(d.title)}</div>
      {rows.filter((r) => d[r.key] != null).map((r) => (
        <div key={r.key} className="flex items-center justify-between gap-4 text-ink-2">
          <span className="flex items-center gap-1.5">
            {r.color && <span className="inline-block h-2 w-2 rounded-full" style={{ background: r.color }} />}
            {r.label}
          </span>
          <span className="num text-ink">{plain(String(d[r.key]))}{r.suffix ?? ""}</span>
        </div>
      ))}
    </div>
  );
}

function PriceYield({ data }: { data: PriceResponse }) {
  const [view, setView] = useState<"levels" | "error">("levels");
  const rows = useMemo(() => data.curve.map((p) => {
    const pct = rateToPercent(p.yield) ?? p.yield;
    return { x: Number(pct), title: `yield ${pct.includes(".") ? pct.replace(/\.?0+$/, "") : pct}%`, dirty: Number(p.dirty), clean: Number(p.clean),
      durErr: Number(p.duration_error), convErr: Number(p.convexity_error),
      dirtyS: p.dirty, cleanS: p.clean, durS: p.duration_approx, convS: p.convexity_approx,
      durErrS: p.duration_error, convErrS: p.convexity_error };
  }), [data]);
  const x = Number(rateToPercent(data.result.ytm));
  const xAxis = <XAxis dataKey="x" type="number" domain={["dataMin", "dataMax"]} unit="%" {...axisProps}
    tickFormatter={(v: number) => v.toFixed(1)} />;
  return (
    <Card title="Price–yield" delay={0.05} aside={
      <Segmented id="py" value={view} onChange={setView}
        options={[{ value: "levels", label: "Price curve" }, { value: "error", label: "Approximation error" }]} />}>
      <AnimatePresence mode="wait" initial={false}>
        <motion.div key={view} initial={{ opacity: 0, x: 12 }} animate={{ opacity: 1, x: 0 }}
          exit={{ opacity: 0, x: -12 }} transition={{ duration: 0.2, ease: EASE_OUT }} className="h-72">
          <ResponsiveContainer>
            {view === "levels" ? (
              <LineChart data={rows} margin={{ top: 8, right: 12, bottom: 4, left: 0 }}>
                <CartesianGrid stroke={C.grid} vertical={false} />
                {xAxis}
                <YAxis {...axisProps} width={56} domain={["auto", "auto"]} tickFormatter={(v: number) => v.toFixed(1)} />
                <Tooltip cursor={{ stroke: C.axis, strokeDasharray: "3 3" }} content={
                  <ExactTooltip rows={[
                    { key: "dirtyS", label: "dirty", color: C.s1 },
                    { key: "cleanS", label: "clean", color: C.s2 },
                  ]} />} />
                <Legend iconType="plainline" wrapperStyle={{ fontSize: 12, color: C.axis }} />
                <Line name="dirty" dataKey="dirty" stroke={C.s1} strokeWidth={2} dot={false} animationDuration={CHART_MS} animationEasing="ease-out" />
                <Line name="clean" dataKey="clean" stroke={C.s2} strokeWidth={2} dot={false} animationDuration={CHART_MS} animationEasing="ease-out" />
                <ReferenceDot x={x} y={Number(data.result.dirty_price)} r={5} fill={C.s1} stroke="var(--surface-1)" strokeWidth={2} />
                <ReferenceDot x={x} y={Number(data.result.clean_price)} r={5} fill={C.s2} stroke="var(--surface-1)" strokeWidth={2} />
              </LineChart>
            ) : (
              <LineChart data={rows} margin={{ top: 8, right: 12, bottom: 4, left: 0 }}>
                <CartesianGrid stroke={C.grid} vertical={false} />
                {xAxis}
                <YAxis {...axisProps} width={56} tickFormatter={(v: number) => v.toFixed(2)} />
                <Tooltip cursor={{ stroke: C.axis, strokeDasharray: "3 3" }} content={
                  <ExactTooltip rows={[
                    { key: "durErrS", label: "error, duration only", color: C.s2 },
                    { key: "convErrS", label: "error, + convexity", color: C.s3 },
                    { key: "dirtyS", label: "exact dirty" },
                  ]} />} />
                <Legend iconType="plainline" wrapperStyle={{ fontSize: 12, color: C.axis }} />
                <ReferenceLine y={0} stroke={C.axis} strokeOpacity={0.4} />
                <ReferenceLine x={x} stroke={C.axis} strokeOpacity={0.4} strokeDasharray="3 3" />
                <Line name="duration only" dataKey="durErr" stroke={C.s2} strokeWidth={2} dot={false} animationDuration={CHART_MS} animationEasing="ease-out" />
                <Line name="duration + convexity" dataKey="convErr" stroke={C.s3} strokeWidth={2} dot={false} animationDuration={CHART_MS} animationEasing="ease-out" />
              </LineChart>
            )}
          </ResponsiveContainer>
        </motion.div>
      </AnimatePresence>
      <p className="mt-2 text-xs text-ink-2">
        {view === "levels"
          ? "Exact prices per 100 across ±300bp (clipped to the −10%…100% market range); dots mark the quote. Clean = dirty − accrued, so the curves are parallel."
          : "Exact dirty price minus the Taylor estimate from the quoted yield, per 100. The duration line's error is convexity; adding the convexity term leaves only higher-order error."}
      </p>
    </Card>
  );
}

function CashFlows({ data }: { data: PriceResponse }) {
  const [table, setTable] = useState(false);
  const rows = useMemo(() => data.cash_flows.map((f) => ({
    title: `${f.payment_date}${f.is_stub ? " (stub)" : ""}${f.remaining ? "" : " · paid"}`,
    date: f.payment_date, amount: Number(f.amount), pv: f.pv == null ? null : Number(f.pv),
    remaining: f.remaining, amountS: f.amount, pvS: f.pv, couponS: f.coupon, tS: f.t,
  })), [data]);
  const remaining = data.cash_flows.filter((f) => f.remaining).length;
  return (
    <Card title="Cash flows" delay={0.1} aside={
      <Segmented id="cf" value={table ? "table" : "chart"} onChange={(v) => setTable(v === "table")}
        options={[{ value: "chart", label: "Chart" }, { value: "table", label: "Table" }]} />}>
      <AnimatePresence mode="wait" initial={false}>
        {table ? (
          <motion.div key="t" initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.2, ease: EASE_OUT }}
            className="max-h-72 overflow-auto rounded-lg border border-line">
            <table className="num w-full text-xs">
              <thead className="sticky top-0 bg-surface-2 text-ink-2">
                <tr>{["payment", "accrual end", "coupon", "amount", "t (periods)", "PV"].map((h) =>
                  <th key={h} className="px-2 py-1.5 text-right font-normal first:text-left">{h}</th>)}</tr>
              </thead>
              <tbody>
                {data.cash_flows.map((f) => (
                  <tr key={f.accrual_end} className={`border-t border-line transition-colors duration-150 hover:bg-surface-2/60 ${f.remaining ? "text-ink" : "text-ink-2/60"}`}>
                    <td className="px-2 py-1">{f.payment_date}{f.is_stub ? " ·stub" : ""}</td>
                    <td className="px-2 py-1 text-right">{f.accrual_end}</td>
                    <td className="px-2 py-1 text-right">{plain(f.coupon)}</td>
                    <td className="px-2 py-1 text-right">{plain(f.amount)}</td>
                    <td className="px-2 py-1 text-right">{f.t ?? "paid"}</td>
                    <td className="px-2 py-1 text-right">{f.pv ? plain(f.pv) : ""}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </motion.div>
        ) : (
          <motion.div key="c" initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.2, ease: EASE_OUT }} className="h-64">
            <ResponsiveContainer>
              <BarChart data={rows} barGap={2} margin={{ top: 8, right: 12, bottom: 4, left: 0 }}>
                <CartesianGrid stroke={C.grid} vertical={false} />
                <XAxis dataKey="date" {...axisProps} minTickGap={24} tickFormatter={(d: string) => d.slice(0, 7)} />
                <YAxis {...axisProps} width={56} scale="sqrt" tickFormatter={(v: number) => v.toFixed(0)} />
                <Tooltip cursor={{ fill: "rgba(6,82,92,0.05)" }} content={
                  <ExactTooltip rows={[
                    { key: "amountS", label: "amount", color: C.s1 },
                    { key: "pvS", label: "present value", color: C.s3 },
                    { key: "tS", label: "t (periods)" },
                  ]} />} />
                <Legend wrapperStyle={{ fontSize: 12, color: C.axis }} />
                <Bar name="amount (paid flows grey)" dataKey="amount" fill={C.s1} radius={[4, 4, 0, 0]} animationDuration={CHART_MS} animationEasing="ease-out">
                  {rows.map((r) => <Cell key={r.date} fill={r.remaining ? C.s1 : C.neutral} />)}
                </Bar>
                <Bar name="present value" dataKey="pv" fill={C.s3} radius={[4, 4, 0, 0]} animationDuration={CHART_MS} animationEasing="ease-out" />
              </BarChart>
            </ResponsiveContainer>
          </motion.div>
        )}
      </AnimatePresence>
      <p className="mt-2 text-xs text-ink-2">
        {remaining} of {data.cash_flows.length} flows remain at settlement {data.settlement_date}; per 100 face,
        square-root scale so coupons stay visible beside the principal.
      </p>
    </Card>
  );
}

function DurationContribution({ data }: { data: PriceResponse }) {
  const f = Number(data.bond.frequency);
  const p = Number(data.result.dirty_price);
  const rows = useMemo(() => data.cash_flows.filter((c) => c.remaining).map((c) => {
    const years = (Number(c.t) * Number(c.pv)) / (f * p);
    return { title: c.payment_date, date: c.payment_date, years, yearsS: years.toFixed(6) + " yrs (float, display)" };
  }), [data, f, p]);
  return (
    <Card title="Where the duration comes from" delay={0.15}
      aside={`bars sum to Macaulay ${Number(data.result.macaulay_duration).toFixed(4)} yrs`}>
      <div className="h-56">
        <ResponsiveContainer>
          <BarChart data={rows} margin={{ top: 8, right: 12, bottom: 4, left: 0 }}>
            <CartesianGrid stroke={C.grid} vertical={false} />
            <XAxis dataKey="date" {...axisProps} minTickGap={24} tickFormatter={(d: string) => d.slice(0, 7)} />
            <YAxis {...axisProps} width={56} tickFormatter={(v: number) => v.toFixed(2)} />
            <Tooltip cursor={{ fill: "rgba(6,82,92,0.05)" }}
              content={<ExactTooltip rows={[{ key: "yearsS", label: "contribution", color: C.s1 }]} />} />
            <Bar dataKey="years" fill={C.s1} radius={[4, 4, 0, 0]} animationDuration={CHART_MS} animationEasing="ease-out" />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <p className="mt-2 text-xs text-ink-2">Each flow&apos;s t·PV / (f·P): the time-weighted share of the price it pays back.</p>
    </Card>
  );
}

export default function Charts({ data }: { data: PriceResponse }) {
  return (
    <div className="grid grid-cols-1 gap-5 2xl:grid-cols-2">
      <div className="2xl:col-span-2"><PriceYield data={data} /></div>
      <CashFlows data={data} />
      <DurationContribution data={data} />
    </div>
  );
}
