export type QuoteType = "YIELD" | "CLEAN_PRICE";

export interface BondInput {
  face: string;
  coupon_pct: string; // the form takes percent; the API gets a rate
  issue_date: string;
  maturity_date: string;
  frequency: number;
  day_count: string;
  business_day_convention: string;
  calendar: string;
  end_of_month: boolean;
  first_coupon_date: string;
  coupon_rule: string;
}

export interface FormState {
  bond: BondInput;
  settlement_date: string;
  quote_type: QuoteType;
  value: string; // yield in percent, or clean price per 100
  elasticity: string;
}

export interface PricingResult {
  ytm: string;
  clean_price: string;
  dirty_price: string;
  accrued_interest: string;
  accrued_amount: string;
  macaulay_duration: string;
  modified_duration: string;
  convexity: string;
  dv01: string;
  dv01_position: string;
  qty_change_pct_per_bp: string;
  linear_valid_bp: string | null;
  solver_iterations: number;
}

export interface CashFlowRow {
  accrual_start: string;
  accrual_end: string;
  payment_date: string;
  is_stub: boolean;
  coupon: string;
  principal: string;
  amount: string;
  remaining: boolean;
  t: string | null;
  pv: string | null;
}

export interface CurvePoint {
  yield: string;
  clean: string;
  dirty: string;
  duration_approx: string;
  convexity_approx: string;
  duration_error: string;
  convexity_error: string;
}

export interface PriceResponse {
  result: PricingResult;
  bond: Record<string, string | number | boolean | null>;
  settlement_date: string;
  quote_type: QuoteType;
  elasticity: string;
  cash_flows: CashFlowRow[];
  curve: CurvePoint[];
  engine_ms: number;
}

export interface EngineError {
  type: string;
  code: string;
  message: string;
}

export interface Conventions {
  calendars: string[];
  day_counts: string[];
  business_day_conventions: string[];
  coupon_rules: string[];
  frequencies: number[];
}

/** POST /api/batch: the CLI's `price` command for two uploaded files. */
export interface BatchResponse {
  results_csv: string;          // byte for byte the file `bondengine price` writes
  rows: number;
  ok: number;
  rejected: { code: string; type: string; count: number }[];
  bonds: number;
  elasticity: string;
  engine_ms: number;
}

export interface BatchLimits {
  max_file_bytes: number;
  max_quotes: number;
  max_body_bytes: number;
  max_response_bytes: number;
}
