import { percentToRate } from "./decimal";
import type { BatchLimits, BatchResponse, Conventions, EngineError, FormState, PriceResponse } from "./types";

export type Outcome =
  | { ok: true; data: PriceResponse; roundTripMs: number }
  | { ok: false; error: EngineError; status: number };

/** Everything is sent as strings; the rate conversion is exact text arithmetic. */
export function toRequest(form: FormState) {
  const { coupon_pct, ...bond } = form.bond;
  return {
    bond: {
      ...bond,
      coupon_rate: percentToRate(coupon_pct) ?? coupon_pct,
      first_coupon_date: bond.first_coupon_date || null,
    },
    settlement_date: form.settlement_date,
    quote_type: form.quote_type,
    value: form.quote_type === "YIELD" ? (percentToRate(form.value) ?? form.value) : form.value,
    elasticity: form.elasticity,
  };
}

export async function price(form: FormState, signal: AbortSignal): Promise<Outcome> {
  const started = performance.now();
  let response: Response;
  try {
    response = await fetch("/api/price", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(toRequest(form)),
      signal,
    });
  } catch (err) {
    if ((err as Error).name === "AbortError") throw err;
    return {
      ok: false,
      status: 0,
      error: { type: "NetworkError", code: "API_UNREACHABLE", message: "The pricing API did not answer. Locally, `npm run dev` starts it." },
    };
  }
  const body = await response.json().catch(() => null);
  if (!response.ok || !body || body.error) {
    return {
      ok: false,
      status: response.status,
      error: body?.error ?? { type: "HttpError", code: `HTTP_${response.status}`, message: response.statusText },
    };
  }
  return { ok: true, data: body as PriceResponse, roundTripMs: performance.now() - started };
}

export async function conventions(): Promise<Conventions | null> {
  try {
    const r = await fetch("/api/price");
    return r.ok ? ((await r.json()) as Conventions) : null;
  } catch {
    return null;
  }
}

/** The upload limits as the API states them (GET /api/batch); null if the API is down. */
export async function batchLimits(): Promise<BatchLimits | null> {
  try {
    const r = await fetch("/api/batch");
    return r.ok ? ((await r.json()) as BatchLimits) : null;
  } catch {
    return null;
  }
}

export type BatchOutcome =
  | { ok: true; data: BatchResponse; roundTripMs: number }
  | { ok: false; error: EngineError; status: number };

/** Send both files' text, unchanged, to the engine's batch path. */
export async function priceBatch(bondsCsv: string, quotesCsv: string, elasticity: string,
  signal?: AbortSignal): Promise<BatchOutcome> {
  const started = performance.now();
  let response: Response;
  try {
    response = await fetch("/api/batch", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ bonds_csv: bondsCsv, quotes_csv: quotesCsv, elasticity }),
      signal,
    });
  } catch (err) {
    if ((err as Error).name === "AbortError") throw err;
    return { ok: false, status: 0, error: { type: "NetworkError", code: "API_UNREACHABLE",
      message: "The pricing API did not answer. Locally, `npm run dev` starts it." } };
  }
  const body = await response.json().catch(() => null);
  if (!response.ok || !body || body.error) {
    return { ok: false, status: response.status,
      error: body?.error ?? { type: "HttpError", code: `HTTP_${response.status}`,
        message: response.status === 413
          ? "The request is over the hosting limit of 4.5 MB. Use the command line for this file."
          : response.statusText } };
  }
  return { ok: true, data: body as BatchResponse, roundTripMs: performance.now() - started };
}
