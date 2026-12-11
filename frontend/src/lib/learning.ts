/** Display helpers for the learning modules (pure; unit-tested). */
import type { Cost, CurrentLevel, LinkStatus, Severity, TaskStatus, TaskType } from "@/services/learningTypes";
import { formatDate } from "./format";

export const LEVEL_LABEL: Record<CurrentLevel, string> = {
  none: "Not in profile",
  learning: "Learning",
  practical_exposure: "Practical exposure",
  verified: "Verified",
};

export const LEVEL_ORDER: Record<CurrentLevel, number> = { none: 0, learning: 1, practical_exposure: 2, verified: 3 };

export const SEVERITY_LABEL: Record<Severity, string> = { met: "Met", low: "Low gap", medium: "Medium gap", high: "High gap" };
export const SEVERITY_VARIANT: Record<Severity, "success" | "secondary" | "warning" | "destructive"> = {
  met: "success", low: "secondary", medium: "warning", high: "destructive",
};

export const TASK_TYPE_LABEL: Record<TaskType, string> = {
  learn: "Learn", read: "Read", watch: "Watch", practice: "Practice", exercise: "Exercise", project: "Project", assessment: "Assessment", milestone: "Milestone",
};

export const TASK_STATUS_LABEL: Record<TaskStatus, string> = {
  todo: "To do", in_progress: "In progress", completed: "Completed", skipped: "Skipped", deferred: "Deferred",
};

export const WEEKDAYS = [
  { n: 1, short: "Mon" }, { n: 2, short: "Tue" }, { n: 3, short: "Wed" }, { n: 4, short: "Thu" },
  { n: 5, short: "Fri" }, { n: 6, short: "Sat" }, { n: 7, short: "Sun" },
];

export function minutesLabel(minutes: number): string {
  if (!Number.isFinite(minutes) || minutes <= 0) return "0m";
  const h = Math.floor(minutes / 60);
  const m = Math.round(minutes % 60);
  if (!h) return `${m}m`;
  return m ? `${h}h ${m}m` : `${h}h`;
}

/** Only say "Free" when someone actually verified it; otherwise be explicit about the uncertainty. */
export function costLabel(cost: Cost, verifiedAt: string | null): { label: string; verified: boolean } {
  if (cost === "unknown") return { label: "Cost not checked", verified: false };
  const base = { free: "Free", free_tier: "Free tier", paid: "Paid" }[cost];
  if (!verifiedAt) return { label: `${base} (unverified)`, verified: false };
  return { label: `${base} · checked ${formatDate(verifiedAt, { day: "numeric", month: "short", year: "numeric" })}`, verified: true };
}

export const LINK_STATUS_LABEL: Record<LinkStatus, string> = {
  unchecked: "Link not checked", ok: "Link OK", redirected: "Link redirects", broken: "Link broken", blocked: "Link blocked (unsafe)",
};

/** Move an id one step up or down inside a list; returns a new order or null if it can't move. */
export function moveId(ids: string[], id: string, delta: -1 | 1): string[] | null {
  const i = ids.indexOf(id);
  const j = i + delta;
  if (i < 0 || j < 0 || j >= ids.length) return null;
  const next = [...ids];
  [next[i], next[j]] = [next[j], next[i]];
  return next;
}

export function studyDaysLabel(days: number[]): string {
  const sorted = [...days].sort();
  if (sorted.join() === "1,2,3,4,5") return "Weekdays";
  if (sorted.length === 7) return "Every day";
  if (sorted.join() === "6,7") return "Weekends";
  return sorted.map((d) => WEEKDAYS[d - 1]?.short ?? "?").join(", ");
}
