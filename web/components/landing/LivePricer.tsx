"use client";

// The landing page's app frame: the bond list beside the open bond, priced by the real engine
// (/api/price) on every pick and every move of the yield slider. It wears the kit's `window`
// classes but carries no data-ui attribute, so the kit's scripts never animate or rewrite it.

import { useEffect, useMemo, useRef, useState } from "react";
import { MotionConfig, motion } from "motion/react";
import { price } from "@/lib/api";
import { plain, rateToPercent, shiftPoint } from "@/lib/decimal";
import type { EngineError, FormState, PriceResponse } from "@/lib/types";
import { CopyValue, Value } from "../motion";
import { LANDING_BONDS } from "./bonds";

const BP_RANGE = 300;          // the slider runs +/- 300bp around the quoted yield
const YIELD_MIN_BP = -1000;    // the engine's market range: -10% ... 100%
const YIELD_MAX_BP = 10000;

type State =
  | { kind: "loading" }
  | { kind: "ok"; data: PriceResponse }
  | { kind: "error"; error: EngineError };

/** "0.056925254577" -> 569 (bp, rounded half-even is not needed for a slider position). */
function rateToBp(rate: string): number {
  return Math.round(Number(rate) * 10000);
}

function pct(rate: string, places = 4): string {
  const p = rateToPercent(rate) ?? rate;
  const [i, f = ""] = p.split(".");
  return `${i}.${(f + "0".repeat(places)).slice(0, places)}%`;
}

function trim(text: string, places: number): string {
  const [i, f = ""] = plain(text).split(".");
  return places ? `${i}.${(f + "0".repeat(places)).slice(0, places)}` : i;
}

