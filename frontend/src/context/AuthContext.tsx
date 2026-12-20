import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useMemo, type ReactNode } from "react";
import { ApiError } from "@/services/api";
import { authApi } from "@/services/endpoints";
import type { User } from "@/services/types";

interface AuthState {
  user: User | null;
  isLoading: boolean;
  /** Set when the server itself is unreachable (distinct from "not signed in"). */
  connectionError: ApiError | null;
  login: (email: string, password: string) => Promise<User>;
  register: (fullName: string, email: string, password: string) => Promise<User>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);
export const ME_KEY = ["auth", "me"] as const;

/**
 * Drop every cached query that belongs to the previous user, but keep the
 * `auth` queries mounted. `queryClient.clear()` would also remove the active
 * `["auth","me"]` query, detaching the AuthProvider's observer so a following
 * `setQueryData` never reaches it — the user stayed on the login page until a
 * full reload.
 */
function resetUserData(qc: ReturnType<typeof useQueryClient>, user: User | null) {
  qc.removeQueries({ predicate: (q) => q.queryKey[0] !== "auth" });
  qc.setQueryData(ME_KEY, user);
}

async function fetchMe(): Promise<User | null> {
  try {
    return await authApi.me();
  } catch (err) {
    if (err instanceof ApiError && err.status === 401) return null;
    throw err;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const qc = useQueryClient();
  const me = useQuery({ queryKey: ME_KEY, queryFn: fetchMe, staleTime: 5 * 60_000, retry: 1 });

  const login = useCallback(async (email: string, password: string) => {
    const user = await authApi.login(email, password);
    resetUserData(qc, user);
    return user;
  }, [qc]);

  const register = useCallback(async (fullName: string, email: string, password: string) => {
    const user = await authApi.register(fullName, email, password);
    resetUserData(qc, user);
    void qc.invalidateQueries({ queryKey: ["auth", "setup"] });
    return user;
  }, [qc]);

  const logout = useCallback(async () => {
    try {
      await authApi.logout();
    } finally {
      resetUserData(qc, null);
    }
  }, [qc]);

  const value = useMemo<AuthState>(() => ({
    user: me.data ?? null,
    isLoading: me.isPending,
    connectionError: me.error instanceof ApiError ? me.error : me.error ? new ApiError(0, "unknown", String(me.error)) : null,
    login,
    register,
    logout,
  }), [me.data, me.isPending, me.error, login, register, logout]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
