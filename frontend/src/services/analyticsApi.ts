import { api } from "./api";

export interface LabelCount { label: string; count: number }
export interface Analytics {
  from: string;
  to: string;
  days: number;
  note: string;
  learning: {
    study_minutes: number; study_sessions: number; tasks_completed: number; active_days: number; consistency_pct: number;
    avg_hours_per_week: number; interview_sessions: number; interview_avg_score: number | null; projects_completed: number;
    daily: { date: string; minutes: number; tasks: number }[];
  };
  jobs: {
    discovered: number; prepared: number; applied: number; interviews: number; offers: number; rejections: number;
    interview_rate_pct: number | null; avg_match_score: number | null;
    by_source: LabelCount[]; match_bands: LabelCount[]; funnel: LabelCount[];
    daily: { date: string; discovered: number; applied: number }[];
  };
}

export const analyticsApi = {
  get: (from?: string, to?: string) => api<Analytics>("/analytics", { query: { from, to } }),
};