export default function LivePricer() {
  const [picked, setPicked] = useState(0);
  const [bp, setBp] = useState<number | null>(null);    // null: the bond's own quote
  const [state, setState] = useState<State>({ kind: "loading" });
  const [anchorBp, setAnchorBp] = useState<number | null>(null);
  const abort = useRef<AbortController | null>(null);

  const form: FormState = useMemo(() => {
    const base = LANDING_BONDS[picked].form;
    if (bp === null) return base;
    return { ...base, quote_type: "YIELD", value: shiftPoint(String(bp), -2) ?? "0" };
  }, [picked, bp]);

  useEffect(() => {
    abort.current?.abort();
    const ctrl = new AbortController();
    abort.current = ctrl;
    const timer = setTimeout(() => {
      price(form, ctrl.signal)
        .then((outcome) => {
          if (ctrl.signal.aborted) return;
          if (outcome.ok) {
            setState({ kind: "ok", data: outcome.data });
            if (bp === null) setAnchorBp(rateToBp(outcome.data.result.ytm));
          } else setState({ kind: "error", error: outcome.error });
        })
        .catch(() => {});
    }, bp === null ? 0 : 120);
    return () => { clearTimeout(timer); ctrl.abort(); };
  }, [form, bp]);

  const pick = (i: number) => {
    setPicked(i);
    setBp(null);
    setAnchorBp(null);
  };

  const bond = LANDING_BONDS[picked];
  const lo = anchorBp === null ? 0 : Math.max(YIELD_MIN_BP, anchorBp - BP_RANGE);
  const hi = anchorBp === null ? 0 : Math.min(YIELD_MAX_BP, anchorBp + BP_RANGE);
  const r = state.kind === "ok" ? state.data.result : null;

  return (
    <MotionConfig reducedMotion="user">
    <div className="ui app fill" aria-label="bondengine pricing a bond live">
      <div className="app__pane app__pane--list">
        <div className="ui ui-panel ui-win">
          <div className="ui-win__bar">
            <span className="ui-dots" aria-hidden="true"><i></i><i></i><i></i></span>
            <span className="ui-win__crumb">bondengine <i>/</i> <b>Bonds</b></span>
            <span className="ui-spacer"></span>
            <span className="ui-meta">{LANDING_BONDS.length} term sheets</span>
          </div>
          <div className="ui-win__body lp-body">
            <div className="ui-win__main">
                            <ul className="ui-win__rows lp-rows">
                {LANDING_BONDS.map((b, i) => (
                  <li key={b.id} className={`ui-win__row lp-row${i === picked ? " is-picked" : ""}`}>
                    <button type="button" onClick={() => pick(i)} aria-pressed={i === picked}>
                      {i === picked && (
                        // the picked-row highlight slides to the new row: it shows where the open bond came from
                        <motion.span layoutId="lp-pick" className="lp-row__pick" aria-hidden="true"
                          transition={{ type: "spring", duration: 0.35, bounce: 0 }} />
                      )}
                      <span className="ui-win__who">{b.name}</span>
                      <span className="ui-win__sub">{b.note}</span>
                      <span className={`ui-win__st${i === picked ? " is-you" : ""}`}>
                        {b.form.quote_type === "YIELD" ? `${b.form.value}%` : b.form.value}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      </div>

      <div className="app__pane app__pane--open lp-open">
        <div className="lp-head">
          <div>
            <p className="lp-title">{bond.name}</p>
            <p className="lp-sub">{bond.note} · settles {bond.form.settlement_date}</p>
          </div>
          <p className="lp-status" role="status" aria-live="polite">
            {state.kind === "loading" && "Pricing"}
            {state.kind === "ok" && `Priced in ${state.data.engine_ms.toFixed(2)} ms`}
            {state.kind === "error" && state.error.code}
          </p>
        </div>

        {state.kind === "error" ? (
          <p className="lp-error">{state.error.message}</p>
        ) : (
          <div className={`lp-tiles${state.kind === "loading" ? " is-busy" : ""}`}>
            {([
              ["Clean price", r?.clean_price, (t: string) => trim(t, 10)],
              ["Dirty price", r?.dirty_price, (t: string) => trim(t, 10)],
              ["Yield", r?.ytm, (t: string) => pct(t, 6)],
              ["Modified duration", r?.modified_duration, (t: string) => trim(t, 6)],
              ["Convexity", r?.convexity, (t: string) => trim(t, 6)],
              ["DV01 per 100", r?.dv01, (t: string) => trim(t, 8)],
            ] as const).map(([label, exact, show]) => (
              <CopyValue key={label} label={label} text={exact ? show(exact) : ""} className="lp-tile">
                {/* a new bond swaps each figure with a short slide; while the slider drags they follow the hand */}
                <span className="lp-tile__val">{exact ? <Value text={show(exact)} still={bp !== null} /> : "…"}</span>
              </CopyValue>
            ))}
          </div>
        )}

        <div className="lp-slider">
          <label htmlFor="lp-yield">Move the yield</label>
          <input id="lp-yield" type="range" min={lo} max={hi} step={1}
            value={bp ?? anchorBp ?? 0} disabled={anchorBp === null}
            onChange={(e) => setBp(Number(e.target.value))} />
          <output htmlFor="lp-yield">{bp === null ? "as quoted" : `${shiftPoint(String(bp), -2)}%`}</output>
        </div>

        {state.kind === "ok" && <Curve data={state.data} />}
      </div>
    </div>
    </MotionConfig>
  );
}

/** Clean price across yield, from the engine's own curve points; the dot is the priced yield. */
function Curve({ data }: { data: PriceResponse }) {
  const W = 640, H = 150, P = 6;
  const pts = data.curve.map((p) => [Number(p.yield), Number(p.clean)] as const);
  const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
  const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const sx = (x: number) => P + ((x - x0) / (x1 - x0 || 1)) * (W - 2 * P);
  const sy = (y: number) => H - P - ((y - y0) / (y1 - y0 || 1)) * (H - 2 * P);
  const d = pts.map(([x, y], i) => `${i ? "L" : "M"}${sx(x).toFixed(1)},${sy(y).toFixed(1)}`).join("");
  const ytm = Number(data.result.ytm), clean = Number(data.result.clean_price);
  return (
    <div className="lp-curve">
      <div className="lp-curve__label">
        <span>Clean price against yield</span>
        <span>{pct(data.curve[0].yield, 2)} to {pct(data.curve[data.curve.length - 1].yield, 2)}</span>
      </div>
      <div className="lp-curve__plot">
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img"
        aria-label={`Clean price falls from ${trim(data.curve[0].clean, 2)} to ${trim(data.curve[data.curve.length - 1].clean, 2)} as the yield rises`}>
        <path d={d} fill="none" stroke="currentColor" strokeWidth="2" vectorEffect="non-scaling-stroke" />
      </svg>
      <span className="lp-curve__dot" style={{ left: `${(sx(ytm) / W) * 100}%`, top: `${(sy(clean) / H) * 100}%` }} />
      </div>
    </div>
  );
}
