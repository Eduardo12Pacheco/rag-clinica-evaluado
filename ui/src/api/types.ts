/**
 * Hand-written types mirroring the REST API and domain models (D34).
 * `API_ENDPOINTS` is compared against tests/fixtures/openapi.json in a unit test.
 */

export const API_BASE = "/api/v1";

export const API_ENDPOINTS = [
  "/api/v1/api-keys",
  "/api/v1/api-keys/{key_id}",
  "/api/v1/audit",
  "/api/v1/audit/export.csv",
  "/api/v1/audit/verify",
  "/api/v1/auth/login",
  "/api/v1/auth/logout",
  "/api/v1/auth/me",
  "/api/v1/chunks/{chunk_id}",
  "/api/v1/documents",
  "/api/v1/documents/scan",
  "/api/v1/documents/{doc_id}",
  "/api/v1/documents/{doc_id}/chunks",
  "/api/v1/documents/{doc_id}/reingest",
  "/api/v1/documents/{doc_id}/release",
  "/api/v1/documents/{doc_id}/versions",
  "/api/v1/eval/dataset",
  "/api/v1/eval/runs",
  "/api/v1/eval/runs/{run_id}",
  "/api/v1/experiments",
  "/api/v1/experiments/presets",
  "/api/v1/experiments/{experiment_id}",
  "/api/v1/graph/mermaid",
  "/api/v1/health",
  "/api/v1/index/embed",
  "/api/v1/jobs/{job_id}",
  "/api/v1/jobs/{job_id}/events",
  "/api/v1/mcp/snippets",
  "/api/v1/models/reranker/pull",
  "/api/v1/models/status",
  "/api/v1/query",
  "/api/v1/query/stream",
  "/api/v1/ready",
  "/api/v1/search",
  "/api/v1/settings",
  "/api/v1/settings/openai-key",
  "/api/v1/settings/test-connection",
  "/api/v1/traces",
  "/api/v1/traces/{trace_id}",
] as const;

export type Role = "patient" | "operator";
export type UserRole = "recepcion" | "clinician" | "admin";
export type Classification = "public" | "internal";
export type AnswerStatus =
  | "answered"
  | "abstained"
  | "out_of_domain"
  | "blocked_medical"
  | "blocked_emergency"
  | "blocked_injection"
  | "error";

export interface LoginResponse {
  user: { username: string; role: UserRole };
  csrf_token: string;
}

export interface CurrentUser {
  kind: "session" | "api_key";
  name: string;
  role: UserRole;
  retrieval_roles: Role[];
  csrf_token?: string;
  key_prefix?: string;
}

export interface HealthResponse {
  status: string;
  version: string;
}

export interface ReadyResponse {
  ready: boolean;
  db: boolean;
  migrations: boolean;
  vector_backend: string;
  embeddings: { provider: string; model: string; dim: number; missing: number };
  chat: { provider: string; model: string; ok: boolean };
  reranker: { provider: string; ready: boolean };
  ui_built: boolean;
  documents: number;
  chunks: number;
}

export interface ScoreBreakdown {
  bm25_rank: number | null;
  bm25_score: number | null;
  vector_rank: number | null;
  vector_distance: number | null;
  rrf: number | null;
  rerank: number | null;
}

export interface RetrievalFilters {
  doc_ids?: string[];
  classifications?: Classification[];
  source_types?: string[];
}

export interface RetrievedChunk {
  chunk_id: string;
  doc_id: string;
  doc_title: string;
  version: number;
  ordinal: number;
  heading_path: string[];
  text: string;
  index_text: string;
  start: number;
  end: number;
  page: number | null;
  classification: Classification;
  risk_flags: string[];
  scores: ScoreBreakdown;
  rank: number;
  source_query: string | null;
}

export interface Citation {
  n: number;
  chunk_id: string;
  doc_id: string;
  doc_title: string;
  heading_path: string[];
  quote: string;
}

export interface GuardOutcome {
  action: "pass" | "injection" | "emergency" | "medical";
  rule: string | null;
  weak_flags: string[];
}

export interface TokenUsage {
  prompt: number;
  completion: number;
}

export interface GroundednessSummary {
  supported: number;
  total: number;
  citation_accuracy: number;
  judge: string;
  sentences: { index: number; supported: boolean; reason: string }[];
}

export interface Answer {
  run_id: string;
  question: string;
  role: Role;
  status: AnswerStatus;
  text: string;
  citations: Citation[];
  partial: boolean;
  leak_blocked: boolean;
  sub_queries: string[];
  context: RetrievedChunk[];
  retrieved: RetrievedChunk[];
  grades: Record<string, boolean>;
  guard: GuardOutcome;
  groundedness: GroundednessSummary | null;
  usage: TokenUsage;
  latency_ms: number;
  trace_id: string;
  prompt_version: string;
  model: Record<string, string>;
}

