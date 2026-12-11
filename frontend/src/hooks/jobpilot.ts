import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { jobpilotApi } from "@/services/jobpilotApi";
import type { JobFilters } from "@/services/jobpilotTypes";
import { keys as baseKeys } from "./queries";

export const jkeys = {
  jobs: (f: JobFilters) => ["jobpilot", "jobs", f] as const,
  job: (id: string) => ["jobpilot", "job", id] as const,
  gmail: ["jobpilot", "gmail"] as const,
  resumes: (jobId?: string) => ["jobpilot", "resumes", jobId ?? "all"] as const,
  resume: (id: string) => ["jobpilot", "resume", id] as const,
  approvals: ["jobpilot", "approvals"] as const,
  board: ["jobpilot", "board"] as const,
  application: (id: string) => ["jobpilot", "application", id] as const,
};

export const useJobs = (f: JobFilters) =>
  useQuery({ queryKey: jkeys.jobs(f), queryFn: () => jobpilotApi.listJobs(f), placeholderData: keepPreviousData });
export const useJob = (id: string) => useQuery({ queryKey: jkeys.job(id), queryFn: () => jobpilotApi.getJob(id), enabled: !!id });
export const useGmail = () => useQuery({ queryKey: jkeys.gmail, queryFn: jobpilotApi.gmail });
export const useResumes = (jobId?: string) => useQuery({ queryKey: jkeys.resumes(jobId), queryFn: () => jobpilotApi.listResumes(jobId) });
export const useResume = (id: string | null) =>
  useQuery({ queryKey: jkeys.resume(id ?? ""), queryFn: () => jobpilotApi.getResume(id as string), enabled: !!id });
export const useApprovals = () => useQuery({ queryKey: jkeys.approvals, queryFn: jobpilotApi.approvals });
export const useBoard = () => useQuery({ queryKey: jkeys.board, queryFn: jobpilotApi.board });
export const useApplication = (id: string | null) =>
  useQuery({ queryKey: jkeys.application(id ?? ""), queryFn: () => jobpilotApi.getApplication(id as string), enabled: !!id });

/** Any JobPilot write can change jobs, resumes, applications, the dashboard, integrations and the activity feed. */
export function useJobpilotMutation<V, R>(fn: (vars: V) => Promise<R>) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => {
      for (const k of [["jobpilot"], baseKeys.dashboard, baseKeys.activity, baseKeys.integrations, ["search"]]) {
        qc.invalidateQueries({ queryKey: k });
      }
    },
  });
}
