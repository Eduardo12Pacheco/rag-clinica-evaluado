import type {
  Answer,
  ApiKeyCreateResponse,
  ApiKeyRecord,
  McpSnippet,
  ApiErrorBody,
  AuditFilters,
  AuditListResponse,
  ChainStatus,
  ChunkView,
  CurrentUser,
  DocumentDetail,
  DocumentListFilters,
  DocumentSummary,
  EvalReport,
  EvalRunListItem,
  ExperimentListItem,
  ExperimentPresetList,
  ExperimentResult,
  HealthResponse,
  IngestOutcome,
  JobStatus,
  LoginResponse,
  ModelStatus,
  Paginated,
  QueryRequest,
  ReadyResponse,
  SearchRequest,
  SearchResponse,
  SecretStatus,
  SettingsPayload,
  SettingsUpdate,
  TestConnectionResponse,
  TraceListResponse,
  TraceRecord,
  VersionRow,
} from "./types";
import { API_BASE } from "./types";

/** Normalised error raised for every non-2xx API response (D24). */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly detail: unknown;

  constructor(status: number, code: string, message: string, detail?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.detail = detail;
  }
}

export interface RequestOptions {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  headers?: Record<string, string>;
  signal?: AbortSignal;
  /** Login must surface a 401 instead of redirecting to /login. */
  allowUnauthorized?: boolean;
}

export interface ApiClientOptions {
  baseUrl?: string;
  getCsrfToken?: () => string | undefined;
  onUnauthorized?: () => void;
  fetchImpl?: typeof fetch;
}

const UNSAFE_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

/** Serialise defined filter values into a query string (D24 pagination). */
export function buildQueryString(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== "") {
      search.set(key, String(value));
    }
  }
  const serialised = search.toString();
  return serialised === "" ? "" : `?${serialised}`;
}

/** Resolve relative API paths against the current origin (Node fetch needs it). */
export function resolveApiUrl(baseUrl: string, path: string): string {
  const target = `${baseUrl}${path}`;
  if (target.startsWith("/") && typeof window !== "undefined" && window.location.origin) {
    return new URL(target, window.location.origin).toString();
  }
  return target;
}

function isBodyInit(value: unknown): value is BodyInit {
  return (
    typeof value === "string" ||
    value instanceof FormData ||
    value instanceof Blob ||
    value instanceof URLSearchParams
  );
}

