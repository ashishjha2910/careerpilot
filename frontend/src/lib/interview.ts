/** Pure helpers for the interview module (unit-tested in lib/interview.test.ts). */
import type { Difficulty, MockType, PracticeSession, SelfRating, SessionKind, SessionStatus, TopicAnalysis, TopicStatus } from "@/services/interviewTypes";

type BadgeVariant = "default" | "secondary" | "outline" | "success" | "warning" | "destructive";

export const DIFFICULTIES: Difficulty[] = ["beginner", "intermediate", "advanced"];
export const DIFFICULTY_LABEL: Record<Difficulty, string> = { beginner: "Beginner", intermediate: "Intermediate", advanced: "Advanced" };

export const KIND_LABEL: Record<SessionKind, string> = {
  flashcards: "Flashcards", quiz: "Quiz", assessment: "Timed assessment", mock_interview: "Mock interview",
};

export const MOCK_TYPES: MockType[] = ["technical", "behavioural", "system_design", "networking_infrastructure", "security_operations", "cloud_devops"];
export const MOCK_LABEL: Record<MockType, string> = {
  technical: "Technical (software engineering)", behavioural: "Behavioural", system_design: "System design",
  networking_infrastructure: "Networking & infrastructure", security_operations: "Security operations", cloud_devops: "Cloud & DevOps",
};

export const STATUS_LABEL: Record<SessionStatus, string> = { in_progress: "In progress", submitted: "Finished", expired: "Time ran out", abandoned: "Abandoned" };
export const STATUS_VARIANT: Record<SessionStatus, BadgeVariant> = { in_progress: "default", submitted: "success", expired: "warning", abandoned: "outline" };

export const RATING_LABEL: Record<SelfRating, string> = { known: "Got it", partial: "Partly", needs_practice: "Needs practice" };

export const TOPIC_STATUS_LABEL: Record<TopicStatus, string> = {
  weak: "Weak", needs_revision: "Needs revision", developing: "Developing", insufficient_data: "Not enough data", strong: "Strong",
};
export const TOPIC_STATUS_VARIANT: Record<TopicStatus, BadgeVariant> = {
  weak: "destructive", needs_revision: "warning", developing: "secondary", insufficient_data: "outline", strong: "success",
};

export const DEFAULT_COUNTS: Record<SessionKind, number> = { flashcards: 20, quiz: 10, assessment: 15, mock_interview: 5 };

/** "mm:ss", or "h:mm:ss" past an hour. Negative values show as 0:00. */
export function formatClock(totalSeconds: number): string {
  const s = Math.max(0, Math.floor(totalSeconds));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = String(s % 60).padStart(2, "0");
  return h > 0 ? `${h}:${String(m).padStart(2, "0")}:${sec}` : `${m}:${sec}`;
}

/**
 * Remaining seconds for a timed session, using the server's clock as the reference.
 * `offsetMs` = server time minus local time, measured when the session was fetched, so a wrong local
 * clock doesn't change the countdown. The server still enforces the real deadline.
 */
export function remainingSeconds(deadlineIso: string | null, offsetMs: number, nowMs: number = Date.now()): number | null {
  if (!deadlineIso) return null;
  return Math.max(0, Math.floor((Date.parse(deadlineIso) - (nowMs + offsetMs)) / 1000));
}

export function clockOffsetMs(serverNowIso: string, localNowMs: number = Date.now()): number {
  return Date.parse(serverNowIso) - localNowMs;
}

export function percentLabel(p: number | null | undefined): string {
  return p === null || p === undefined ? "—" : `${Math.round(p)}%`;
}

export function scoreVariant(p: number | null): BadgeVariant {
  if (p === null) return "outline";
  if (p >= 80) return "success";
  if (p >= 60) return "warning";
  return "destructive";
}

/** Index of the first question still needing action, so a refreshed session resumes where you left off. */
export function resumeIndex(s: Pick<PracticeSession, "kind" | "questions">): number {
  const idx = s.questions.findIndex((q) => {
    if (s.kind === "quiz" || s.kind === "assessment") return q.selected_choice === null;
    if (s.kind === "flashcards") return q.self_rating === null;
    return q.revealed_at === null || q.self_rating === null; // mock interview
  });
  return idx === -1 ? Math.max(0, s.questions.length - 1) : idx;
}

export interface SetupState {
  kind: SessionKind;
  mockType: MockType | "";
  category: string;
  topic: string;
  difficulty: Difficulty | "";
  count: number;
  minutes: number;
  pool: "all" | "bookmarked" | "needs_practice" | "unattempted";
}

export function validateSetup(s: SetupState): Record<string, string> {
  const e: Record<string, string> = {};
  if (!Number.isInteger(s.count) || s.count < 1 || s.count > 50) e.count = "Choose between 1 and 50 questions.";
  if (s.kind === "assessment" && (!Number.isInteger(s.minutes) || s.minutes < 1 || s.minutes > 180)) e.minutes = "Choose a time limit from 1 to 180 minutes.";
  if (s.kind === "mock_interview" && !s.mockType) e.mockType = "Choose an interview type.";
  return e;
}

export function setupToRequest(s: SetupState) {
  return {
    kind: s.kind,
    mock_type: s.kind === "mock_interview" && s.mockType ? s.mockType : null,
    categories: s.category ? [s.category] : [],
    topics: s.topic ? [s.topic] : [],
    difficulty: s.difficulty || null,
    question_count: s.count,
    time_limit_minutes: s.kind === "assessment" ? s.minutes : null,
    pool: s.pool,
  };
}

export interface SkillAssessment {
  attempted: number;
  correct: number;
  accuracy: number;
  status: TopicStatus;
  topics: string[];
}

/**
 * Combine per-topic quiz results into per-skill results (topics map to a skill through the catalogue).
 * The status uses the server's accuracy thresholds (overall accuracy only): fewer than `minAttempts` graded answers
 * is never judged. Display only; nothing here changes a skill level.
 */
export function assessmentBySkill(topics: TopicAnalysis[], minAttempts = 5): Map<string, SkillAssessment> {
  const out = new Map<string, SkillAssessment>();
  for (const t of topics) {
    if (!t.skill || t.attempted === 0) continue;
    const cur = out.get(t.skill.id) ?? { attempted: 0, correct: 0, accuracy: 0, status: "insufficient_data" as TopicStatus, topics: [] };
    cur.attempted += t.attempted;
    cur.correct += t.correct;
    cur.topics.push(t.topic);
    out.set(t.skill.id, cur);
  }
  for (const a of out.values()) {
    const acc = (100 * a.correct) / a.attempted;
    a.accuracy = Math.round(acc);
    a.status = a.attempted < minAttempts ? "insufficient_data" : acc < 60 ? "weak" : acc < 75 ? "needs_revision" : acc >= 80 ? "strong" : "developing";
  }
  return out;
}
