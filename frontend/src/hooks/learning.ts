import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { goalsApi, learningApi, resourcesApi, roadmapsApi } from "@/services/learningApi";
import type { Roadmap, ResourceFilters } from "@/services/learningTypes";
import { keys as baseKeys } from "./queries";

export const lkeys = {
  goals: ["goals"] as const,
  goalTemplates: ["goals", "templates"] as const,
  goalCompare: ["goals", "compare"] as const,
  roadmaps: ["roadmaps"] as const,
  roadmapTemplates: ["roadmaps", "templates"] as const,
  roadmap: (id: string) => ["roadmaps", id] as const,
  plan: (id: string, days: number) => ["roadmaps", id, "plan", days] as const,
  today: ["learning", "today"] as const,
  learningDashboard: ["learning", "dashboard"] as const,
  sessions: ["learning", "sessions"] as const,
  gaps: (goalId?: string) => ["learning", "gaps", goalId ?? "all"] as const,
  resources: (f: ResourceFilters) => ["resources", f] as const,
  catalog: ["resources", "catalog"] as const,
};

/** Learning data is interconnected (goals ↔ gaps ↔ roadmaps ↔ dashboard), so writes refresh the whole area. */
export function useInvalidateLearning() {
  const qc = useQueryClient();
  return () => {
    for (const k of [["goals"], ["roadmaps"], ["learning"], ["resources"], baseKeys.activity, baseKeys.profile]) {
      qc.invalidateQueries({ queryKey: k });
    }
  };
}

export const useGoals = () => useQuery({ queryKey: lkeys.goals, queryFn: goalsApi.list });
export const useGoalTemplates = (enabled = true) => useQuery({ queryKey: lkeys.goalTemplates, queryFn: goalsApi.templates, enabled });
export const useGoalComparison = (enabled = true) => useQuery({ queryKey: lkeys.goalCompare, queryFn: goalsApi.compare, enabled });
export const useRoadmaps = () => useQuery({ queryKey: lkeys.roadmaps, queryFn: roadmapsApi.list });
export const useRoadmapTemplates = (enabled = true) => useQuery({ queryKey: lkeys.roadmapTemplates, queryFn: roadmapsApi.templates, enabled, staleTime: Infinity });
export const useRoadmap = (id: string) => useQuery({ queryKey: lkeys.roadmap(id), queryFn: () => roadmapsApi.get(id) });
export const useRoadmapPlan = (id: string, days = 14, enabled = true) =>
  useQuery({ queryKey: lkeys.plan(id, days), queryFn: () => roadmapsApi.plan(id, days), enabled });
export const useToday = () => useQuery({ queryKey: lkeys.today, queryFn: learningApi.today, refetchInterval: 300_000 });
export const useLearningDashboard = () => useQuery({ queryKey: lkeys.learningDashboard, queryFn: learningApi.dashboard });
export const useSessions = () => useQuery({ queryKey: lkeys.sessions, queryFn: learningApi.sessions });
export const useGaps = (goalId?: string) => useQuery({ queryKey: lkeys.gaps(goalId), queryFn: () => learningApi.gaps(goalId) });
export const useResources = (f: ResourceFilters) =>
  useQuery({ queryKey: lkeys.resources(f), queryFn: () => resourcesApi.list(f), placeholderData: keepPreviousData });
export const useCatalog = (enabled = true) => useQuery({ queryKey: lkeys.catalog, queryFn: resourcesApi.catalog, enabled });

/** Every roadmap edit endpoint returns the full updated roadmap: put it in the cache, refresh the rest. */
export function useRoadmapMutation<V>(id: string, fn: (vars: V) => Promise<Roadmap>) {
  const qc = useQueryClient();
  const invalidate = useInvalidateLearning();
  return useMutation({
    mutationFn: fn,
    onSuccess: (roadmap) => {
      qc.setQueryData(lkeys.roadmap(id), roadmap);
      invalidate();
    },
  });
}

/** Generic mutation that refreshes all learning data afterwards. */
export function useLearningMutation<V, R>(fn: (vars: V) => Promise<R>) {
  const invalidate = useInvalidateLearning();
  return useMutation({ mutationFn: fn, onSuccess: invalidate });
}
