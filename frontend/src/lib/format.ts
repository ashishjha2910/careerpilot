/** Formatting helpers. The backend sends decimals as strings and timestamps as ISO 8601. */

export function toNumber(value: string | number | null | undefined): number | null {
  if (value === null || value === undefined || value === "") return null;
  const n = typeof value === "number" ? value : Number(value);
  return Number.isFinite(n) ? n : null;
}

const RTF = new Intl.RelativeTimeFormat(undefined, { numeric: "auto" });
const UNITS: [Intl.RelativeTimeFormatUnit, number][] = [
  ["year", 31_536_000],
  ["month", 2_592_000],
  ["week", 604_800],
  ["day", 86_400],
  ["hour", 3_600],
  ["minute", 60],
];

export function timeAgo(iso: string | null | undefined, now: Date = new Date()): string {
  if (!iso) return "—";
  const then = new Date(iso);
  if (Number.isNaN(then.getTime())) return "—";
  const seconds = Math.round((then.getTime() - now.getTime()) / 1000);
  for (const [unit, size] of UNITS) {
    if (Math.abs(seconds) >= size) return RTF.format(Math.round(seconds / size), unit);
  }
  return "just now";
}

export function formatDate(iso: string | null | undefined, opts: Intl.DateTimeFormatOptions = { day: "numeric", month: "short", year: "numeric" }) {
  if (!iso) return "—";
  // Plain dates (YYYY-MM-DD) are calendar dates, not instants: format them without a timezone shift.
  const d = /^\d{4}-\d{2}-\d{2}$/.test(iso) ? new Date(`${iso}T00:00:00`) : new Date(iso);
  return Number.isNaN(d.getTime()) ? "—" : d.toLocaleDateString(undefined, opts);
}

export function formatMonthYear(iso: string | null | undefined) {
  return formatDate(iso, { month: "short", year: "numeric" });
}

export function dateRange(start: string | null | undefined, end: string | null | undefined, current = false) {
  if (!start && !end) return "";
  return `${start ? formatMonthYear(start) : "?"} – ${current ? "Present" : end ? formatMonthYear(end) : "?"}`;
}

export function formatMoney(value: string | number | null | undefined, currency = "INR") {
  const n = toNumber(value);
  if (n === null) return "—";
  try {
    return new Intl.NumberFormat(currency === "INR" ? "en-IN" : undefined, { style: "currency", currency, maximumFractionDigits: 0 }).format(n);
  } catch {
    return `${currency} ${n.toLocaleString()}`;
  }
}

export function humanize(value: string): string {
  const s = value.replace(/_/g, " ");
  return s.charAt(0).toUpperCase() + s.slice(1);
}

export type ScoreBand = "strong" | "review" | "possible" | "low";

export function scoreBand(score: number, thresholds = { strong: 85, review: 70, possible: 50 }): ScoreBand {
  if (score >= thresholds.strong) return "strong";
  if (score >= thresholds.review) return "review";
  if (score >= thresholds.possible) return "possible";
  return "low";
}

export const SCORE_BAND_LABEL: Record<ScoreBand, string> = {
  strong: "Strong match",
  review: "Worth reviewing",
  possible: "Possible opportunity",
  low: "Low priority",
};
