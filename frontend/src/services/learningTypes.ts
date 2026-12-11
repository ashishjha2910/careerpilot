// Mirrors app/schemas/careers.py and app/schemas/learning.py. Decimals arrive as strings.

export type Level = "learning" | "practical_exposure" | "verified";
export type CurrentLevel = Level | "none";
export type Importance = "required" | "optional";
export type GoalStatus = "exploring" | "active" | "paused" | "achieved" | "archived";
export type Severity = "met" | "low" | "medium" | "high";

export interface Coverage {
  required_total: number;
  required_met: number;
  percent: number;
  high_gaps: number;
}

export interface GoalSkill {
  id: string;
  skill_id: string;
  skill_name: string;
  category: string | null;
  importance: Importance;
  required_level: Level;
  current_level: CurrentLevel;
  gap: number;
  notes: string | null;
}

export interface Goal {
  id: string;
  title: string;
  description: string | null;
  priority: number;
  status: GoalStatus;
  is_primary: boolean;
  target_date: string | null;
  preferred_locations: string[];
  min_experience_years: string | null;
  experience_notes: string | null;
  certification_recommendations: string[];
  template_key: string | null;
  created_at: string;
  updated_at: string;
  skills: GoalSkill[];
  coverage: Coverage;
  roadmap_count: number;
}

export interface GoalInput {
  title: string;
  description: string | null;
  priority: number;
  status: GoalStatus;
  target_date: string | null;
  preferred_locations: string[];
  min_experience_years: number | null;
  experience_notes: string | null;
  certification_recommendations: string[];
}

export interface GoalSkillInput {
  skill_name: string;
  category?: string | null;
  importance: Importance;
  required_level: Level;
  notes?: string | null;
}

export interface GoalTemplate {
  key: string;
  title: string;
  description: string;
  min_experience_years: number;
  required: { skill: string; level: Level; category: string }[];
  optional: { skill: string; level: Level; category: string }[];
  certifications: string[];
  roadmap_template: string | null;
  already_added: boolean;
}

export interface GoalComparison {
  goal_id: string;
  title: string;
  priority: number;
  is_primary: boolean;
  coverage: Coverage;
  gaps_by_severity: Partial<Record<Severity, number>>;
  remaining_roadmap_hours: number | null;
  estimated_completion: string | null;
  skills: Record<string, Severity>;
}

// ---------------------------------------------------------------- roadmaps
export type PathStatus = "draft" | "active" | "paused" | "completed" | "archived";
export type TaskType = "learn" | "read" | "watch" | "practice" | "exercise" | "project" | "assessment" | "milestone";
export type TaskStatus = "todo" | "in_progress" | "completed" | "skipped" | "deferred";
export type RoadmapAction = "activate" | "pause" | "resume" | "complete" | "archive" | "reopen";

export interface Progress {
  percent: number;
  completed_minutes: number;
  total_minutes: number;
  tasks_total: number;
  tasks_completed: number;
  tasks_skipped: number;
}

export interface ResourceRef {
  id: string;
  title: string;
  url: string;
  resource_type: string;
  status: string;
}

export interface RoadmapTask {
  id: string;
  module_id: string;
  title: string;
  description: string | null;
  topic: string | null;
  task_type: TaskType;
  skill_id: string | null;
  skill_name: string | null;
  estimated_minutes: number;
  spent_minutes: number;
  status: TaskStatus;
  deferred_until: string | null;
  is_milestone: boolean;
  is_custom: boolean;
  notes: string | null;
  sort_order: number;
  started_at: string | null;
  completed_at: string | null;
  prerequisite_ids: string[];
  blocked_by: string[];
  resources: ResourceRef[];
  planned_start: string | null;
}

export interface RoadmapModule {
  id: string;
  phase_id: string;
  title: string;
  description: string | null;
  topic: string | null;
  skill_id: string | null;
  skill_name: string | null;
  sort_order: number;
  tasks: RoadmapTask[];
  progress: Progress;
}

export interface RoadmapPhase {
  id: string;
  title: string;
  description: string | null;
  sort_order: number;
  modules: RoadmapModule[];
  progress: Progress;
}

export interface PlanSummary {
  daily_capacity_minutes: number;
  remaining_minutes: number;
  estimated_completion: string | null;
  target_end_date: string | null;
  on_track: boolean | null;
  unschedulable_task_ids: string[];
  truncated: boolean;
  is_estimate: true;
}

export interface Roadmap {
  id: string;
  title: string;
  description: string | null;
  status: PathStatus;
  source: string;
  template_key: string | null;
  goal_id: string | null;
  goal_title: string | null;
  hours_per_week: string;
  study_days: number[];
  start_date: string | null;
  target_end_date: string | null;
  activated_at: string | null;
  paused_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
  phases: RoadmapPhase[];
  progress: Progress;
  spent_minutes: number;
  plan: PlanSummary;
}

export interface RoadmapListItem {
  id: string;
  title: string;
  status: PathStatus;
  source: string;
  goal_id: string | null;
  goal_title: string | null;
  hours_per_week: string;
  progress: Progress;
  spent_minutes: number;
  estimated_completion: string | null;
  updated_at: string;
}

export interface RoadmapTemplate {
  key: string;
  title: string;
  description: string;
  hours_per_week: number;
  phases: string[];
  task_count: number;
  estimated_hours: number;
}

export interface RoadmapCreateInput {
  mode: "template" | "from_goal" | "blank";
  template_key?: string;
  goal_id?: string;
  title?: string;
  hours_per_week?: number;
  study_days?: number[];
}

export interface RoadmapSettingsInput {
  title: string;
  description: string | null;
  hours_per_week: number;
  study_days: number[];
  start_date: string | null;
  target_end_date: string | null;
  goal_id: string | null;
}

