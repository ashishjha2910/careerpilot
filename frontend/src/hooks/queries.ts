import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { dashboardApi, profileApi, systemApi } from "@/services/endpoints";
import type { ProfileSkillInput, ProfileUpdate, SectionKey } from "@/services/types";

export const keys = {
  health: ["health"] as const,
  dashboard: ["dashboard"] as const,
  profile: ["profile"] as const,
  integrations: ["integrations"] as const,
  activity: ["activity"] as const,
};

export function useHealth() {
  return useQuery({ queryKey: keys.health, queryFn: systemApi.health, refetchInterval: 60_000, retry: 0 });
}

export function useDashboard() {
  return useQuery({ queryKey: keys.dashboard, queryFn: dashboardApi.summary, refetchInterval: 120_000 });
}

export function useIntegrations() {
  return useQuery({ queryKey: keys.integrations, queryFn: systemApi.integrations });
}

export function useActivity(enabled = true) {
  return useQuery({ queryKey: keys.activity, queryFn: () => systemApi.activity(20), enabled, refetchInterval: 120_000 });
}

export function useProfile() {
  return useQuery({ queryKey: keys.profile, queryFn: profileApi.get });
}

/** After any profile change, refresh the profile and anything derived from it. */
function useInvalidateProfile() {
  const qc = useQueryClient();
  return () => {
    qc.invalidateQueries({ queryKey: keys.profile });
    qc.invalidateQueries({ queryKey: keys.activity });
    qc.invalidateQueries({ queryKey: keys.dashboard });
  };
}

export function useUpdateProfile() {
  const qc = useQueryClient();
  const invalidate = useInvalidateProfile();
  return useMutation({
    mutationFn: (body: ProfileUpdate) => profileApi.update(body),
    onSuccess: (profile) => {
      qc.setQueryData(keys.profile, profile);
      invalidate();
    },
  });
}

export function useSectionMutations(section: SectionKey) {
  const invalidate = useInvalidateProfile();
  const save = useMutation({
    mutationFn: ({ id, body }: { id?: string; body: Record<string, unknown> }) =>
      id ? profileApi.updateItem(section, id, body) : profileApi.createItem(section, body),
    onSuccess: invalidate,
  });
  const remove = useMutation({ mutationFn: (id: string) => profileApi.deleteItem(section, id), onSuccess: invalidate });
  return { save, remove };
}

export function useSkillMutations() {
  const invalidate = useInvalidateProfile();
  const save = useMutation({
    mutationFn: ({ id, body }: { id?: string; body: ProfileSkillInput }) => (id ? profileApi.updateSkill(id, body) : profileApi.addSkill(body)),
    onSuccess: invalidate,
  });
  const remove = useMutation({ mutationFn: (id: string) => profileApi.deleteSkill(id), onSuccess: invalidate });
  return { save, remove };
}

export function useDebounced<T>(value: T, delay = 250): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(t);
  }, [value, delay]);
  return debounced;
}
