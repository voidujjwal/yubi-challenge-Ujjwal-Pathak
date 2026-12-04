import { PRESETS, DEFAULT_FORM } from "@/components/presets";
import type { FormState } from "@/lib/types";

// The landing page's bond list: the test page's six presets and three more term sheets, so the
// window shows a full list. Every value is a string the engine parses exactly.
const extra = (bond: Partial<FormState["bond"]>, quote: Partial<FormState>): FormState => ({
  ...DEFAULT_FORM, ...quote, bond: { ...DEFAULT_FORM.bond, ...bond },
});

export const LANDING_BONDS: { id: string; name: string; note: string; form: FormState }[] = [
  ...PRESETS.map((p, i) => ({ id: `p${i}`, name: p.name, note: p.note, form: p.form })),
  {
    id: "x1", name: "Two-year annual", note: "3% ACT/365F, weekends only",
    form: extra({ coupon_pct: "3", issue_date: "2025-01-15", maturity_date: "2027-01-15", frequency: 1,
      day_count: "ACT_365F", calendar: "WEEKENDS_ONLY" }, { value: "2.85" }),
  },
  {
    id: "x2", name: "Thirty-year long bond", note: "4.25% semi-annual to 2054",
    form: extra({ coupon_pct: "4.25", issue_date: "2024-05-15", maturity_date: "2054-05-15" }, { value: "4.6" }),
  },
  {
    id: "x3", name: "Premium quarterly", note: "9% quarterly quoted at 112.4 clean",
    form: extra({ coupon_pct: "9", issue_date: "2023-08-01", maturity_date: "2033-08-01", frequency: 4,
      business_day_convention: "MODIFIED_FOLLOWING" }, { quote_type: "CLEAN_PRICE", value: "112.4" }),
  },
];