/** Build a typed fetch wrapper with CSRF and 401 handling (D34). */
export function createApiClient(options: ApiClientOptions = {}) {
  const baseUrl = options.baseUrl ?? API_BASE;
  const getCsrfToken = options.getCsrfToken ?? (() => undefined);
  const onUnauthorized = options.onUnauthorized ?? (() => undefined);

  async function request<T>(path: string, requestOptions: RequestOptions = {}): Promise<T> {
    const fetchImpl = options.fetchImpl ?? globalThis.fetch;
    const method = requestOptions.method ?? "GET";
    const headers: Record<string, string> = { Accept: "application/json" };
    if (requestOptions.body !== undefined && !isBodyInit(requestOptions.body)) {
      headers["Content-Type"] = "application/json";
    }
    Object.assign(headers, requestOptions.headers ?? {});
    if (UNSAFE_METHODS.has(method)) {
      const csrf = getCsrfToken();
      if (csrf) {
        headers["X-CSRF-Token"] = csrf;
      }
    }

    let payload: BodyInit | undefined;
    if (requestOptions.body !== undefined) {
      payload = isBodyInit(requestOptions.body)
        ? requestOptions.body
        : JSON.stringify(requestOptions.body);
    }

    const response = await fetchImpl(resolveApiUrl(baseUrl, path), {
      method,
      headers,
      body: payload ?? null,
      credentials: "same-origin",
      signal: requestOptions.signal ?? null,
    });

    if (response.status === 401 && !requestOptions.allowUnauthorized) {
      onUnauthorized();
      throw new ApiError(401, "unauthorized", "La sesión expiró. Inicie sesión nuevamente.");
    }

    if (!response.ok) {
      let body: ApiErrorBody | null;
      try {
        body = (await response.json()) as ApiErrorBody;
      } catch {
        body = null;
      }
      throw new ApiError(
        response.status,
        body?.error?.code ?? `http_${response.status}`,
        body?.error?.message ?? `Error HTTP ${response.status}`,
        body?.error?.detail,
      );
    }

    if (response.status === 204) {
      return undefined as T;
    }
    return (await response.json()) as T;
  }

  return {
    request,
    health: () => request<HealthResponse>("/health"),
    ready: () => request<ReadyResponse>("/ready"),
    login: (username: string, password: string) =>
      request<LoginResponse>("/auth/login", {
        method: "POST",
        body: { username, password },
        allowUnauthorized: true,
      }),
    logout: () => request<void>("/auth/logout", { method: "POST" }),
    me: () => request<CurrentUser>("/auth/me", { allowUnauthorized: true }),
    query: (body: QueryRequest) => request<Answer>("/query", { method: "POST", body }),
    search: (body: SearchRequest) =>
      request<SearchResponse>("/search", { method: "POST", body }),
    modelsStatus: () => request<ModelStatus>("/models/status"),
    getSettings: () => request<SettingsPayload>("/settings"),
    updateSettings: (body: SettingsUpdate) =>
      request<SettingsPayload>("/settings", { method: "PUT", body }),
    saveOpenAiKey: (apiKey: string) =>
      request<SecretStatus>("/settings/openai-key", {
        method: "PUT",
        body: { api_key: apiKey },
      }),
    testConnection: (target: "chat" | "embeddings") =>
      request<TestConnectionResponse>("/settings/test-connection", {
        method: "POST",
        body: { target },
      }),
    listApiKeys: () =>
      request<Paginated<ApiKeyRecord>>("/api-keys"),
    createApiKey: (body: { name: string; role: "patient" | "operator" }) =>
      request<ApiKeyCreateResponse>("/api-keys", { method: "POST", body }),
    revokeApiKey: (id: string) =>
      request<void>(`/api-keys/${encodeURIComponent(id)}`, { method: "DELETE" }),
    pullReranker: () =>
      request<{ job_id: string }>("/models/reranker/pull", { method: "POST" }),
    mcpSnippet: (params: { client: string; transport: "stdio" | "http"; role: "patient" | "operator" }) =>
      request<McpSnippet>(
        `/mcp/snippets${buildQueryString({
          client: params.client,
          transport: params.transport,
          role: params.role,
        })}`,
      ),
    listDocuments: (filters: DocumentListFilters = {}) =>
      request<Paginated<DocumentSummary>>(
        `/documents${buildQueryString({
          q: filters.q,
          classification: filters.classification,
          status: filters.status,
          limit: filters.limit,
          offset: filters.offset,
        })}`,
      ),
    getDocument: (id: string) =>
      request<DocumentDetail>(`/documents/${encodeURIComponent(id)}`),
    getDocumentVersions: (id: string) =>
      request<Paginated<VersionRow>>(`/documents/${encodeURIComponent(id)}/versions`),
    getDocumentChunks: (id: string, version?: number) =>
      request<Paginated<ChunkView>>(
        `/documents/${encodeURIComponent(id)}/chunks${buildQueryString({ version })}`,
      ),
    uploadDocument: (body: FormData) =>
      request<IngestOutcome>("/documents", { method: "POST", body }),
    reingestDocument: (id: string) =>
      request<IngestOutcome>(`/documents/${encodeURIComponent(id)}/reingest`, {
        method: "POST",
        body: { allow_flagged: false },
      }),
    releaseDocument: (id: string) =>
      request<IngestOutcome>(`/documents/${encodeURIComponent(id)}/release`, {
        method: "POST",
      }),
    deleteDocument: (id: string) =>
      request<void>(`/documents/${encodeURIComponent(id)}`, { method: "DELETE" }),
    indexEmbed: () =>
      request<{ job_id: string }>("/index/embed", { method: "POST" }),
    listExperiments: () =>
      request<Paginated<ExperimentListItem>>("/experiments"),
    experimentPresets: () => request<ExperimentPresetList>("/experiments/presets"),
    getExperiment: (id: string) =>
      request<ExperimentResult>(`/experiments/${encodeURIComponent(id)}`),
    startExperiment: (body: { preset?: string; spec_yaml?: string; fake: boolean }) =>
      request<{ job_id: string; experiment_id: string }>("/experiments", {
        method: "POST",
        body,
      }),
    listEvalRuns: () => request<Paginated<EvalRunListItem>>("/eval/runs"),
    getEvalRun: (id: string) =>
      request<EvalReport>(`/eval/runs/${encodeURIComponent(id)}`),
    startEvalRun: (body: {
      kind: "quick" | "full";
      fake: boolean;
      judge: "deterministic" | "llm";
      categories: string[];
    }) => request<{ job_id: string; run_id: string }>("/eval/runs", { method: "POST", body }),
    listAudit: (filters: AuditFilters = {}) =>
      request<AuditListResponse>(
        `/audit${buildQueryString({
          actor: filters.actor,
          event: filters.event,
          since: filters.since,
          until: filters.until,
          limit: filters.limit,
          offset: filters.offset,
        })}`,
      ),
    verifyAudit: () => request<ChainStatus>("/audit/verify"),
    listTraces: () => request<TraceListResponse>("/traces"),
    getTrace: (id: string) => request<TraceRecord>(`/traces/${encodeURIComponent(id)}`),
    getJob: (id: string) => request<JobStatus>(`/jobs/${encodeURIComponent(id)}`),
  };
}

let csrfToken: string | undefined;

export function setCsrfToken(token: string | undefined): void {
  csrfToken = token;
}

export function getCsrfToken(): string | undefined {
  return csrfToken;
}

/** Redirect helper kept injectable so tests never navigate the jsdom location. */
export function redirectToLogin(): void {
  if (window.location.pathname !== "/login") {
    window.location.assign("/login");
  }
}

/** Shared browser client. */
export const api = createApiClient({
  getCsrfToken,
  onUnauthorized: redirectToLogin,
});

export type ApiClient = ReturnType<typeof createApiClient>;
