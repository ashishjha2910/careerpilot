import { describe, expect, it } from "vitest";
import {
  assessmentBySkill, clockOffsetMs, formatClock, percentLabel, remainingSeconds, resumeIndex, scoreVariant, setupToRequest, validateSetup,
  type SetupState,
} from "./interview";
import type { Attempt, TopicAnalysis } from "@/services/interviewTypes";

const attempt = (over: Partial<Attempt>): Attempt => ({
  question_id: "q", position: 0, category: "C", topic: "T", difficulty: "beginner", question_type: "conceptual", question: "?",
  choices: null, selected_choice: null, answer_text: null, self_rating: null, answered_at: null, revealed_at: null, expected_answer: null,
  explanation: null, example: null, follow_ups: null, reference_url: null, reference_checked_on: null, correct_choice: null, is_correct: null, ...over,
});

describe("formatClock", () => {
  it("formats minutes and hours", () => {
    expect(formatClock(0)).toBe("0:00");
    expect(formatClock(65)).toBe("1:05");
    expect(formatClock(3725)).toBe("1:02:05");
    expect(formatClock(-4)).toBe("0:00");
  });
});

describe("server-clock countdown", () => {
  it("uses the server offset, not the local clock", () => {
    const local = Date.parse("2026-11-30T10:00:00Z");
    // the local clock is 2 minutes slow compared with the server
    const offset = clockOffsetMs("2026-11-30T10:02:00Z", local);
    expect(offset).toBe(120_000);
    expect(remainingSeconds("2026-11-30T10:12:00Z", offset, local)).toBe(600);
    expect(remainingSeconds("2026-11-30T10:01:00Z", offset, local)).toBe(0);
    expect(remainingSeconds(null, offset, local)).toBeNull();
  });
});

describe("resumeIndex", () => {
  it("resumes at the first question still needing action", () => {
    const qs = [attempt({ question_id: "a", selected_choice: 1 }), attempt({ question_id: "b" }), attempt({ question_id: "c" })];
    expect(resumeIndex({ kind: "quiz", questions: qs })).toBe(1);
    expect(resumeIndex({ kind: "flashcards", questions: [attempt({ self_rating: "known" }), attempt({})] })).toBe(1);
    expect(resumeIndex({ kind: "mock_interview", questions: [attempt({ revealed_at: "x" }), attempt({})] })).toBe(0); // revealed but not rated
    expect(resumeIndex({ kind: "quiz", questions: [attempt({ selected_choice: 0 })] })).toBe(0); // all done → last
  });
});

describe("setup", () => {
  const base: SetupState = { kind: "quiz", mockType: "", category: "", topic: "", difficulty: "", count: 10, minutes: 15, pool: "all" };

  it("validates counts, time limits and mock type", () => {
    expect(validateSetup(base)).toEqual({});
    expect(validateSetup({ ...base, count: 0 }).count).toBeDefined();
    expect(validateSetup({ ...base, count: 51 }).count).toBeDefined();
    expect(validateSetup({ ...base, kind: "assessment", minutes: 0 }).minutes).toBeDefined();
    expect(validateSetup({ ...base, kind: "assessment", minutes: 181 }).minutes).toBeDefined();
    expect(validateSetup({ ...base, kind: "mock_interview" }).mockType).toBeDefined();
  });

  it("only sends a time limit for assessments and a mock type for mock interviews", () => {
    expect(setupToRequest({ ...base, minutes: 30, mockType: "behavioural" })).toEqual({
      kind: "quiz", mock_type: null, categories: [], topics: [], difficulty: null, question_count: 10, time_limit_minutes: null, pool: "all",
    });
    const a = setupToRequest({ ...base, kind: "assessment", topic: "DNS", difficulty: "advanced", minutes: 20 });
    expect(a.time_limit_minutes).toBe(20);
    expect(a.topics).toEqual(["DNS"]);
    expect(setupToRequest({ ...base, kind: "mock_interview", mockType: "system_design" }).mock_type).toBe("system_design");
  });
});

describe("labels", () => {
  it("formats percentages and score colours", () => {
    expect(percentLabel(null)).toBe("—");
    expect(percentLabel(66.7)).toBe("67%");
    expect(scoreVariant(85)).toBe("success");
    expect(scoreVariant(65)).toBe("warning");
    expect(scoreVariant(10)).toBe("destructive");
    expect(scoreVariant(null)).toBe("outline");
  });
});

describe("assessmentBySkill", () => {
  const topic = (over: Partial<TopicAnalysis>): TopicAnalysis => ({
    category: "Networking & CDN", topic: "DNS", attempted: 0, correct: 0, incorrect: 0, accuracy: null, recent_attempted: 0, recent_accuracy: null,
    last_practiced_at: null, status: "insufficient_data", reason: "", flashcards_needs_practice: 0, mock_needs_practice: 0,
    skill: { id: "dns", name: "DNS" }, roadmap_tasks: [], resources: [], ...over,
  });

  it("combines topics that share a skill and never judges tiny samples", () => {
    const m = assessmentBySkill([
      topic({ topic: "DNS", attempted: 4, correct: 1 }),
      topic({ topic: "DNS troubleshooting", attempted: 2, correct: 1 }),
      topic({ topic: "Git", attempted: 3, correct: 3, skill: { id: "git", name: "Git" } }),
      topic({ topic: "Self-rated only", attempted: 0, skill: { id: "x", name: "X" } }),
    ]);
    expect(m.get("dns")).toEqual({ attempted: 6, correct: 2, accuracy: 33, status: "weak", topics: ["DNS", "DNS troubleshooting"] });
    expect(m.get("git")?.status).toBe("insufficient_data");
    expect(m.has("x")).toBe(false);
  });
});
