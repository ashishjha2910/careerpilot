import { api } from "./api";
import type {
  CatalogItem,
  Goal,
  GoalComparison,
  GoalInput,
  GoalSkillInput,
  GoalTemplate,
  GapReport,
  LearningDashboard,
  LinkCheck,
  Resource,
  ResourceFilters,
  ResourceInput,
  ResourcePage,
  Roadmap,
  RoadmapAction,
  RoadmapCreateInput,
  RoadmapListItem,
  RoadmapPlan,
  RoadmapSettingsInput,
  RoadmapTemplate,
  StudySession,
  StudySessionInput,
  TaskInput,
  TaskStatus,
  Today,
} from "./learningTypes";

export const goalsApi = {
  list: () => api<Goal[]>("/career-goals"),
  templates: () => api<GoalTemplate[]>("/career-goals/templates"),
  compare: () => api<GoalComparison[]>("/career-goals/compare"),
  create: (body: GoalInput & { skills?: GoalSkillInput[]; make_primary?: boolean }) => api<Goal>("/career-goals", { method: "POST", body }),
  fromTemplate: (template_key: string, make_primary = false) =>
    api<Goal>("/career-goals/from-template", { method: "POST", body: { template_key, make_primary } }),
  update: (id: string, body: GoalInput) => api<Goal>(`/career-goals/${id}`, { method: "PUT", body }),
  replaceSkills: (id: string, skills: GoalSkillInput[]) => api<Goal>(`/career-goals/${id}/skills`, { method: "PUT", body: { skills } }),
  makePrimary: (id: string) => api<Goal>(`/career-goals/${id}/make-primary`, { method: "POST" }),
  remove: (id: string) => api<void>(`/career-goals/${id}`, { method: "DELETE" }),
};

export const roadmapsApi = {
  list: () => api<RoadmapListItem[]>("/roadmaps"),
  templates: () => api<RoadmapTemplate[]>("/roadmaps/templates"),
  get: (id: string) => api<Roadmap>(`/roadmaps/${id}`),
  create: (body: RoadmapCreateInput) => api<Roadmap>("/roadmaps", { method: "POST", body }),
  updateSettings: (id: string, body: RoadmapSettingsInput) => api<Roadmap>(`/roadmaps/${id}`, { method: "PUT", body }),
  action: (id: string, action: RoadmapAction) => api<Roadmap>(`/roadmaps/${id}/actions/${action}`, { method: "POST" }),
  remove: (id: string) => api<void>(`/roadmaps/${id}`, { method: "DELETE" }),
  plan: (id: string, days = 14) => api<RoadmapPlan>(`/roadmaps/${id}/plan`, { query: { days } }),
  reorder: (id: string, level: "phases" | "modules" | "tasks", parent_id: string, ordered_ids: string[]) =>
    api<Roadmap>(`/roadmaps/${id}/reorder`, { method: "POST", body: { level, parent_id, ordered_ids } }),
  addPhase: (id: string, body: { title: string; description?: string | null }) => api<Roadmap>(`/roadmaps/${id}/phases`, { method: "POST", body }),
  updatePhase: (phaseId: string, body: { title: string; description?: string | null }) => api<Roadmap>(`/roadmap-phases/${phaseId}`, { method: "PUT", body }),
  deletePhase: (phaseId: string) => api<Roadmap>(`/roadmap-phases/${phaseId}`, { method: "DELETE" }),
  addModule: (phaseId: string, body: { title: string; topic?: string | null; skill_name?: string | null }) =>
    api<Roadmap>(`/roadmap-phases/${phaseId}/modules`, { method: "POST", body }),
  updateModule: (moduleId: string, body: { title: string; topic?: string | null; skill_name?: string | null; description?: string | null }) =>
    api<Roadmap>(`/roadmap-modules/${moduleId}`, { method: "PUT", body }),
  deleteModule: (moduleId: string) => api<Roadmap>(`/roadmap-modules/${moduleId}`, { method: "DELETE" }),
  addTask: (moduleId: string, body: TaskInput) => api<Roadmap>(`/roadmap-modules/${moduleId}/tasks`, { method: "POST", body }),
  updateTask: (taskId: string, body: TaskInput) => api<Roadmap>(`/roadmap-tasks/${taskId}`, { method: "PUT", body }),
  deleteTask: (taskId: string) => api<Roadmap>(`/roadmap-tasks/${taskId}`, { method: "DELETE" }),
  setStatus: (taskId: string, status: TaskStatus, opts: { deferred_until?: string | null; force?: boolean } = {}) =>
    api<Roadmap>(`/roadmap-tasks/${taskId}/status`, { method: "POST", body: { status, ...opts } }),
  setNotes: (taskId: string, notes: string | null) => api<Roadmap>(`/roadmap-tasks/${taskId}/notes`, { method: "PUT", body: { notes } }),
  setPrerequisites: (taskId: string, prerequisite_ids: string[]) =>
    api<Roadmap>(`/roadmap-tasks/${taskId}/prerequisites`, { method: "PUT", body: { prerequisite_ids } }),
};

export const learningApi = {
  today: () => api<Today>("/learning/today"),
  dashboard: () => api<LearningDashboard>("/learning/dashboard"),
  sessions: () => api<StudySession[]>("/study-sessions", { query: { limit: 50 } }),
  logSession: (body: StudySessionInput) => api<StudySession>("/study-sessions", { method: "POST", body }),
  deleteSession: (id: string) => api<void>(`/study-sessions/${id}`, { method: "DELETE" }),
  gaps: (goal_id?: string) => api<GapReport>("/skill-gaps", { query: { goal_id } }),
};

export const resourcesApi = {
  list: (filters: ResourceFilters) => api<ResourcePage>("/resources", { query: { ...filters } }),
  catalog: () => api<CatalogItem[]>("/resources/catalog"),
  addFromCatalog: (key: string) => api<Resource>(`/resources/catalog/${encodeURIComponent(key)}`, { method: "POST" }),
  create: (body: ResourceInput) => api<Resource>("/resources", { method: "POST", body }),
  update: (id: string, body: ResourceInput) => api<Resource>(`/resources/${id}`, { method: "PUT", body }),
  patch: (id: string, body: { status?: string; bookmarked?: boolean; rating?: number; clear_rating?: boolean }) =>
    api<Resource>(`/resources/${id}`, { method: "PATCH", body }),
  checkLink: (id: string) => api<LinkCheck>(`/resources/${id}/check-link`, { method: "POST" }),
  remove: (id: string) => api<void>(`/resources/${id}`, { method: "DELETE" }),
};
