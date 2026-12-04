"use client";

import { motion } from "motion/react";
import { isDecimal } from "@/lib/decimal";
import type { BondInput, Conventions, FormState, QuoteType } from "@/lib/types";
import { PRESETS } from "./presets";
import { Card, Field, Segmented, Select, TextInput, spring } from "./ui";

export const FALLBACK_CONVENTIONS: Conventions = {
  calendars: ["SAMPLE", "WEEKENDS_ONLY"],
  day_counts: ["ACT_ACT_ISMA", "THIRTY_360_US", "ACT_360", "ACT_365F"],
  business_day_conventions: ["FOLLOWING", "MODIFIED_FOLLOWING", "PRECEDING", "MODIFIED_PRECEDING", "UNADJUSTED"],
  coupon_rules: ["ACCRUAL_FRACTION", "FIXED_PER_PERIOD"],
  frequencies: [1, 2, 4, 12],
};

const FREQ_LABEL: Record<number, string> = { 1: "Annual", 2: "Semi-annual", 4: "Quarterly", 12: "Monthly" };

/** Client-side checks only catch typos early; the engine is the authority and re-validates. */
export function formProblems(form: FormState): string[] {
  const p: string[] = [];
  if (!isDecimal(form.bond.face)) p.push("face");
  if (!isDecimal(form.bond.coupon_pct)) p.push("coupon");
  if (!isDecimal(form.value)) p.push(form.quote_type === "YIELD" ? "yield" : "clean price");
  if (!form.bond.issue_date || !form.bond.maturity_date || !form.settlement_date) p.push("dates");
  if (form.elasticity && !isDecimal(form.elasticity)) p.push("elasticity");
  return p;
}

export default function BondForm({ form, setForm, conventions, activePreset, onPreset }: {
  form: FormState;
  setForm: (f: FormState) => void;
  conventions: Conventions;
  activePreset: number | null;
  onPreset: (i: number) => void;
}) {
  const bond = <K extends keyof BondInput>(key: K, value: BondInput[K]) =>
    setForm({ ...form, bond: { ...form.bond, [key]: value } });
  const top = <K extends keyof FormState>(key: K, value: FormState[K]) => setForm({ ...form, [key]: value });
  const bad = (ok: boolean) => ({ "aria-invalid": !ok });

  return (
    <div className="flex flex-col gap-5">
      <Card title="Presets" aside="real edge cases" delay={0.05}>
        <div className="flex flex-wrap gap-2">
          {PRESETS.map((p, i) => (
            <button
              key={p.name}
              type="button"
              title={p.note}
              aria-pressed={activePreset === i}
              onClick={() => onPreset(i)}
              // Tailwind's hover: only applies where a pointer can hover, so a tap never lifts the chip
              className={`rounded-full border px-3 py-1 text-xs transition-[translate,scale,color,background-color,border-color] duration-150 ease-[var(--ease-out)] hover:-translate-y-0.5 active:scale-[0.97] motion-reduce:hover:translate-y-0 ${
                activePreset === i ? "border-accent bg-accent text-accent-ink" : "border-line bg-surface-2 text-ink-2 hover:text-ink"
              }`}
            >
              {p.name}
            </button>
          ))}
        </div>
      </Card>

      <Card title="Market quote" delay={0.1}>
        <div className="flex flex-col gap-4">
          <Segmented<QuoteType>
            id="quote"
            value={form.quote_type}
            onChange={(v) => setForm({ ...form, quote_type: v, value: v === "YIELD" ? "5" : "100" })}
            options={[{ value: "YIELD", label: "Yield → price" }, { value: "CLEAN_PRICE", label: "Price → yield" }]}
          />
          <div className="grid grid-cols-2 gap-3">
            <Field label={form.quote_type === "YIELD" ? "Yield to maturity" : "Clean price"}
              hint={form.quote_type === "YIELD" ? "% a year" : "per 100 face"}>
              <TextInput inputMode="decimal" value={form.value} {...bad(isDecimal(form.value))}
                onChange={(e) => top("value", e.target.value)} />
            </Field>
            <Field label="Settlement">
              <TextInput type="date" value={form.settlement_date} onChange={(e) => top("settlement_date", e.target.value)} />
            </Field>
          </div>
          <Field label="Price elasticity of demand" hint="E, for the demand response">
            <TextInput inputMode="decimal" value={form.elasticity} {...bad(!form.elasticity || isDecimal(form.elasticity))}
              onChange={(e) => top("elasticity", e.target.value)} />
          </Field>
        </div>
      </Card>

      <Card title="Term sheet" delay={0.15}>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Face">
            <TextInput inputMode="decimal" value={form.bond.face} {...bad(isDecimal(form.bond.face))}
              onChange={(e) => bond("face", e.target.value)} />
          </Field>
          <Field label="Coupon" hint="% a year">
            <TextInput inputMode="decimal" value={form.bond.coupon_pct} {...bad(isDecimal(form.bond.coupon_pct))}
              onChange={(e) => bond("coupon_pct", e.target.value)} />
          </Field>
          <Field label="Issue date">
            <TextInput type="date" value={form.bond.issue_date} onChange={(e) => bond("issue_date", e.target.value)} />
          </Field>
          <Field label="Maturity date">
            <TextInput type="date" value={form.bond.maturity_date} onChange={(e) => bond("maturity_date", e.target.value)} />
          </Field>
          <Field label="Frequency">
            <select
              value={form.bond.frequency}
              onChange={(e) => bond("frequency", Number(e.target.value))}
              className="w-full rounded-lg border border-line bg-surface-2 px-3 py-2 text-sm text-ink outline-none focus:border-accent focus:ring-2 focus:ring-accent/25"
            >
              {conventions.frequencies.map((f) => <option key={f} value={f}>{FREQ_LABEL[f] ?? f}</option>)}
            </select>
          </Field>
          <Field label="Day count">
            <Select value={form.bond.day_count} options={conventions.day_counts}
              onChange={(e) => bond("day_count", e.target.value)} />
          </Field>
          <Field label="Business day">
            <Select value={form.bond.business_day_convention} options={conventions.business_day_conventions}
              onChange={(e) => bond("business_day_convention", e.target.value)} />
          </Field>
          <Field label="Calendar">
            <Select value={form.bond.calendar} options={conventions.calendars}
              onChange={(e) => bond("calendar", e.target.value)} />
          </Field>
          <Field label="Coupon rule">
            <Select value={form.bond.coupon_rule} options={conventions.coupon_rules}
              onChange={(e) => bond("coupon_rule", e.target.value)} />
          </Field>
          <Field label="First coupon" hint="optional, stub">
            <TextInput type="date" value={form.bond.first_coupon_date}
              onChange={(e) => bond("first_coupon_date", e.target.value)} />
          </Field>
          <label className="col-span-2 flex cursor-pointer items-center gap-3 pt-1 text-sm text-ink-2">
            <button
              type="button"
              role="switch"
              aria-checked={form.bond.end_of_month}
              onClick={() => bond("end_of_month", !form.bond.end_of_month)}
              className={`relative h-6 w-11 rounded-full transition-[background-color,scale] duration-150 active:scale-[0.95] ${form.bond.end_of_month ? "bg-accent" : "bg-surface-2 ring-1 ring-line"}`}
            >
              <motion.span layout transition={spring}
                className={`absolute top-1 h-4 w-4 rounded-full bg-ink ${form.bond.end_of_month ? "right-1" : "left-1"}`} />
            </button>
            End-of-month rule
          </label>
        </div>
      </Card>
    </div>
  );
}
