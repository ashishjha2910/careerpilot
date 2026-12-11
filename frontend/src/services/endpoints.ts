import { api } from "./api";
import type {
  ActivityItem,
  DashboardSummary,
  Health,
  IntegrationsResponse,
  Profile,
  ProfileSkill,
  ProfileSkillInput,
  ProfileUpdate,
  SearchHit,
  SectionKey,
  SetupStatus,
  SkillOption,
  User,
} from "./types";

export const authApi = {
  setupStatus: () => api<SetupStatus>("/auth/setup-status"),
  me: () => api<User>("/auth/me"),
  login: (email: string, password: string) => api<User>("/auth/login", { method: "POST", body: { email, password } }),
  register: (full_name: string, email: string, password: string) =>
    api<User>("/auth/register", { method: "POST", body: { full_name, email, password } }),
  logout: () => api<void>("/auth/logout", { method: "POST" }),
};

export const systemApi = {
  health: () => api<Health>("/health"),
  integrations: () => api<IntegrationsResponse>("/integrations/status"),
  search: (q: string, signal?: AbortSignal) => api<{ query: string; results: SearchHit[] }>("/search", { query: { q }, signal }),
  activity: (limit = 20) => api<ActivityItem[]>("/activity", { query: { limit } }),
  loadSampleData: () => api<{ jobs_created: number }>("/dev/sample-data", { method: "POST" }),
  clearSampleData: () => api<{ jobs_removed: number }>("/dev/sample-data", { method: "DELETE" }),
};

export const dashboardApi = {
  summary: () => api<DashboardSummary>("/dashboard/summary"),
};

export const profileApi = {
  get: () => api<Profile>("/profile"),
  update: (body: ProfileUpdate) => api<Profile>("/profile", { method: "PUT", body }),
  createItem: <T>(section: SectionKey, body: Record<string, unknown>) => api<T>(`/profile/${section}`, { method: "POST", body }),
  updateItem: <T>(section: SectionKey, id: string, body: Record<string, unknown>) =>
    api<T>(`/profile/${section}/${id}`, { method: "PUT", body }),
  deleteItem: (section: SectionKey, id: string) => api<void>(`/profile/${section}/${id}`, { method: "DELETE" }),
  addSkill: (body: ProfileSkillInput) => api<ProfileSkill>("/profile/skills", { method: "POST", body }),
  updateSkill: (id: string, body: ProfileSkillInput) => api<ProfileSkill>(`/profile/skills/${id}`, { method: "PUT", body }),
  deleteSkill: (id: string) => api<void>(`/profile/skills/${id}`, { method: "DELETE" }),
  searchSkills: (q: string) => api<SkillOption[]>("/skills", { query: { q, limit: 10 } }),
};
