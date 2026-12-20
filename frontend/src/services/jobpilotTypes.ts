/** Types for JobPilot (Step 7). Mirrors backend/app/schemas/jobpilot.py. */

export type Recommendation = "strong_match" | "worth_reviewing" | "possible" | "low_priority";
export type JobStatus =
  | "discovered" | "analyzing" | "recommended" | "saved" | "resume_ready" | "awaiting_approval" | "applied" | "interview"
  | "rejected" | "on_hold" | "offer_received" | "withdrawn";
export type TriageStatus = "discovered" | "saved" | "on_hold";
export type TrackerStatus = "interview" | "offer_received" | "rejected" | "on_hold" | "withdrawn";
export type SkillLevel = "verified" | "practical_exposure" | "learning";

export interface MatchSkill { name: string; requirement: "mandatory" | "preferred"; level: SkillLevel | null }

export interface Match {
  overall: number;
  skills: number;
  experience: number;
  location: number;
  eligibility: number;
  recommendation: Recommendation;
  hard_eligibility_passed: boolean;
  matched: MatchSkill[];
  missing: MatchSkill[];
  reasons: string[];
  weights: Record<string, number>;
  computed_at: string;
}

export interface JobListItem {
  id: string;
  title: string;
  company_name: string;
  location: string | null;
  is_remote: boolean;
  source: string;
  source_name: string;
  status: JobStatus;
  score: number | null;
  recommendation: Recommendation | null;
  salary_text: string | null;
  has_description: boolean;
  discovered_at: string;
  posted_at: string | null;
  application_id: string | null;
  is_sample: boolean;
}

export interface JobPage { items: JobListItem[]; total: number; limit: number; offset: number }

export interface JobDetail extends JobListItem {
  canonical_url: string | null;
  application_url: string | null;
  description_text: string | null;
  description_status: string;
  experience_text: string | null;
  experience_min_years: number | null;
  experience_max_years: number | null;
  work_mode: string | null;
  degree_required: boolean | null;
  skills: { name: string; requirement: "mandatory" | "preferred"; profile_level: SkillLevel | null }[];
  match: Match | null;
  resumes: { id: string; title: string; version: number; created_at: string }[];
}

export interface JobFilters {
  q?: string;
  status?: string;
  source?: string;
  recommendation?: Recommendation | "";
  min_score?: number;
  remote?: boolean;
  include_closed?: boolean;
  sort?: "score" | "newest" | "company";
  limit?: number;
  offset?: number;
}

export interface ImportInput {
  mode: "text" | "url";
  url?: string | null;
  title?: string | null;
  company_name?: string | null;
  location?: string | null;
  description?: string | null;
}

export interface ImportResult { job_id: string; created: boolean; duplicate_of: string | null; message: string }

export interface ResumeSkill { name: string; level: SkillLevel }
export interface ResumeExperience {
  company: string; title: string; location: string | null; employment_type: string | null; start: string | null; end: string | null;
  bullets: string[]; summary: string | null;
}
export interface ResumeProject { name: string; description: string | null; technologies: string[]; bullets: string[]; url: string | null }
export interface ResumeContent {
  header: { name?: string; email?: string | null; phone?: string | null; location?: string | null; headline?: string | null };
  summary: string;
  skills: ResumeSkill[];
  experience: ResumeExperience[];
  projects: ResumeProject[];
  certifications: { name: string; issuer: string | null; issued: string | null; expires: string | null }[];
  education: { institution: string; degree: string; field: string | null; start: string | null; end: string | null; grade: string | null }[];
  target: { job_id: string; title: string; company: string } | null;
  provenance: string;
  edited?: boolean;
}

export type AtsStatus = "in_resume" | "on_profile_not_shown" | "learning_only" | "not_on_profile";
export interface AtsReport {
  coverage: number | null;
  keywords: { name: string; requirement: string; status: AtsStatus; level: SkillLevel | null }[];
  advice: string[];
  note: string;
}

export interface ResumeListItem {
  id: string; title: string; version: number; job_id: string | null; job_title: string | null; company_name: string | null;
  ats_coverage: number | null; has_docx: boolean; has_pdf: boolean; created_at: string; updated_at: string;
}
export interface Resume extends ResumeListItem { content: ResumeContent; ats: AtsReport | null }

export interface ResumeEdit {
  title?: string;
  summary?: string;
  skills?: string[];
  experience_bullets?: Record<number, string[]>;
  project_order?: string[];
}

export interface ApplicationEvent {
  id: string; event_type: string; from_status: string | null; to_status: string | null; note: string | null;
  scheduled_for: string | null; occurred_at: string;
}

export interface Application {
  id: string; job_id: string; job_title: string; company_name: string; location: string | null; application_url: string | null;
  status: JobStatus; score: number | null; resume_id: string | null; resume_title: string | null; approved_at: string | null;
  applied_at: string | null; next_follow_up_at: string | null; notes: string | null; created_at: string; updated_at: string;
  events: ApplicationEvent[];
}

export type BoardCard =
  | ({ kind: "application" } & Application)
  | { kind: "job"; id: string; job_id: string; job_title: string; company_name: string; location: string | null; status: JobStatus; score: number | null };

export interface Board { columns: { key: string; title: string; items: BoardCard[] }[] }

export interface GmailSync {
  id: string;
  status: "running" | "success" | "partial" | "failed";
  messages_scanned: number; jobs_found: number; jobs_created: number; duplicates_skipped: number;
  error_message: string | null; started_at: string; finished_at: string | null;
}

export interface GmailStatus {
  configured: boolean; connected: boolean; email_address: string | null; status: string | null; last_synced_at: string | null;
  last_error: string | null; history: GmailSync[]; ai_configured: boolean;
}
