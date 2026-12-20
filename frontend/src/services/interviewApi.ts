import { api } from "./api";
import type {
  Analytics,
  AnswerIn,
  AttemptFilters,
  AttemptHistoryItem,
  Page,
  PracticeSession,
  QuestionDetail,
  QuestionFilters,
  QuestionListItem,
  SessionCreate,
  SessionFilters,
  SessionListItem,
  TopicsOut,
} from "./interviewTypes";

const BASE = "/interview";

export const interviewApi = {
  topics: () => api<TopicsOut>(`${BASE}/topics`),
  listQuestions: (f: QuestionFilters) => api<Page<QuestionListItem>>(`${BASE}/questions`, { query: { ...f } }),
  getQuestion: (id: string) => api<QuestionDetail>(`${BASE}/questions/${id}`),
  setBookmark: (id: string, on: boolean) =>
    api<{ question_id: string; bookmarked: boolean }>(`${BASE}/questions/${id}/bookmark`, { method: on ? "PUT" : "DELETE" }),

  createSession: (body: SessionCreate) => api<PracticeSession>(`${BASE}/sessions`, { method: "POST", body }),
  listSessions: (f: SessionFilters) => api<Page<SessionListItem>>(`${BASE}/sessions`, { query: { ...f } }),
  getSession: (id: string) => api<PracticeSession>(`${BASE}/sessions/${id}`),
  aiFeedback: (id: string, questionId: string) =>
    api<{ feedback: string; provider: string; note: string }>(`${BASE}/sessions/${id}/questions/${questionId}/ai-feedback`,
      { method: "POST", body: { consent_to_send: true } }),
  saveAnswers: (id: string, answers: AnswerIn[]) => api<PracticeSession>(`${BASE}/sessions/${id}/answers`, { method: "POST", body: { answers } }),
  reveal: (id: string, questionId: string, skip = false) =>
    api<PracticeSession>(`${BASE}/sessions/${id}/questions/${questionId}/reveal`, { method: "POST", body: { skip } }),
  submit: (id: string) => api<PracticeSession>(`${BASE}/sessions/${id}/submit`, { method: "POST" }),
  abandon: (id: string) => api<PracticeSession>(`${BASE}/sessions/${id}/abandon`, { method: "POST" }),

  listAttempts: (f: AttemptFilters) => api<Page<AttemptHistoryItem>>(`${BASE}/attempts`, { query: { ...f } }),
  analytics: () => api<Analytics>(`${BASE}/analytics`),
};