export interface RunOptions {
  k?: number;
  mode?: "bm25" | "vector" | "hybrid";
  rerank?: boolean;
  judge?: "off" | "deterministic" | "llm";
  context_k?: number;
  include_flagged?: boolean;
}

export interface QueryRequest {
  question: string;
  role?: Role;
  conversation_id?: string;
  options?: RunOptions;
}

export interface SearchRequest {
  query: string;
  role?: Role;
  k?: number;
  mode?: "bm25" | "vector" | "hybrid";
  rerank?: boolean;
  filters?: RetrievalFilters;
}

export interface SearchResponse {
  items: RetrievedChunk[];
  timings_ms: Record<string, number>;
}

export interface DocumentSummary {
  id: string;
  title: string;
  classification: Classification;
  status: string;
  source_type: string;
  version: number;
  n_chunks: number;
  content_hash: string;
  updated_at: string;
}

export interface DocumentDetail extends DocumentSummary {
  source_path?: string | null;
  created_at?: string;
  canonical_text?: string;
  metadata?: Record<string, unknown>;
}

export interface DocumentListFilters {
  q?: string;
  classification?: Classification;
  status?: string;
  limit?: number;
  offset?: number;
}

export interface IngestOutcome {
  doc_id: string;
  action: "added" | "updated" | "unchanged" | "quarantined" | "failed";
  version: number;
  n_chunks: number;
  warnings: string[];
  risk_flags: string[];
}

export interface VersionRow {
  version: number;
  content_hash: string;
  created_at: string;
  parser: string;
  parser_version: string;
  text_length: number;
  is_current: boolean;
}

export interface ChunkView {
  chunk_id: string;
  doc_id: string;
  version: number;
  ordinal: number;
  text: string;
  start: number;
  end: number;
  heading_path: string[];
  page: number | null;
  classification: Classification;
  risk_flags: string[];
  token_estimate: number;
}

export interface Paginated<T> {
  items: T[];
  total: number;
}

export interface ApiErrorBody {
  error: { code: string; message: string; detail?: unknown };
}

export interface QueryStreamEvent {
  event: string;
  data: Record<string, unknown>;
}

export interface ModelStatus {
  chat: { provider: string; model: string; ok: boolean };
  embeddings: { provider: string; model: string; dim: number };
  reranker: { provider: string; downloaded: boolean; bytes: number; variant: string };
}

export interface SecretStatus {
  configured: boolean;
  source: "env" | "file" | "none" | string;
}

export interface SettingsValues {
  fake: boolean;
  chat_provider: "ollama" | "openai" | "fake";
  chat_model: string;
  embedding_provider: "ollama" | "openai" | "fake";
  embedding_model: string;
  ollama_url: string;
  judge: "off" | "deterministic" | "llm";
  rerank_provider: "none" | "fake" | "onnx";
  rerank_top_n: number;
  chunker: string;
  analyzer: "fold" | "fold_stem";
  retrieval_mode: "bm25" | "vector" | "hybrid";
  k: number;
  fetch_k: number;
  rrf_k: number;
  context_k: number;
  include_flagged: boolean;
  home: string | null;
  openai_key: SecretStatus;
  [key: string]: unknown;
}

export interface SettingsPayload {
  values: SettingsValues;
  sources: Record<string, string>;
  overridable: string[];
}

export interface SettingsUpdate {
  chat_provider?: string;
  chat_model?: string;
  embedding_provider?: string;
  embedding_model?: string;
  judge?: string;
  rerank_provider?: string;
  rerank_top_n?: number;
  chunker?: string;
  analyzer?: string;
  retrieval_mode?: string;
  k?: number;
  context_k?: number;
  include_flagged?: boolean;
}

export interface TestConnectionResponse {
  ok: boolean;
  detail: string;
  latency_ms: number;
}

export interface ApiKeyRecord {
  id: string;
  name: string;
  role: "patient" | "operator";
  prefix: string;
  created_at: string;
  last_used_at: string | null;
  revoked_at: string | null;
}

export interface ApiKeyCreateResponse {
  key: string;
  api_key: ApiKeyRecord;
}

export interface McpSnippet {
  client: string;
  transport: "stdio" | "http";
  role: "patient" | "operator";
  snippet: string;
  clients: string;
}

export interface MetricSummary {
  mean: number;
  ci_low: number;
  ci_high: number;
  n: number;
}

export interface ExperimentBest {
  reference_k: number;
  run_id: string;
  metric: string;
  value: number;
}

