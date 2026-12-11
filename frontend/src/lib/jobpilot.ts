import type { AtsStatus, ImportInput, JobStatus, Recommendation, SkillLevel } from "@/services/jobpilotTypes";
import { isSafeUrl, type FieldErrors } from "./portfolio";

type BadgeVariant = "default" | "secondary" | "success" | "warning" | "destructive" | "outline";

export const RECOMMENDATION_LABEL: Record<Recommendation, string> = {
  strong_match: "Strong match", worth_reviewing: "Worth reviewing", possible: "Possible", low_priority: "Low priority",
};
export const RECOMMENDATION_VARIANT: Record<Recommendation, BadgeVariant> = {
  strong_match: "success", worth_reviewing: "default", possible: "warning", low_priority: "outline",
};

export const JOB_STATUS_LABEL: Record<JobStatus, string> = {
  discovered: "New", analyzing: "Analysing", recommended: "Recommended", saved: "Saved", resume_ready: "Resume ready",
  awaiting_approval: "Awaiting approval", applied: "Applied", interview: "Interview", rejected: "Rejected", on_hold: "On hold",
  offer_received: "Offer", withdrawn: "Withdrawn",
};
export const JOB_STATUS_VARIANT: Record<JobStatus, BadgeVariant> = {
  discovered: "outline", analyzing: "outline", recommended: "default", saved: "secondary", resume_ready: "secondary",
  awaiting_approval: "warning", applied: "default", interview: "success", rejected: "destructive", on_hold: "outline",
  offer_received: "success", withdrawn: "outline",
};

export const LEVEL_SHORT: Record<SkillLevel, string> = { verified: "Verified", practical_exposure: "Practical", learning: "Learning" };

export const ATS_LABEL: Record<AtsStatus, string> = {
  in_resume: "In resume", on_profile_not_shown: "On profile, not shown", learning_only: "Learning only", not_on_profile: "Not on profile",
};
export const ATS_VARIANT: Record<AtsStatus, BadgeVariant> = {
  in_resume: "success", on_profile_not_shown: "warning", learning_only: "secondary", not_on_profile: "outline",
};

export const SOURCE_OPTIONS: { value: string; label: string }[] = [
  { value: "linkedin", label: "LinkedIn" }, { value: "naukri", label: "Naukri" }, { value: "indeed", label: "Indeed" },
  { value: "foundit", label: "Foundit" }, { value: "company_portal", label: "Career pages" }, { value: "manual", label: "Manual" },
];

/** Hosts whose job pages need a login: the backend refuses them, so the form says so up front. */
const PORTAL_HOSTS = ["linkedin.com", "naukri.com", "indeed.com", "foundit.in"];

export function isPortalUrl(value: string): boolean {
  try {
    const host = new URL(value).hostname.toLowerCase();
    return PORTAL_HOSTS.some((h) => host === h || host.endsWith(`.${h}`));
  } catch {
    return false;
  }
}

export function validateImport(f: ImportInput): FieldErrors {
  const e: FieldErrors = {};
  if (f.mode === "url") {
    const url = (f.url ?? "").trim();
    if (!url) e.url = "Enter the job page URL.";
    else if (!isSafeUrl(url)) e.url = "Use an http(s) link.";
    else if (isPortalUrl(url)) e.url = "Portal pages need a login. Paste the description instead, or let Gmail sync pick it up.";
  } else {
    if (!(f.title ?? "").trim()) e.title = "Required.";
    if (!(f.company_name ?? "").trim()) e.company_name = "Required.";
    if ((f.description ?? "").trim().length < 50) e.description = "Paste the job description (at least 50 characters).";
    const url = (f.url ?? "").trim();
    if (url && !isSafeUrl(url)) e.url = "Use an http(s) link.";
  }
  return e;
}

export function importToRequest(f: ImportInput): ImportInput {
  const t = (v: string | null | undefined) => (v ?? "").trim() || null;
  return f.mode === "url"
    ? { mode: "url", url: t(f.url) }
    : { mode: "text", url: t(f.url), title: t(f.title), company_name: t(f.company_name), location: t(f.location), description: (f.description ?? "").trim() };
}

/** Columns that a card can be moved to from the tracker, given its application status. */
export function nextActions(status: JobStatus, approved: boolean): ("approve" | "applied" | "interview" | "offer_received" | "rejected" | "on_hold" | "withdrawn")[] {
  if (status === "awaiting_approval") return approved ? ["applied", "on_hold", "withdrawn"] : ["approve", "on_hold", "withdrawn"];
  if (status === "saved") return ["withdrawn"];
  if (status === "applied") return ["interview", "rejected", "on_hold", "withdrawn"];
  if (status === "interview") return ["offer_received", "rejected", "on_hold", "withdrawn"];
  if (status === "offer_received") return ["withdrawn"];
  if (status === "on_hold") return ["interview", "rejected", "withdrawn"];
  return [];
}

/** <input type="datetime-local"> value (local time) -> ISO string with the browser's offset. */
export function localInputToIso(value: string): string | null {
  if (!value) return null;
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? null : d.toISOString();
}

export function moveItem<T>(items: T[], index: number, delta: -1 | 1): T[] {
  const j = index + delta;
  if (j < 0 || j >= items.length) return items;
  const next = items.slice();
  [next[index], next[j]] = [next[j], next[index]];
  return next;
}
