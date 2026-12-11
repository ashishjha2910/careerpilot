// Mirrors app/schemas/portfolio.py (Step 5: Projects & Certifications).

export type ProjectStatus = "planning" | "in_progress" | "completed" | "archived";
export type ProjectCategory = "personal" | "academic" | "professional" | "open_source" | "freelance" | "hackathon" | "other";
export type CertStatus = "active" | "expiring_soon" | "expired" | "no_expiry";

export interface SkillRef {
  id: string;
  name: string;
}

export interface Project {
  id: string;
  name: string;
  role: string | null;
  description: string | null;
  problem_statement: string | null;
  solution: string | null;
  category: ProjectCategory;
  status: ProjectStatus;
  technologies: string[];
  skills: SkillRef[];
  start_date: string | null;
  completion_date: string | null;
  repository_url: string | null;
  demo_url: string | null;
  documentation_url: string | null;
  is_featured: boolean;
  outcomes: string[];
  achievements: string[];
  created_at: string;
  updated_at: string;
}

export interface ProjectInput {
  name: string;
  role: string | null;
  description: string | null;
  problem_statement: string | null;
  solution: string | null;
  category: ProjectCategory;
  status: ProjectStatus;
  technologies: string[];
  skills: string[];
  start_date: string | null;
  completion_date: string | null;
  repository_url: string | null;
  demo_url: string | null;
  documentation_url: string | null;
  is_featured: boolean;
  outcomes: string[];
  achievements: string[];
}

export interface Certification {
  id: string;
  name: string;
  issuer: string | null;
  credential_id: string | null;
  issue_date: string | null;
  expiry_date: string | null;
  credential_url: string | null;
  skills: SkillRef[];
  is_verified: boolean;
  verified_at: string | null;
  verification_note: string | null;
  status: CertStatus;
  days_until_expiry: number | null;
  created_at: string;
  updated_at: string;
}

export interface CertificationInput {
  name: string;
  issuer: string | null;
  credential_id: string | null;
  issue_date: string | null;
  expiry_date: string | null;
  credential_url: string | null;
  skills: string[];
  is_verified: boolean;
  verification_note: string | null;
}

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface ProjectFilters {
  q?: string;
  status?: ProjectStatus;
  category?: ProjectCategory;
  featured?: boolean;
  sort?: "featured" | "recent" | "name" | "start_date" | "completion_date";
  limit?: number;
  offset?: number;
}

export interface CertificationFilters {
  q?: string;
  status?: CertStatus;
  verified?: boolean;
  sort?: "recent" | "name" | "issue_date" | "expiry_date";
  limit?: number;
  offset?: number;
}

export interface PortfolioSummary {
  projects: { total: number; planning: number; in_progress: number; completed: number; archived: number; featured: number };
  certifications: { total: number; valid: number; expiring_soon: number; expired: number; verified: number; unverified: number };
  expiring_soon_days: number;
}
