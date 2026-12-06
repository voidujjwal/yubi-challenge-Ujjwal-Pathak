"use client";

import { useMemo, useState } from "react";
import { plain, rateToPercent } from "@/lib/decimal";
import { Card, Segmented } from "../ui";
import type { ResultRow } from "./BatchCharts";

const PAGE = 50;
type Filter = "all" | "ok" | "rejected";

/** Every row of the results file, filterable; the cells are the file's exact strings. */
export default function ResultsTable({ rows }: { rows: ResultRow[] }) {
  const [filter, setFilter] = useState<Filter>("all");
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(0);

  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    return rows.filter((r) =>
      (filter === "all" || (filter === "ok") === (r.status === "OK")) &&
      (!q || r.bond_id.toLowerCase().includes(q) || r.error_code.toLowerCase().includes(q)));
  }, [rows, filter, query]);
  const pages = Math.max(1, Math.ceil(shown.length / PAGE));
  const at = Math.min(page, pages - 1);
  const slice = shown.slice(at * PAGE, at * PAGE + PAGE);
  const go = (f: () => void) => { f(); setPage(0); };

  return (
    <Card title="Results" aside={
      <Segmented<Filter> id="rt" value={filter} onChange={(v) => go(() => setFilter(v))}
        options={[{ value: "all", label: "All" }, { value: "ok", label: "Priced" }, { value: "rejected", label: "Rejected" }]} />}>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <input type="search" value={query} onChange={(e) => go(() => setQuery(e.target.value))}
          placeholder="Find a bond id or error code" aria-label="Find a bond id or error code"
          className="w-full max-w-xs rounded-lg border border-line bg-surface-2 px-3 py-2 text-sm text-ink outline-none transition-[border-color,box-shadow] duration-150 focus:border-accent focus:ring-2 focus:ring-accent/25" />
        <span className="num text-xs text-ink-2">{shown.length.toLocaleString("en-US")} rows</span>
      </div>
      <div className="max-h-[32rem] overflow-auto rounded-lg border border-line">
        <table className="num w-full text-xs">
          <thead className="sticky top-0 bg-surface-2 text-ink-2">
            <tr>{["bond", "settles", "quote", "status", "yield %", "clean", "dirty", "mod. dur.", "DV01", "reason"].map((h) =>
              <th key={h} className="whitespace-nowrap px-2 py-1.5 text-right font-normal first:text-left">{h}</th>)}</tr>
          </thead>
          <tbody>
            {slice.map((r, i) => {
              const ok = r.status === "OK";
              return (
                <tr key={at * PAGE + i} className="border-t border-line transition-colors duration-150 hover:bg-surface-2/60">
                  <td className="whitespace-nowrap px-2 py-1 text-ink">{r.bond_id || "—"}</td>
                  <td className="whitespace-nowrap px-2 py-1 text-right">{r.settlement_date}</td>
                  <td className="whitespace-nowrap px-2 py-1 text-right">{r.quote_type === "CLEAN_PRICE" ? "price " : "yield "}{r.quote_value}</td>
                  <td className="px-2 py-1 text-right">
                    <span className={`rounded px-1.5 py-0.5 ${ok ? "bg-[#e3f4ef] text-[#0b5e4c]" : "bg-critical/10 text-critical"}`}>
                      {ok ? "OK" : r.error_code}
                    </span>
                  </td>
                  <td className="px-2 py-1 text-right">{ok ? rateToPercent(r.ytm) : ""}</td>
                  <td className="px-2 py-1 text-right">{ok ? plain(r.clean_price) : ""}</td>
                  <td className="px-2 py-1 text-right">{ok ? plain(r.dirty_price) : ""}</td>
                  <td className="px-2 py-1 text-right">{ok ? plain(r.modified_duration) : ""}</td>
                  <td className="px-2 py-1 text-right">{ok ? plain(r.dv01) : ""}</td>
                  <td className="max-w-[22rem] truncate px-2 py-1 text-left font-sans text-ink-2" title={r.error_message}>{r.error_message}</td>
                </tr>
              );
            })}
            {slice.length === 0 && (
              <tr><td colSpan={10} className="px-2 py-6 text-center font-sans text-ink-2">No rows match.</td></tr>
            )}
          </tbody>
        </table>
      </div>
      {pages > 1 && (
        <div className="mt-3 flex items-center justify-end gap-2 text-xs text-ink-2">
          <button type="button" disabled={at === 0} onClick={() => setPage(at - 1)}
            className="rounded-md border border-line px-2.5 py-1 transition-[background-color,scale] duration-150 enabled:hover:bg-surface-2 enabled:active:scale-[0.97] disabled:opacity-40">Previous</button>
          <span className="num">page {at + 1} of {pages}</span>
          <button type="button" disabled={at >= pages - 1} onClick={() => setPage(at + 1)}
            className="rounded-md border border-line px-2.5 py-1 transition-[background-color,scale] duration-150 enabled:hover:bg-surface-2 enabled:active:scale-[0.97] disabled:opacity-40">Next</button>
        </div>
      )}
    </Card>
  );
}
