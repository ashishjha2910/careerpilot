import { api } from "./api";

export interface LessonSummary {
  slug: string;
  title: string;
  summary: string;
  minutes: number;
  matches: string[];
}

export interface Lesson extends LessonSummary {
  body: string;
}

export interface LessonExplanation {
  answer: string;
  provider: string;
  note: string;
}

export const lessonsApi = {
  list: () => api<LessonSummary[]>("/lessons"),
  get: (slug: string) => api<Lesson>(`/lessons/${encodeURIComponent(slug)}`),
  explain: (slug: string, question: string) =>
    api<LessonExplanation>(`/lessons/${encodeURIComponent(slug)}/explain`, { method: "POST", body: { question, consent_to_send: true } }),
};
