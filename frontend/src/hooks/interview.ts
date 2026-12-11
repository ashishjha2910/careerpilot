import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { interviewApi } from "@/services/interviewApi";
import type { AttemptFilters, PracticeSession, QuestionFilters, SessionFilters } from "@/services/interviewTypes";
import { keys as baseKeys } from "./queries";

export const ikeys = {
  all: ["interview"] as const,
  topics: ["interview", "topics"] as const,
  questions: (f: QuestionFilters) => ["interview", "questions", f] as const,
  question: (id: string) => ["interview", "question", id] as const,
  sessions: (f: SessionFilters) => ["interview", "sessions", f] as const,
  session: (id: string) => ["interview", "session", id] as const,
  attempts: (f: AttemptFilters) => ["interview", "attempts", f] as const,
  analytics: ["interview", "analytics"] as const,
};

export const useInterviewTopics = () => useQuery({ queryKey: ikeys.topics, queryFn: interviewApi.topics, staleTime: 5 * 60_000 });
export const useQuestions = (f: QuestionFilters) =>
  useQuery({ queryKey: ikeys.questions(f), queryFn: () => interviewApi.listQuestions(f), placeholderData: keepPreviousData });
export const useQuestion = (id: string) => useQuery({ queryKey: ikeys.question(id), queryFn: () => interviewApi.getQuestion(id) });
export const useSessions = (f: SessionFilters) =>
  useQuery({ queryKey: ikeys.sessions(f), queryFn: () => interviewApi.listSessions(f), placeholderData: keepPreviousData });
/** Always re-read from the server on mount, so a refreshed tab restores saved answers and the true remaining time. */
export const usePracticeSession = (id: string) =>
  useQuery({ queryKey: ikeys.session(id), queryFn: () => interviewApi.getSession(id), refetchOnWindowFocus: true, staleTime: 0 });
export const useAttempts = (f: AttemptFilters) =>
  useQuery({ queryKey: ikeys.attempts(f), queryFn: () => interviewApi.listAttempts(f), placeholderData: keepPreviousData });
export const useInterviewAnalytics = () => useQuery({ queryKey: ikeys.analytics, queryFn: interviewApi.analytics });

/** Session writes return the updated session: store it directly, then refresh lists and the activity feed. */
export function useSessionMutation<V>(fn: (vars: V) => Promise<PracticeSession>) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: (s) => {
      qc.setQueryData(ikeys.session(s.id), s);
      for (const k of [["interview", "sessions"], ["interview", "attempts"], ikeys.analytics, ["interview", "questions"], baseKeys.activity]) {
        qc.invalidateQueries({ queryKey: k });
      }
    },
  });
}

export function useBookmark() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, on }: { id: string; on: boolean }) => interviewApi.setBookmark(id, on),
    onSuccess: (_r, { id }) => {
      qc.invalidateQueries({ queryKey: ["interview", "questions"] });
      qc.invalidateQueries({ queryKey: ikeys.question(id) });
    },
  });
}