export interface TaskInput {
  title: string;
  description: string | null;
  topic: string | null;
  task_type: TaskType;
  skill_name: string | null;
  estimated_minutes: number;
  is_milestone: boolean;
  notes: string | null;
  resource_ids: string[];
}

export interface PlannedItem {
  task_id: string;
  title: string;
  minutes: number;
  task_type: TaskType;
  status: TaskStatus;
  phase: string;
  module: string;
  roadmap_id: string;
  roadmap_title: string;
}

export interface RoadmapPlan {
  roadmap_id: string;
  status: PathStatus;
  summary: PlanSummary;
  days: { date: string; minutes: number; items: PlannedItem[] }[];
  weeks: { week_start: string; minutes: number; task_count: number }[];
  months: { month: string; minutes: number; milestones: string[] }[];
  milestones: { task_id: string; title: string; phase: string; estimated_date: string | null; status: TaskStatus }[];
}

export interface Today {
  date: string;
  planned: PlannedItem[];
  in_progress: PlannedItem[];
  minutes_logged_today: number;
  minutes_logged_this_week: number;
  streak_days: number;
  active_roadmaps: number;
}

export interface StudySession {
  id: string;
  task_id: string | null;
  task_title: string | null;
  path_id: string | null;
  resource_id: string | null;
  skill_id: string | null;
  started_at: string;
  duration_minutes: number;
  notes: string | null;
  source: string;
  is_sample: boolean;
}

export interface StudySessionInput {
  duration_minutes: number;
  started_at?: string;
  task_id?: string;
  resource_id?: string;
  notes?: string | null;
}

// ---------------------------------------------------------------- resources
export type ResourceType = "documentation" | "course" | "video" | "article" | "repository" | "lab" | "exercise" | "certification_prep" | "book" | "other";
export type Difficulty = "beginner" | "intermediate" | "advanced";
export type Cost = "free" | "free_tier" | "paid" | "unknown";
export type ResourceStatus = "not_started" | "in_progress" | "completed";
export type LinkStatus = "unchecked" | "ok" | "redirected" | "broken" | "blocked";

export interface Resource {
  id: string;
  title: string;
  url: string;
  description: string | null;
  provider: string | null;
  resource_type: ResourceType;
  difficulty: Difficulty | null;
  cost: Cost;
  cost_verified_at: string | null;
  cost_notes: string | null;
  estimated_minutes: number | null;
  topic: string | null;
  skill_id: string | null;
  skill_name: string | null;
  status: ResourceStatus;
  bookmarked: boolean;
  rating: number | null;
  notes: string | null;
  catalog_key: string | null;
  link_status: LinkStatus;
  link_http_status: number | null;
  link_checked_at: string | null;
  completed_at: string | null;
  is_sample: boolean;
  created_at: string;
  linked_task_count: number;
}

export interface ResourceInput {
  title: string;
  url: string;
  description: string | null;
  provider: string | null;
  resource_type: ResourceType;
  difficulty: Difficulty | null;
  cost: Cost;
  cost_verified: boolean;
  cost_notes: string | null;
  estimated_minutes: number | null;
  topic: string | null;
  skill_name: string | null;
  status: ResourceStatus;
  bookmarked: boolean;
  rating: number | null;
  notes: string | null;
  check_link: boolean;
}

export interface ResourceFilters {
  q?: string;
  skill_id?: string;
  goal_id?: string;
  difficulty?: Difficulty;
  resource_type?: ResourceType;
  free_only?: boolean;
  status?: ResourceStatus;
  bookmarked?: boolean;
  sort?: "recent" | "title" | "rating" | "status";
  limit?: number;
  offset?: number;
}

export interface ResourcePage {
  items: Resource[];
  total: number;
  limit: number;
  offset: number;
}

export interface CatalogItem {
  key: string;
  title: string;
  url: string;
  provider: string;
  resource_type: ResourceType;
  difficulty: Difficulty;
  cost: Cost;
  cost_notes: string;
  skill: string;
  topic: string;
  estimated_minutes: number | null;
  verified_on: string;
  resource_id: string | null;
}

export interface LinkCheck {
  status: LinkStatus;
  http_status: number | null;
  final_url: string;
  detail: string;
  checked_at: string;
}

// ---------------------------------------------------------------- gaps & dashboard
export interface GapRow {
  skill_id: string;
  skill_name: string;
  current_level: CurrentLevel;
  required_level: Level;
  importance: Importance;
  gap: number;
  severity: Severity;
  priority_score: number;
  demand_jobs: number;
  goals: string[];
  reasons: string[];
  resources: { id: string; title: string; url: string; status: string }[];
  open_tasks: { id: string; title: string; status: string; roadmap_id: string }[];
  completed_tasks: number;
}

export interface GapReport {
  goal_ids: string[];
  rows: GapRow[];
  coverage: Coverage;
  market_signals: { skill_id: string; skill_name: string; jobs: number; current_level: CurrentLevel }[];
  jobs_analyzed: number;
  notes: string[];
}

export interface LearningDashboard {
  today: Today;
  primary_goal: { id: string; title: string; target_date: string | null; coverage: Coverage } | null;
  roadmaps: Pick<RoadmapListItem, "id" | "title" | "status" | "progress" | "spent_minutes" | "estimated_completion" | "goal_title">[];
  upcoming_milestones: { task_id: string; title: string; phase: string; estimated_date: string; status: TaskStatus; roadmap_title: string; roadmap_id: string }[];
  top_gaps: Pick<GapRow, "skill_id" | "skill_name" | "current_level" | "required_level" | "severity" | "priority_score">[];
  recommended_resources: { id: string; title: string; url: string; status: string; skill_name: string }[];
  weekly_activity: { date: string; minutes: number }[];
  has_goals: boolean;
}
