import type { FormState } from "@/lib/types";

const base: FormState = {
  bond: {
    face: "1000000", coupon_pct: "5", issue_date: "2020-06-15", maturity_date: "2030-06-15",
    frequency: 2, day_count: "ACT_ACT_ISMA", business_day_convention: "FOLLOWING", calendar: "SAMPLE",
    end_of_month: false, first_coupon_date: "", coupon_rule: "ACCRUAL_FRACTION",
  },
  settlement_date: "2025-09-01",
  quote_type: "YIELD",
  value: "6.13",
  elasticity: "-1.5",
};

export const PRESETS: { name: string; note: string; form: FormState }[] = [
  { name: "10y semi-annual", note: "5% ACT/ACT ISMA, priced from a yield", form: base },
  {
    name: "Clean-price quote", note: "solve the yield from 97.125",
    form: { ...base, quote_type: "CLEAN_PRICE", value: "97.125" },
  },
  {
    name: "Zero coupon", note: "30/360 annual, 10 years",
    form: {
      ...base,
      bond: { ...base.bond, coupon_pct: "0", issue_date: "2025-03-31", maturity_date: "2035-03-31",
        frequency: 1, day_count: "THIRTY_360_US", calendar: "WEEKENDS_ONLY" },
      value: "4.2",
    },
  },
  {
    name: "Monthly, short stub", note: "ACT/360, month-end, first coupon 29 Feb 2024",
    form: {
      ...base,
      bond: { ...base.bond, coupon_pct: "6.75", issue_date: "2024-01-10", maturity_date: "2029-02-28",
        frequency: 12, day_count: "ACT_360", business_day_convention: "MODIFIED_FOLLOWING",
        end_of_month: true, first_coupon_date: "2024-02-29" },
      value: "7.1",
    },
  },
  {
    name: "Negative yield", note: "0.25% annual at -0.5%",
    form: {
      ...base,
      bond: { ...base.bond, coupon_pct: "0.25", issue_date: "2021-02-15", maturity_date: "2031-02-15",
        frequency: 1, calendar: "WEEKENDS_ONLY" },
      value: "-0.5",
    },
  },
  {
    name: "Distressed", note: "8% quarterly quoted at 62.5 clean",
    form: {
      ...base,
      bond: { ...base.bond, coupon_pct: "8", issue_date: "2022-03-15", maturity_date: "2032-03-15", frequency: 4 },
      quote_type: "CLEAN_PRICE", value: "62.5",
    },
  },
];

export const DEFAULT_FORM = base;
