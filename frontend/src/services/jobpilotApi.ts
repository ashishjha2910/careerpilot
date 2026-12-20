import { api, buildUrl } from "./api";

/** How often, and for how long, the UI polls a background Gmail sync. */
export const SYNC_POLL_MS = 1500;
export const SYNC_POLL_LIMIT_MS = 15 * 60_000;

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));
import type {
  Application, Board, GmailStatus, GmailSync, ImportInput, ImportResult, JobDetail, JobFilters, JobPage, Resume, ResumeEdit,
  ResumeListItem, TrackerStatus, TriageStatus,
} from "./jobpilotTypes";

export const jobpilotApi = {
  listJobs: (f: JobFilters) => api<JobPage>("/jobs", { query: { ...f } }),
  getJob: (id: string) => api<JobDetail>(`/jobs/${id}`),
  importJob: (body: ImportInput) => api<ImportResult>("/jobs/import", { method: "POST", body }),
  triage: (id: string, status: TriageStatus) => api<JobDetail>(`/jobs/${id}/status`, { method: "PUT", body: { status } }),
  deleteJob: (id: string) => api<void>(`/jobs/${id}`, { method: "DELETE" }),
  rescore: () => api<{ rescored: number }>("/jobs/rescore", { method: "POST" }),

  gmail: () => api<GmailStatus>("/integrations/gmail"),
  gmailConnect: () => api<{ authorization_url: string }>("/integrations/gmail/connect", { method: "POST" }),
  gmailDisconnect: () => api<void>("/integrations/gmail/disconnect", { method: "POST" }),
  gmailStartSync: (days = 14) => api<GmailSync>("/integrations/gmail/sync", { method: "POST", body: { days } }),
  gmailSyncStatus: (id: string) => api<GmailSync>(`/integrations/gmail/syncs/${id}`),
  /** Start a sync (it runs on the server in the background) and resolve once it has finished. */
  gmailSync: async (days = 14, pollMs = SYNC_POLL_MS): Promise<GmailSync> => {
    let current = await jobpilotApi.gmailStartSync(days);
    const giveUpAt = Date.now() + SYNC_POLL_LIMIT_MS;
    while (current.status === "running" && Date.now() < giveUpAt) {
      await sleep(pollMs);
      current = await jobpilotApi.gmailSyncStatus(current.id);
    }
    return current;
  },

  listResumes: (jobId?: string) => api<ResumeListItem[]>("/resumes", { query: { job_id: jobId } }),
  getResume: (id: string) => api<Resume>(`/resumes/${id}`),
  createResume: (job_id: string | null, title?: string) => api<Resume>("/resumes", { method: "POST", body: { job_id, ...(title ? { title } : {}) } }),
  updateResume: (id: string, body: ResumeEdit) => api<Resume>(`/resumes/${id}`, { method: "PUT", body }),
  deleteResume: (id: string) => api<void>(`/resumes/${id}`, { method: "DELETE" }),
  downloadUrl: (id: string, format: "pdf" | "docx") => buildUrl(`/resumes/${id}/download`, { format }),
  aiSummary: (id: string) =>
    api<{ suggestion: string; provider: string; note: string }>(`/resumes/${id}/ai-summary`, { method: "POST", body: { consent_to_send: true } }),

  approvals: () => api<Application[]>("/applications/approvals"),
  board: () => api<Board>("/applications/board"),
  getApplication: (id: string) => api<Application>(`/applications/${id}`),
  prepare: (job_id: string, resume_id?: string | null) =>
    api<Application>("/applications", { method: "POST", body: { job_id, ...(resume_id ? { resume_id } : {}) } }),
  setResume: (id: string, resume_id: string) => api<Application>(`/applications/${id}/resume`, { method: "PUT", body: { resume_id } }),
  approve: (id: string) =>
    api<Application>(`/applications/${id}/approve`, { method: "POST", body: { resume_reviewed: true, details_checked: true } }),
  sendBack: (id: string, note?: string) => api<Application>(`/applications/${id}/send-back`, { method: "POST", body: { note: note || null } }),
  markApplied: (id: string, body: { applied_at?: string | null; applied_outside?: boolean; note?: string | null }) =>
    api<Application>(`/applications/${id}/applied`, { method: "POST", body }),
  setStatus: (id: string, status: TrackerStatus, note?: string) =>
    api<Application>(`/applications/${id}/status`, { method: "PUT", body: { status, note: note || null } }),
  addEvent: (id: string, body: { event_type: "note" | "interview_scheduled" | "follow_up_set"; note?: string | null; scheduled_for?: string | null }) =>
    api<Application>(`/applications/${id}/events`, { method: "POST", body }),
};
