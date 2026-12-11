/** Interview Preparation (Step 6) API types. Mirrors backend/app/schemas/interview.py. */

export type Difficulty = "beginner" | "intermediate" | "advanced";
export type QuestionType = "conceptual" | "practical" | "scenario" | "behavioural" | "multiple_choice";
export type SessionKind = "flashcards" | "quiz" | "assessment" | "mock_interview";
export type SessionStatus = "in_progress" | "submitted" | "expired" | "abandoned";
export type MockType = "technical" | "behavioural" | "system_design" | "networking_infrastructure" | "security_operations" | "cloud_devops";
export type SelfRating = "known" | "partial" | "needs_practice";
export type Pool = "all" | "bookmarked" | "needs_practice" | "unattempted";
export type TopicStatus = "weak" | "needs_revision" | "developing" | "insufficient_data" | "strong";

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface SkillRef {
  id: string;
  name: string;
}

export interface QuestionListItem {
  id: string;
  category: string;
  topic: string;
  difficulty: Difficulty;
  question_type: QuestionType;
  question: string;
  tags: string[];
  has_choices: boolean;
  has_reference: boolean;
  bookmarked: boolean;
  attempts: number;
  last_practiced_at: string | null;
  last_self_rating: SelfRating | null;
  created_at: string;
}

export interface QuestionDetail extends QuestionListItem {
  expected_answer: string;
  explanation: string | null;
  example: string | null;
  follow_ups: string[];
  reference_url: string | null;
  reference_checked_on: string | null;
  skill: SkillRef | null;
  graded_attempts: number;
  graded_correct: number;
}

export type QuestionSort = "recommended" | "difficulty" | "difficulty_desc" | "recent";

export interface QuestionFilters {
  q?: string;
  category?: string;
  topic?: string;
  difficulty?: Difficulty;
  question_type?: QuestionType;
  has_choices?: boolean;
  bookmarked?: boolean;
  attempted?: boolean;
  sort?: QuestionSort;
  limit?: number;
  offset?: number;
}

export interface TopicCount {
  topic: string;
  questions: number;
  multiple_choice: number;
}

export interface CategoryTopics {
  category: string;
  questions: number;
  multiple_choice: number;
  topics: TopicCount[];
}

export interface TopicsOut {
  categories: CategoryTopics[];
  total_questions: number;
  total_multiple_choice: number;
}

export interface SessionCreate {
  kind: SessionKind;
  mock_type?: MockType | null;
  categories?: string[];
  topics?: string[];
  difficulty?: Difficulty | null;
  question_count?: number | null;
  time_limit_minutes?: number | null;
  pool?: Pool;
}

export interface AnswerIn {
  question_id: string;
  choice?: number | null;
  answer_text?: string | null;
  self_rating?: SelfRating | null;
}

export interface Attempt {
  question_id: string;
  position: number;
  category: string;
  topic: string;
  difficulty: Difficulty;
  question_type: QuestionType;
  question: string;
  choices: string[] | null;
  selected_choice: number | null;
  answer_text: string | null;
  self_rating: SelfRating | null;
  answered_at: string | null;
  revealed_at: string | null;
  expected_answer: string | null;
  explanation: string | null;
  example: string | null;
  follow_ups: string[] | null;
  reference_url: string | null;
  reference_checked_on: string | null;
  correct_choice: number | null;
  is_correct: boolean | null;
}

export interface TopicResult {
  category: string;
  topic: string;
  total: number;
  correct: number | null;
  needs_practice: number;
}

export interface SessionSummary {
  answered: number;
  unanswered: number;
  rating_counts: Partial<Record<SelfRating, number>>;
  by_topic: TopicResult[];
  topics_to_practise: string[];
}

export interface PracticeSession {
  id: string;
  kind: SessionKind;
  mock_type: MockType | null;
  status: SessionStatus;
  difficulty: Difficulty | null;
  filters: { categories?: string[]; topics?: string[]; pool?: Pool; requested_count?: number };
  question_count: number;
  time_limit_seconds: number | null;
  started_at: string;
  deadline_at: string | null;
  finished_at: string | null;
  server_now: string;
  remaining_seconds: number | null;
  score_correct: number | null;
  score_total: number | null;
  percentage: number | null;
  answered: number;
  questions: Attempt[];
  summary: SessionSummary | null;
}

export interface SessionListItem {
  id: string;
  kind: SessionKind;
  mock_type: MockType | null;
  status: SessionStatus;
  difficulty: Difficulty | null;
  question_count: number;
  answered: number;
  time_limit_seconds: number | null;
  started_at: string;
  deadline_at: string | null;
  finished_at: string | null;
  score_correct: number | null;
  score_total: number | null;
  percentage: number | null;
  topics: string[];
}

export interface SessionFilters {
  kind?: SessionKind;
  status?: SessionStatus;
  limit?: number;
  offset?: number;
}

export interface AttemptHistoryItem {
  session_id: string;
  session_kind: SessionKind;
  question_id: string;
  question: string;
  category: string;
  topic: string;
  difficulty: Difficulty;
  is_correct: boolean | null;
  self_rating: SelfRating | null;
  answered: boolean;
  practiced_at: string;
}

export interface AttemptFilters {
  kind?: SessionKind;
  category?: string;
  topic?: string;
  result?: "correct" | "incorrect" | "needs_practice";
  limit?: number;
  offset?: number;
}

export interface TaskSuggestion {
  id: string;
  title: string;
  path_id: string;
  path_title: string;
  status: string;
}

export interface ResourceSuggestion {
  id: string;
  title: string;
  url: string;
}

export interface TopicAnalysis {
  category: string;
  topic: string;
  attempted: number;
  correct: number;
  incorrect: number;
  accuracy: number | null;
  recent_attempted: number;
  recent_accuracy: number | null;
  last_practiced_at: string | null;
  status: TopicStatus;
  reason: string;
  flashcards_needs_practice: number;
  mock_needs_practice: number;
  skill: SkillRef | null;
  roadmap_tasks: TaskSuggestion[];
  resources: ResourceSuggestion[];
}

export interface Analytics {
  totals: {
    sessions_completed: number;
    sessions_by_kind: Partial<Record<SessionKind, number>>;
    graded_answers: number;
    correct_answers: number;
    accuracy: number | null;
    flashcards_reviewed: number;
    flashcards_known: number;
    mock_questions_answered: number;
    questions_practised: number;
    catalogue_questions: number;
    practice_days_last_30: number;
  };
  topics: TopicAnalysis[];
  untested_topics: string[];
  trend: { session_id: string; kind: SessionKind; finished_at: string; percentage: number | null }[];
  thresholds: { min_attempts: number; recent_window: number; weak_below: number; revise_below: number; strong_from: number };
  active_sessions: SessionListItem[];
}
