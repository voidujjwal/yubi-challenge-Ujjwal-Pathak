"use client";

import { useMemo } from "react";
import {
  Bar, BarChart, CartesianGrid, LabelList, Legend, ResponsiveContainer, Scatter, ScatterChart, Tooltip,
  XAxis, YAxis,
} from "recharts";
import { plain, rateToPercent } from "@/lib/decimal";
import type { BatchResponse } from "@/lib/types";
import { Card } from "../ui";

// Floats here only place marks on the screen; every tooltip shows the engine's exact string.
const C = { s1: "var(--series-1)", s2: "var(--series-2)", grid: "var(--grid)", axis: "#4b6468", critical: "var(--critical)" };
const axisProps = { stroke: C.axis, tick: { fill: C.axis, fontSize: 11 }, tickLine: false, axisLine: { stroke: C.grid } };
const CHART_MS = 250;
const MAX_POINTS = 2000;

export type ResultRow = Record<string, string>;

function Tip({ active, payload, lines }: {
  active?: boolean; payload?: { payload: Record<string, string | number> }[];
  lines: (d: Record<string, string | number>) => [string, string][];
}) {
  if (!active || !payload?.length) return null;
  const d = payload[0].payload;
  return (
    <div className="rounded-lg border border-line bg-surface-1 px-3 py-2 text-xs shadow-lg">
      {lines(d).map(([k, v], i) => (
        <div key={k} className={`flex justify-between gap-4 ${i ? "text-ink-2" : "mb-1 font-medium text-ink"}`}>
          <span>{k}</span><span className="num text-ink">{v}</span>
        </div>
      ))}
    </div>
  );
}

function PriceYield({ ok }: { ok: ResultRow[] }) {
  const step = Math.max(1, Math.ceil(ok.length / MAX_POINTS));
  const points = useMemo(() => {
    const series: Record<string, Record<string, string | number>[]> = { YIELD: [], CLEAN_PRICE: [] };
    ok.forEach((r, i) => {
      if (i % step) return;
      const pct = rateToPercent(r.ytm) ?? r.ytm;
      (series[r.quote_type] ?? series.YIELD).push({
        x: Number(pct), y: Number(r.clean_price), id: r.bond_id, ytm: pct, clean: plain(r.clean_price),
        md: plain(r.modified_duration),
      });
    });
    return series;
  }, [ok, step]);
  return (
    <Card title="Clean price against yield" aside={step > 1 ? `every ${step}th of ${ok.length.toLocaleString("en-US")} priced rows` : `${ok.length.toLocaleString("en-US")} priced rows`}>
      <div className="h-72">
        <ResponsiveContainer>
          <ScatterChart margin={{ top: 8, right: 12, bottom: 4, left: 0 }}>
            <CartesianGrid stroke={C.grid} />
            <XAxis dataKey="x" type="number" name="yield" unit="%" domain={["auto", "auto"]} {...axisProps}
              tickFormatter={(v: number) => v.toFixed(1)} />
            <YAxis dataKey="y" type="number" name="clean" width={56} domain={["auto", "auto"]} {...axisProps}
              tickFormatter={(v: number) => v.toFixed(0)} />
            <Tooltip cursor={{ strokeDasharray: "3 3", stroke: C.axis }} content={
              <Tip lines={(d) => [[String(d.id), ""], ["yield", `${d.ytm}%`], ["clean", String(d.clean)], ["mod. duration", String(d.md)]]} />} />
            <Legend wrapperStyle={{ fontSize: 12, color: C.axis }} />
            <Scatter name="quoted as a yield" data={points.YIELD} fill={C.s1} fillOpacity={0.7}
              animationDuration={CHART_MS} animationEasing="ease-out" />
            <Scatter name="quoted as a clean price" data={points.CLEAN_PRICE} fill={C.s2} fillOpacity={0.7}
              animationDuration={CHART_MS} animationEasing="ease-out" />
          </ScatterChart>
        </ResponsiveContainer>
      </div>
      <p className="mt-2 text-xs text-ink-2">
        One dot per priced quote. Higher yields mean lower prices; longer bonds fall faster, which is their duration.
      </p>
    </Card>
  );
}

function DurationHistogram({ ok }: { ok: ResultRow[] }) {
  const bins = useMemo(() => {
    const values = ok.map((r) => Number(r.modified_duration));
    const top = Math.max(1, Math.ceil(Math.max(...values, 0)));
    const width = top > 30 ? 2 : 1;
    const counts = Array.from({ length: Math.ceil(top / width) }, (_, i) => ({ lo: i * width, hi: (i + 1) * width, n: 0 }));
    values.forEach((v) => { counts[Math.min(counts.length - 1, Math.floor(v / width))].n++; });
    return counts.map((c) => ({ ...c, label: `${c.lo}–${c.hi}` }));
  }, [ok]);
  return (
    <Card title="Modified duration" aside="priced rows per bucket, in years">
      <div className="h-56">
        <ResponsiveContainer>
          <BarChart data={bins} margin={{ top: 16, right: 12, bottom: 4, left: 0 }}>
            <CartesianGrid stroke={C.grid} vertical={false} />
            <XAxis dataKey="label" {...axisProps} minTickGap={16} />
            <YAxis {...axisProps} width={44} allowDecimals={false} />
            <Tooltip cursor={{ fill: "rgba(6,82,92,0.05)" }} content={
              <Tip lines={(d) => [[`${d.lo} to ${d.hi} years`, ""], ["rows", String(d.n)]]} />} />
            <Bar dataKey="n" fill={C.s1} radius={[4, 4, 0, 0]} animationDuration={CHART_MS} animationEasing="ease-out" />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </Card>
  );
}

function Rejections({ rejected }: { rejected: BatchResponse["rejected"] }) {
  const rows = [...rejected].sort((a, b) => b.count - a.count);
  return (
    <Card title="Rejected rows by reason" aside={rows.length ? "each one is a row in the results file" : undefined}>
      {rows.length === 0 ? (
        <p className="py-6 text-center text-sm text-ink-2">No rejected rows: every quote priced.</p>
      ) : (
        <div style={{ height: Math.max(120, rows.length * 30 + 24) }}>
          <ResponsiveContainer>
            <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 36, bottom: 4, left: 8 }}>
              <XAxis type="number" hide allowDecimals={false} />
              <YAxis type="category" dataKey="code" width={250} {...axisProps} axisLine={false}
                tick={{ fill: C.axis, fontSize: 11 }} />
              <Tooltip cursor={{ fill: "rgba(163,54,31,0.06)" }} content={
                <Tip lines={(d) => [[String(d.code), ""], ["error class", String(d.type)], ["rows", String(d.count)]]} />} />
              <Bar dataKey="count" fill={C.critical} radius={[0, 4, 4, 0]} barSize={16}
                animationDuration={CHART_MS} animationEasing="ease-out">
                <LabelList dataKey="count" position="right" fill={C.axis} fontSize={11} />
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </Card>
  );
}

export default function BatchCharts({ data, ok }: { data: BatchResponse; ok: ResultRow[] }) {
  return (
    <div className="grid grid-cols-1 gap-5 2xl:grid-cols-2">
      {ok.length > 0 && <div className="2xl:col-span-2"><PriceYield ok={ok} /></div>}
      {ok.length > 0 && <DurationHistogram ok={ok} />}
      <div className={ok.length ? "" : "2xl:col-span-2"}><Rejections rejected={data.rejected} /></div>
    </div>
  );
}
