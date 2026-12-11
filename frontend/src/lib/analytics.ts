/** Date-range helpers for the Analytics page. Dates are local calendar days (YYYY-MM-DD). */

export type Preset = 7 | 30 | 90 | 365;
export const PRESETS: Preset[] = [7, 30, 90, 365];
export const MAX_RANGE_DAYS = 366;

export function isoDay(d: Date): string {
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

export function presetRange(days: Preset, today: Date = new Date()): { from: string; to: string } {
  const start = new Date(today);
  start.setDate(start.getDate() - (days - 1));
  return { from: isoDay(start), to: isoDay(today) };
}

export function rangeError(from: string, to: string): string | null {
  if (!from || !to) return "Choose both dates.";
  const a = new Date(`${from}T00:00:00`), b = new Date(`${to}T00:00:00`);
  if (Number.isNaN(a.getTime()) || Number.isNaN(b.getTime())) return "Enter valid dates.";
  if (a > b) return "The start date must be on or before the end date.";
  if (Math.round((b.getTime() - a.getTime()) / 86_400_000) + 1 > MAX_RANGE_DAYS) return `Choose at most ${MAX_RANGE_DAYS} days.`;
  return null;
}

export function formatMinutes(total: number): string {
  if (total < 60) return `${total} min`;
  const h = Math.floor(total / 60), m = total % 60;
  return m ? `${h} h ${m} min` : `${h} h`;
}
