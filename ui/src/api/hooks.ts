import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, setCsrfToken } from "./client";
import type {
  CurrentUser,
  DocumentListFilters,
  DocumentSummary,
  IngestOutcome,
  LoginResponse,
  ModelStatus,
  ReadyResponse,
} from "./types";

export const queryKeys = {
  me: ["me"] as const,
  ready: ["ready"] as const,
  models: ["models"] as const,
  documents: (filters?: Record<string, unknown>) => ["documents", filters ?? {}] as const,
  document: (id: string) => ["document", id] as const,
  versions: (id: string) => ["versions", id] as const,
  chunks: (id: string, version?: number) => ["chunks", id, version ?? "current"] as const,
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

export function useDocuments(filters: DocumentListFilters = {}) {
  return useQuery<{ items: DocumentSummary[]; total: number }>({
    queryKey: queryKeys.documents(filters as Record<string, unknown>),
    queryFn: () => api.listDocuments(filters),
  });
}

export function useDocument(id: string) {
  return useQuery({
    queryKey: queryKeys.document(id),
    queryFn: () => api.getDocument(id),
    enabled: id !== "",
  });
}

export function useDocumentVersions(id: string) {
  return useQuery({
    queryKey: queryKeys.versions(id),
    queryFn: () => api.getDocumentVersions(id),
    enabled: id !== "",
  });
}

export function useDocumentChunks(id: string, version?: number) {
  return useQuery({
    queryKey: queryKeys.chunks(id, version),
    queryFn: () => api.getDocumentChunks(id, version),
    enabled: id !== "",
  });
}

function invalidateDocuments(queryClient: ReturnType<typeof useQueryClient>) {
  void queryClient.invalidateQueries({ queryKey: ["documents"] });
}

export function useUploadDocument() {
  const queryClient = useQueryClient();
  return useMutation<IngestOutcome, Error, FormData>({
    mutationFn: (body) => api.uploadDocument(body),
    onSuccess: () => invalidateDocuments(queryClient),
  });
}

export function useReingestDocument(id: string) {
  const queryClient = useQueryClient();
  return useMutation<IngestOutcome, Error, void>({
    mutationFn: () => api.reingestDocument(id),
    onSuccess: () => {
      invalidateDocuments(queryClient);
      void queryClient.invalidateQueries({ queryKey: queryKeys.document(id) });
      void queryClient.invalidateQueries({ queryKey: ["chunks", id] });
    },
  });
}

export function useReleaseDocument(id: string) {
  const queryClient = useQueryClient();
  return useMutation<IngestOutcome, Error, void>({
    mutationFn: () => api.releaseDocument(id),
    onSuccess: () => {
      invalidateDocuments(queryClient);
      void queryClient.invalidateQueries({ queryKey: queryKeys.document(id) });
    },
  });
}

export function useDeleteDocument(id: string) {
  const queryClient = useQueryClient();
  return useMutation<void, Error, void>({
    mutationFn: () => api.deleteDocument(id),
    onSuccess: () => invalidateDocuments(queryClient),
  });
}

export function useIndexEmbed() {
  return useMutation<{ job_id: string }, Error, void>({
    mutationFn: () => api.indexEmbed(),
  });
}
