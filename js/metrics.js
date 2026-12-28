// Pure calculations used by the dashboard. Kept separate so they can be tested.

/** Percentage change from a to b, or null if a is 0. */
export function pctChange(a, b) {
  return a ? ((b - a) / a) * 100 : null;
}

/**
 * First month (0 = the month of the first order) in which cumulative gross
 * profit per customer covers the cost of acquiring them. null if never within the curve.
 */
export function paybackMonth(ltvCurve, cac, marginPct) {
  const m = marginPct / 100;
  for (let i = 0; i < ltvCurve.length; i++) {
    if (ltvCurve[i] * m >= cac) return i;
  }
  return null;
}

/** Most you can pay to acquire a customer and still break even within `months`. */
export function maxCac(ltvCurve, marginPct, months) {
  const i = Math.min(months, ltvCurve.length - 1);
  return ltvCurve[i] * (marginPct / 100);
}

/** Sum of a numeric field over rows whose month is within [from, to] (YYYY-MM strings). */
export function sumBetween(rows, field, from, to) {
  return rows
    .filter((r) => r.month >= from && r.month <= to)
    .reduce((s, r) => s + r[field], 0);
}

export function formatBRL(v, { compact = false } = {}) {
  if (compact) {
    if (Math.abs(v) >= 1e6) return `R$${(v / 1e6).toFixed(2)}m`;
    if (Math.abs(v) >= 1e3) return `R$${(v / 1e3).toFixed(0)}k`;
  }
  return `R$${Math.round(v).toLocaleString("en-GB")}`;
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export function monthLabel(ym, withYear = true) {
  const [y, m] = ym.split("-");
  return withYear ? `${MONTHS[+m - 1]} ${y}` : MONTHS[+m - 1];
}
