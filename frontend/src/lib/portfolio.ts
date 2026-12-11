/** Pure helpers for Projects & Certifications (unit-tested). Client checks mirror the API; the API stays authoritative. */
import type {
  CertStatus,
  Certification,
  CertificationInput,
  Project,
  ProjectCategory,
  ProjectInput,
  ProjectStatus,
} from "@/services/portfolioTypes";

export const PROJECT_STATUSES: ProjectStatus[] = ["planning", "in_progress", "completed", "archived"];
export const PROJECT_CATEGORIES: ProjectCategory[] = ["personal", "academic", "professional", "open_source", "freelance", "hackathon", "other"];

export const PROJECT_STATUS_LABEL: Record<ProjectStatus, string> = {
  planning: "Planning", in_progress: "In progress", completed: "Completed", archived: "Archived",
};
export const PROJECT_STATUS_VARIANT: Record<ProjectStatus, "secondary" | "default" | "success" | "outline"> = {
  planning: "secondary", in_progress: "default", completed: "success", archived: "outline",
};
export const CATEGORY_LABEL: Record<ProjectCategory, string> = {
  personal: "Personal", academic: "Academic", professional: "Professional", open_source: "Open source",
  freelance: "Freelance", hackathon: "Hackathon", other: "Other",
};
export const CERT_STATUS_LABEL: Record<CertStatus, string> = {
  active: "Active", expiring_soon: "Expiring soon", expired: "Expired", no_expiry: "No expiry",
};
export const CERT_STATUS_VARIANT: Record<CertStatus, "success" | "warning" | "destructive" | "secondary"> = {
  active: "success", expiring_soon: "warning", expired: "destructive", no_expiry: "secondary",
};

export type FieldErrors = Record<string, string>;

const SAFE_URL = /^https?:\/\/[^\s/$.?#].[^\s]*$/i;

export function isSafeUrl(value: string): boolean {
  return SAFE_URL.test(value.trim());
}

/** YYYY-MM-DD for "today" in the browser's timezone. */
export function todayIso(now: Date = new Date()): string {
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

export function emptyProject(): ProjectInput {
  return {
    name: "", role: null, description: null, problem_statement: null, solution: null, category: "personal", status: "planning",
    technologies: [], skills: [], start_date: null, completion_date: null, repository_url: null, demo_url: null,
    documentation_url: null, is_featured: false, outcomes: [], achievements: [],
  };
}

export function projectToInput(p: Project): ProjectInput {
  return {
    name: p.name, role: p.role, description: p.description, problem_statement: p.problem_statement, solution: p.solution,
    category: p.category, status: p.status, technologies: p.technologies, skills: p.skills.map((s) => s.name),
    start_date: p.start_date, completion_date: p.completion_date, repository_url: p.repository_url, demo_url: p.demo_url,
    documentation_url: p.documentation_url, is_featured: p.is_featured, outcomes: p.outcomes, achievements: p.achievements,
  };
}

export function validateProject(f: ProjectInput, today: string = todayIso()): FieldErrors {
  const e: FieldErrors = {};
  if (!f.name.trim()) e.name = "Project name is required.";
  else if (f.name.trim().length > 200) e.name = "Keep the name under 200 characters.";
  for (const key of ["repository_url", "demo_url", "documentation_url"] as const) {
    const v = f[key];
    if (v && !isSafeUrl(v)) e[key] = "Use a full http:// or https:// link.";
  }
  if (f.start_date && f.completion_date && f.completion_date < f.start_date) e.completion_date = "Completion date must be on or after the start date.";
  else if (f.status === "planning" && f.completion_date) e.completion_date = "A project still in planning can't have a completion date.";
  else if (f.completion_date && f.completion_date > today) e.completion_date = "Completion date can't be in the future.";
  if ((f.status === "in_progress" || f.status === "completed") && f.start_date && f.start_date > today) {
    e.start_date = "A project that has started can't have a start date in the future.";
  }
  return e;
}

export function emptyCertification(): CertificationInput {
  return { name: "", issuer: null, credential_id: null, issue_date: null, expiry_date: null, credential_url: null, skills: [], is_verified: false, verification_note: null };
}

export function certificationToInput(c: Certification): CertificationInput {
  return {
    name: c.name, issuer: c.issuer, credential_id: c.credential_id, issue_date: c.issue_date, expiry_date: c.expiry_date,
    credential_url: c.credential_url, skills: c.skills.map((s) => s.name), is_verified: c.is_verified, verification_note: c.verification_note,
  };
}

export function validateCertification(f: CertificationInput, today: string = todayIso()): FieldErrors {
  const e: FieldErrors = {};
  if (!f.name.trim()) e.name = "Certification name is required.";
  if (f.credential_url && !isSafeUrl(f.credential_url)) e.credential_url = "Use a full http:// or https:// link.";
  if (f.issue_date && f.issue_date > today) e.issue_date = "Issue date can't be in the future.";
  if (f.issue_date && f.expiry_date && f.expiry_date < f.issue_date) e.expiry_date = "Expiry date must be on or after the issue date.";
  return e;
}

export function expiryText(c: Pick<Certification, "status" | "days_until_expiry">): string {
  const d = c.days_until_expiry;
  if (c.status === "no_expiry" || d === null) return "Doesn't expire";
  if (d < 0) return `Expired ${Math.abs(d)} day${Math.abs(d) === 1 ? "" : "s"} ago`;
  if (d === 0) return "Expires today";
  return `Expires in ${d} day${d === 1 ? "" : "s"}`;
}

/** Map API field errors to form fields. The API strips "body."; nested paths ("technologies.0") map to their top-level field. */
export function apiFieldErrors(details: { field: string; message: string }[]): { fields: FieldErrors; general: string[] } {
  const fields: FieldErrors = {};
  const general: string[] = [];
  for (const d of details) {
    const msg = d.message.replace(/^Value error, /, "");
    const field = d.field.split(".")[0];
    if (field) fields[field] = fields[field] ?? msg;
    else general.push(msg);
  }
  return { fields, general };
}
