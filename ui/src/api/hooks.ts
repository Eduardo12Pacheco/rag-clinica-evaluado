import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, setCsrfToken } from "./client";
import type { CurrentUser, LoginResponse, ModelStatus, ReadyResponse } from "./types";

export const queryKeys = {
  me: ["me"] as const,
  ready: ["ready"] as const,
  models: ["models"] as const,
  documents: (filters?: Record<string, unknown>) => ["documents", filters ?? {}] as const,
  document: (id: string) => ["document", id] as const,
  chunks: (id: string) => ["chunks", id] as const,
  experiments: ["experiments"] as const,
  experiment: (id: string) => ["experiment", id] as const,
  evalRuns: ["eval-runs"] as const,
  audit: (filters?: Record<string, unknown>) => ["audit", filters ?? {}] as const,
  traces: ["traces"] as const,
  settings: ["settings"] as const,
};

export function useSession() {
  return useQuery<CurrentUser | null>({
    queryKey: queryKeys.me,
    queryFn: async () => {
      try {
        const current = await api.me();
        setCsrfToken(current.csrf_token);
        return current;
      } catch {
        setCsrfToken(undefined);
        return null;
      }
    },
    staleTime: 60_000,
    retry: false,
  });
}

export function useReady() {
  return useQuery<ReadyResponse>({
    queryKey: queryKeys.ready,
    queryFn: () => api.ready(),
    staleTime: 30_000,
    retry: false,
  });
}

export function useModelStatus(enabled = true) {
  return useQuery<ModelStatus>({
    queryKey: queryKeys.models,
    queryFn: () => api.modelsStatus(),
    staleTime: 30_000,
    retry: false,
    enabled,
  });
}

export function useLogin() {
  const queryClient = useQueryClient();
  return useMutation<LoginResponse, Error, { username: string; password: string }>({
    mutationFn: ({ username, password }) => api.login(username, password),
    onSuccess: (result) => {
      setCsrfToken(result.csrf_token);
      void queryClient.invalidateQueries({ queryKey: queryKeys.me });
    },
  });
}

export function useLogout() {
  const queryClient = useQueryClient();
  return useMutation<void, Error, void>({
    mutationFn: () => api.logout(),
    onSettled: () => {
      setCsrfToken(undefined);
      queryClient.clear();
    },
  });
}
