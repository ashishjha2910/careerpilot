// Mirrors the backend response schemas (app/schemas). Decimals arrive as strings.

export interface User {
  id: string;
  email: string;
  full_name: string;
  created_at: string;
  last_login_at: string | null;
}

export interface SetupStatus {
  registration_open: boolean;
  has_users: boolean;
}

export interface Health {
  status: "ok" | "degraded";
  app: string;
  version: string;
  environment: "development" | "test" | "production";
  time: string;
  database: { status: "ok" | "error"; latency_ms: number | null; detail: string | null };
  migration_revision: string | null;
}

export type EmploymentType = "full_time" | "part_time" | "internship" | "contract" | "freelance";
export type WorkMode = "onsite" | "hybrid" | "remote";
export type Proficiency = "verified" | "practical_exposure" | "learning";

export interface EmploymentPreferences {
  employment_types: EmploymentType[];
  work_modes: WorkMode[];
  notice_period_days: number | null;
  willing_to_relocate: boolean | null;
  open_to_work: boolean;
}

export interface Education {
  id: string;
  institution: string;
  degree: string;
  field_of_study: string | null;
  start_date: string | null;
  end_date: string | null;
  grade: string | null;
  description: string | null;
  sort_order: number;
}

export interface Experience {
  id: string;
  company: string;
  title: string;
  employment_type: EmploymentType;
  location: string | null;
  start_date: string;
  end_date: string | null;
  is_current: boolean;
  description: string | null;
  highlights: string[];
  sort_order: number;
}

export interface Project {
  id: string;
  name: string;
  role: string | null;
  description: string | null;
  url: string | null;
  technologies: string[];
  highlights: string[];
  start_date: string | null;
  end_date: string | null;
  sort_order: number;
}

export interface Certification {
  id: string;
  name: string;
  issuer: string | null;
  issue_date: string | null;
  expiry_date: string | null;
  credential_id: string | null;
  credential_url: string | null;
  sort_order: number;
}

export interface Achievement {
  id: string;
  title: string;
  description: string | null;
  achieved_on: string | null;
  sort_order: number;
}

export interface ProfileSkill {
  id: string;
  skill_id: string;
  skill_name: string;
  category: string | null;
  proficiency: Proficiency;
  years_experience: string | null;
  evidence: string | null;
}

export interface Profile {
  id: string;
  full_name: string;
  email: string | null;
  phone: string | null;
  location: string | null;
  headline: string | null;
  summary: string | null;
  preferred_job_titles: string[];
  preferred_locations: string[];
  preferred_industries: string[];
  expected_salary_min: string | null;
  expected_salary_max: string | null;
  salary_currency: string;
  employment_preferences: EmploymentPreferences;
  master_resume_path: string | null;
  is_sample: boolean;
  updated_at: string;
  education: Education[];
  experience: Experience[];
  projects: Project[];
  certifications: Certification[];
  achievements: Achievement[];
  skills: ProfileSkill[];
  completeness: number;
}

export type SectionKey = "education" | "experience" | "projects" | "certifications" | "achievements";

export interface ProfileUpdate {
  full_name: string;
  email: string | null;
  phone: string | null;
  location: string | null;
  headline: string | null;
  summary: string | null;
  preferred_job_titles: string[];
  preferred_locations: string[];
  preferred_industries: string[];
  expected_salary_min: number | null;
  expected_salary_max: number | null;
  salary_currency: string;
  employment_preferences: EmploymentPreferences;
}

export interface ProfileSkillInput {
  skill_name: string;
  category: string | null;
  proficiency: Proficiency;
  years_experience: number | null;
  evidence: string | null;
}

export interface SkillOption {
  id: string;
  name: string;
  category: string | null;
}

// Dashboard
export interface DashboardStats {
  total_jobs: number;
  new_jobs_today: number;
  strong_matches: number;
  awaiting_review: number;
  resumes_generated: number;
  applications_submitted: number;
  interviews_scheduled: number;
}

export interface RecentJob {
  id: string;
  title: string;
  company_name: string;
  location: string | null;
  source: string;
  discovered_at: string;
  status: string;
  overall_score: number | null;
  recommendation: string | null;
  is_sample: boolean;
}

export interface PendingApproval {
  application_id: string;
  job_id: string;
  title: string;
  company_name: string;
  overall_score: number | null;
  created_at: string;
}

export interface RecentResume {
  id: string;
  title: string;
  kind: "resume" | "cover_letter";
  version: number;
  job_title: string | null;
  company_name: string | null;
  created_at: string;
}

export interface GmailStatus {
  state: "not_configured" | "not_connected" | "connected" | "error";
  email_address: string | null;
  last_synced_at: string | null;
  last_sync_status: string | null;
  last_sync_jobs_created: number | null;
  message: string;
}

export interface DashboardSummary {
  stats: DashboardStats;
  discovery_trend: { date: string; count: number }[];
  match_distribution: { label: string; count: number }[];
  status_distribution: { label: string; count: number }[];
  weekly_applications: { week_start: string; count: number }[];
  recent_jobs: RecentJob[];
  recommended_jobs: RecentJob[];
  pending_approvals: PendingApproval[];
  recent_resumes: RecentResume[];
  gmail: GmailStatus;
  has_sample_data: boolean;
  generated_at: string;
}

export type IntegrationState = "connected" | "not_connected" | "not_configured" | "planned" | "available" | "needs_gmail" | "error";

export interface IntegrationStatus {
  key: string;
  name: string;
  kind: string;
  state: IntegrationState;
  detail: string;
  phase: number | null;
}

export interface IntegrationsResponse {
  integrations: IntegrationStatus[];
  llm: IntegrationStatus;
}

export interface SearchHit {
  type: "job" | "skill" | "page" | "goal" | "roadmap" | "resource" | "project" | "certification" | "interview_question";
  id: string;
  title: string;
  subtitle: string | null;
  url: string;
}

export interface ActivityItem {
  id: string;
  action: string;
  title: string;
  entity_type: string | null;
  created_at: string;
}
