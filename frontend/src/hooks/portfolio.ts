import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { portfolioApi } from "@/services/portfolioApi";
import type { CertificationFilters, ProjectFilters } from "@/services/portfolioTypes";
import { keys as baseKeys } from "./queries";

export const pkeys = {
  summary: ["portfolio", "summary"] as const,
  projects: (f: ProjectFilters) => ["portfolio", "projects", f] as const,
  certifications: (f: CertificationFilters) => ["portfolio", "certifications", f] as const,
};

export const usePortfolioSummary = () => useQuery({ queryKey: pkeys.summary, queryFn: portfolioApi.summary });
export const useProjects = (f: ProjectFilters) =>
  useQuery({ queryKey: pkeys.projects(f), queryFn: () => portfolioApi.listProjects(f), placeholderData: keepPreviousData });
export const useCertifications = (f: CertificationFilters) =>
  useQuery({ queryKey: pkeys.certifications(f), queryFn: () => portfolioApi.listCertifications(f), placeholderData: keepPreviousData });

/** Writes refresh the portfolio, the profile (same rows) and the activity feed. */
export function usePortfolioMutation<V, R>(fn: (vars: V) => Promise<R>) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => {
      for (const k of [["portfolio"], baseKeys.profile, baseKeys.activity, ["search"]]) qc.invalidateQueries({ queryKey: k });
    },
  });
}