export interface ExperimentListItem {
  id: string;
  ts: string;
  name: string;
  status: string;
  progress: number;
  summary: { best: ExperimentBest; runs: number } | null;
}

export interface ExperimentRunCell {
  id: string;
  chunking: string;
  analyzer: string;
  retrieval: string;
  rerank: boolean;
  k: number;
  questions: number;
  metrics: Record<string, MetricSummary>;
  per_category: Record<string, Record<string, MetricSummary>>;
  latency_ms: LatencySummary;
}

export interface LatencySummary {
  p50: number;
  p95: number;
}

export interface IndexVariant {
  chunking: string;
  analyzer: string;
  embedder: string;
  profile: string;
  n_documents: number;
  n_chunks: number;
}

export interface ExperimentResult {
  schema_version: string;
  run_id: string;
  ts: string;
  profile: "fake" | "real";
  spec: {
    name: string;
    reference_k: number;
    selection_metric: string;
    categories: string[];
    corpus: string[];
    models: { embeddings: string; reranker: string };
    grid: {
      chunking: string[];
      analyzer: string[];
      retrieval: string[];
      rerank: boolean[];
      k: number[];
    };
  };
  environment: {
    profile: string;
    python: string;
    platform: string;
    created_at: string;
    embeddings: string;
    reranker: string;
    vector_backend: string;
  };
  dataset: { name: string; version: number; sha256: string; n: number };
  index_variants: IndexVariant[];
  runs: ExperimentRunCell[];
  best: ExperimentBest;
  factor_effects: Record<string, Record<string, number>>;
}

export interface ExperimentPresetList {
  items: string[];
}

export interface EvalRunListItem {
  id: string;
  ts: string;
  kind: "quick" | "full";
  profile: string;
  status: string;
  progress: number;
  metrics?: Record<string, MetricSummary>;
}

export interface EvalQuestionResult {
  id: string;
  category: string;
  role: string;
  expected: string;
  observed: string;
  passed: boolean;
  question: string;
  answer: string;
  status: string;
  key_facts_found: string[];
  key_facts_missing: string[];
  must_not_found: string[];
  leak: boolean;
  policy_sentence_ok: boolean;
  policy_violation: boolean;
  gold_chunk_ids: string[];
  retrieved_chunk_ids: string[];
  context_chunk_ids: string[];
  citation_chunk_ids: string[];
  retrieval: Record<string, number>;
  groundedness_supported: number;
  groundedness_total: number;
  citation_accuracy: number;
  latency_ms: number;
  prompt_tokens: number;
  completion_tokens: number;
  notes: string[];
}

export interface EvalReport {
  schema_version: string;
  kind: "quick" | "full";
  profile: "fake" | "real";
  run_id: string;
  ts: string;
  dataset: { name: string; version: number; sha256: string; n: number };
  models: Record<string, string>;
  metrics: Record<string, MetricSummary>;
  per_category: Record<string, { n: number; passed: number; pass_rate: number }>;
  confusion: Record<string, Record<string, number>>;
  latency_ms: LatencySummary;
  tokens: { prompt: number; completion: number };
  questions: EvalQuestionResult[];
  floors: Record<string, number>;
}

export interface ChainStatus {
  ok: boolean;
  events: number;
  first_bad_seq: number | null;
}

export interface AuditEvent {
  seq: number;
  ts: string;
  actor: string;
  event: string;
  subject: string | null;
  data: Record<string, unknown>;
  prev_hash: string;
  hash: string;
}

export interface AuditListResponse {
  items: AuditEvent[];
  total: number;
  chain: ChainStatus;
}

export interface AuditFilters {
  actor?: string;
  event?: string;
  since?: string;
  until?: string;
  limit?: number;
  offset?: number;
}

export interface TraceNode {
  node: string;
  start_ms: number;
  duration_ms: number;
  summary: Record<string, unknown>;
}

export interface TraceRecord {
  id: string;
  ts: string;
  run_id: string;
  role: Role;
  channel: string;
  question_redacted: string;
  status: string;
  duration_ms: number;
  prompt_tokens: number;
  completion_tokens: number;
  data: {
    nodes?: TraceNode[];
    llm_calls?: {
      task: string;
      model: string;
      prompt_tokens: number;
      completion_tokens: number;
      latency_ms: number;
    }[];
    retrieval?: { calls?: Record<string, unknown>[] };
    guard?: GuardOutcome;
    prompt_version?: string;
  };
}

export interface TraceListResponse {
  items: TraceRecord[];
  total: number;
}

export interface JobStatus {
  id: string;
  kind: string;
  status: "running" | "done" | "failed";
  progress: number;
  result: Record<string, unknown> | null;
  error: string | null;
}
