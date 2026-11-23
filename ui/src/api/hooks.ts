import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, setCsrfToken } from "./client";
import type {
  AuditFilters,
  CurrentUser,
  DocumentListFilters,
  DocumentSummary,
  EvalReport,
  EvalRunListItem,
  HealthResponse,
  ExperimentListItem,
  ExperimentResult,
  IngestOutcome,
  JobStatus,
  LoginResponse,
  ApiKeyCreateResponse,
  ApiKeyRecord,
  McpSnippet,
  ModelStatus,
  SettingsPayload,
  SettingsUpdate,
  TestConnectionResponse,
  Paginated,
  ReadyResponse,
  TraceListResponse,
  TraceRecord,
} from "./types";

export const queryKeys = {
  health: ["health"] as const,
  me: ["me"] as const,
  ready: ["ready"] as const,
  models: ["models"] as const,
  documents: (filters?: Record<string, unknown>) => ["documents", filters ?? {}] as const,
  document: (id: string) => ["document", id] as const,
  versions: (id: string) => ["versions", id] as const,
  chunks: (id: string, version?: number) => ["chunks", id, version ?? "current"] as const,
  experiments: ["experiments"] as const,
  experiment: (id: string) => ["experiment", id] as const,
  experimentPresets: ["experiment-presets"] as const,
  evalRuns: ["eval-runs"] as const,
  evalRun: (id: string) => ["eval-run", id] as const,
  audit: (filters?: Record<string, unknown>) => ["audit", filters ?? {}] as const,
  traces: ["traces"] as const,
  trace: (id: string) => ["trace", id] as const,
  job: (id: string) => ["job", id] as const,
  settings: ["settings"] as const,
  apiKeys: ["api-keys"] as const,
  mcpSnippet: (client: string, transport: string, role: string) =>
    ["mcp-snippet", client, transport, role] as const,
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

export function useHealth() {
  return useQuery<HealthResponse>({
    queryKey: queryKeys.health,
    queryFn: () => api.health(),
    staleTime: 60_000,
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


function anyRunning(items: { status: string }[] | undefined): boolean {
  return (items ?? []).some((item) => item.status === "running");
}

export function useExperiments() {
  return useQuery<Paginated<ExperimentListItem>>({
    queryKey: queryKeys.experiments,
    queryFn: () => api.listExperiments(),
    refetchInterval: (query) =>
      anyRunning(query.state.data?.items) ? 1_500 : false,
  });
}

export function useExperimentPresets() {
  return useQuery<string[]>({
    queryKey: queryKeys.experimentPresets,
    queryFn: async () => (await api.experimentPresets()).items,
    staleTime: 60_000,
  });
}

export function useExperiment(id: string, enabled = true) {
  return useQuery<ExperimentResult>({
    queryKey: queryKeys.experiment(id),
    queryFn: () => api.getExperiment(id),
    enabled: enabled && id !== "",
    retry: false,
    refetchInterval: (query) => (query.state.error ? 1_500 : false),
  });
}

export function useStartExperiment() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: { preset?: string; spec_yaml?: string; fake: boolean }) =>
      api.startExperiment(body),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.experiments });
    },
  });
}

export function useEvalRuns() {
  return useQuery<Paginated<EvalRunListItem>>({
    queryKey: queryKeys.evalRuns,
    queryFn: () => api.listEvalRuns(),
    refetchInterval: (query) => (anyRunning(query.state.data?.items) ? 1_500 : false),
  });
}

export function useEvalRun(id: string, enabled = true) {
  return useQuery<EvalReport>({
    queryKey: queryKeys.evalRun(id),
    queryFn: () => api.getEvalRun(id),
    enabled: enabled && id !== "",
    retry: false,
  });
}

export function useStartEvalRun() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: {
      kind: "quick" | "full";
      fake: boolean;
      judge: "deterministic" | "llm";
      categories: string[];
    }) => api.startEvalRun(body),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.evalRuns });
    },
  });
}

export function useJob(id: string | null) {
  return useQuery<JobStatus>({
    queryKey: queryKeys.job(id ?? ""),
    queryFn: () => api.getJob(id as string),
    enabled: id != null,
    refetchInterval: (query) => (query.state.data?.status === "running" ? 1_000 : false),
  });
}

export function useAudit(filters: AuditFilters = {}) {
  return useQuery({
    queryKey: queryKeys.audit(filters as Record<string, unknown>),
    queryFn: () => api.listAudit(filters),
  });
}

export function useVerifyAudit() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => api.verifyAudit(),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["audit"] });
    },
  });
}

export function useTraces() {
  return useQuery<TraceListResponse>({
    queryKey: queryKeys.traces,
    queryFn: () => api.listTraces(),
  });
}

export function useTrace(id: string) {
  return useQuery<TraceRecord>({
    queryKey: queryKeys.trace(id),
    queryFn: () => api.getTrace(id),
    enabled: id !== "",
  });
}


export function useSettings() {
  return useQuery<SettingsPayload>({
    queryKey: queryKeys.settings,
    queryFn: () => api.getSettings(),
  });
}

export function useUpdateSettings() {
  const queryClient = useQueryClient();
  return useMutation<SettingsPayload, Error, SettingsUpdate>({
    mutationFn: (body) => api.updateSettings(body),
    onSuccess: (payload) => {
      queryClient.setQueryData(queryKeys.settings, payload);
      void queryClient.invalidateQueries({ queryKey: queryKeys.ready });
      void queryClient.invalidateQueries({ queryKey: queryKeys.models });
    },
  });
}

export function useSaveOpenAiKey() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (apiKey: string) => api.saveOpenAiKey(apiKey),
    onSuccess: (status) => {
      queryClient.setQueryData<SettingsPayload>(queryKeys.settings, (current) =>
        current == null
          ? current
          : { ...current, values: { ...current.values, openai_key: status } },
      );
      void queryClient.invalidateQueries({ queryKey: queryKeys.settings });
    },
  });
}

export function useTestConnection() {
  return useMutation<TestConnectionResponse, Error, "chat" | "embeddings">({
    mutationFn: (target) => api.testConnection(target),
  });
}

export function useApiKeys() {
  return useQuery<Paginated<ApiKeyRecord>>({
    queryKey: queryKeys.apiKeys,
    queryFn: () => api.listApiKeys(),
  });
}

export function useCreateApiKey() {
  const queryClient = useQueryClient();
  return useMutation<ApiKeyCreateResponse, Error, { name: string; role: "patient" | "operator" }>({
    mutationFn: (body) => api.createApiKey(body),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.apiKeys });
    },
  });
}

export function useRevokeApiKey() {
  const queryClient = useQueryClient();
  return useMutation<void, Error, string>({
    mutationFn: (id) => api.revokeApiKey(id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.apiKeys });
    },
  });
}

export function usePullReranker() {
  return useMutation<{ job_id: string }, Error, void>({
    mutationFn: () => api.pullReranker(),
  });
}

export function useMcpSnippet(
  client: string,
  transport: "stdio" | "http",
  role: "patient" | "operator",
) {
  return useQuery<McpSnippet>({
    queryKey: queryKeys.mcpSnippet(client, transport, role),
    queryFn: () => api.mcpSnippet({ client, transport, role }),
    staleTime: 60_000,
  });
}
