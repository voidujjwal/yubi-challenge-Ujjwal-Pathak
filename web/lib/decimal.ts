// Decimal strings stay strings. The engine computes in 34-digit Decimal, and a JS number
// (binary float) would change the digits the user typed (0.1 is not 0.1 in binary). The
// percent <-> rate conversion is therefore done by moving the decimal point in the text.

const DECIMAL = /^\s*([+-]?)(\d*)(?:\.(\d*))?\s*$/;

export function isDecimal(text: string): boolean {
  const m = DECIMAL.exec(text);
  return !!m && (m[2] + (m[3] ?? "")).length > 0;
}

/** Move the decimal point `places` to the right (negative: left). "6.13", -2 -> "0.0613". */
export function shiftPoint(text: string, places: number): string | null {
  const m = DECIMAL.exec(text);
  if (!m) return null;
  const [, sign, int = "", frac = ""] = m;
  let digits = int + frac;
  if (!digits) return null;
  let point = int.length + places;
  if (point < 0) {
    digits = "0".repeat(-point) + digits;
    point = 0;
  }
  if (point > digits.length) digits += "0".repeat(point - digits.length);
  const whole = digits.slice(0, point).replace(/^0+(?=\d)/, "") || "0";
  const rest = digits.slice(point);
  const out = rest ? `${whole}.${rest}` : whole;
  return (sign === "-" && /[1-9]/.test(out) ? "-" : "") + out;
}

export const percentToRate = (pct: string) => shiftPoint(pct, -2);
export const rateToPercent = (rate: string) => shiftPoint(rate, 2);

/** Plain notation for display: "0E-10" -> "0.0000000000", "1.5E+3" -> "1500". Same value,
 *  same digits; only Python's scientific form is spelled out. */
export function plain(text: string): string {
  const m = /^([+-]?[\d.]+)[eE]([+-]?\d+)$/.exec(text.trim());
  return m ? (shiftPoint(m[1], Number(m[2])) ?? text) : text;
}
