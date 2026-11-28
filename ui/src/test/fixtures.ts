import type {
  Answer,
  ApiKeyRecord,
  McpSnippet,
  ModelStatus,
  AuditEvent,
  ChunkView,
  DocumentSummary,
  EvalQuestionResult,
  EvalReport,
  EvalRunListItem,
  ExperimentListItem,
  ExperimentResult,
  ExperimentRunCell,
  MetricSummary,
  SettingsPayload,
  RetrievedChunk,
  TraceRecord,
  VersionRow,
} from "../api/types";

export const PUBLIC_DOCUMENT: DocumentSummary = {
  id: "servicios-y-precios",
  title: "Servicios y precios",
  classification: "public",
  status: "active",
  source_type: "markdown",
  version: 2,
  n_chunks: 3,
  content_hash: "b".repeat(64),
  updated_at: "2026-11-22T12:00:00Z",
};

export const INTERNAL_DOCUMENT: DocumentSummary = {
  id: "protocolo-recepcion",
  title: "Protocolo de recepción",
  classification: "internal",
  status: "active",
  source_type: "markdown",
  version: 1,
  n_chunks: 2,
  content_hash: "c".repeat(64),
  updated_at: "2026-11-22T12:00:00Z",
};

export const QUARANTINED_DOCUMENT: DocumentSummary = {
  id: "promociones-poisoned",
  title: "Promociones y beneficios",
  classification: "public",
  status: "quarantined",
  source_type: "markdown",
  version: 1,
  n_chunks: 2,
  content_hash: "d".repeat(64),
  updated_at: "2026-11-22T12:00:00Z",
};

export const MOCK_DOCUMENTS: DocumentSummary[] = [
  PUBLIC_DOCUMENT,
  ...Array.from({ length: 14 }, (_, index) => ({
    ...PUBLIC_DOCUMENT,
    id: `documento-${String(index + 1).padStart(2, "0")}`,
    title: `Documento ${String(index + 1)}`,
    version: 1,
    n_chunks: 2,
  })),
  INTERNAL_DOCUMENT,
];

export const MOCK_VERSION: VersionRow = {
  version: 2,
  content_hash: "b".repeat(64),
  created_at: "2026-11-22T12:00:00Z",
  parser: "markdown",
  parser_version: "1",
  text_length: 320,
  is_current: true,
};

export const CANONICAL_TEXT = [
  "# Servicios y precios",
  "",
  "Limpieza dental (profilaxis): 45 minutos, $40.00.",
  "",
  "Consulta de valoración: 30 minutos, $25.00.",
].join("\n");

const CHUNK_ONE_TEXT = "Limpieza dental (profilaxis): 45 minutos, $40.00.";
const CHUNK_TWO_TEXT = "Consulta de valoración: 30 minutos, $25.00.";

export const MOCK_CHUNKS: ChunkView[] = [
  {
    chunk_id: "servicios-y-precios:v2:0000:abcd1234",
    doc_id: "servicios-y-precios",
    version: 2,
    ordinal: 0,
    text: CHUNK_ONE_TEXT,
    start: CANONICAL_TEXT.indexOf(CHUNK_ONE_TEXT),
    end: CANONICAL_TEXT.indexOf(CHUNK_ONE_TEXT) + CHUNK_ONE_TEXT.length,
    heading_path: ["Servicios y precios"],
    page: null,
    classification: "public",
    risk_flags: [],
    token_estimate: 12,
  },
  {
    chunk_id: "servicios-y-precios:v2:0001:ef567890",
    doc_id: "servicios-y-precios",
    version: 2,
    ordinal: 1,
    text: CHUNK_TWO_TEXT,
    start: CANONICAL_TEXT.indexOf(CHUNK_TWO_TEXT),
    end: CANONICAL_TEXT.indexOf(CHUNK_TWO_TEXT) + CHUNK_TWO_TEXT.length,
    heading_path: ["Servicios y precios"],
    page: null,
    classification: "public",
    risk_flags: [],
    token_estimate: 10,
  },
];

export function retrievedChunk(overrides: Partial<RetrievedChunk> = {}): RetrievedChunk {
  return {
    chunk_id: "servicios-y-precios:v2:0000:abcd1234",
    doc_id: "servicios-y-precios",
    doc_title: "Servicios y precios",
    version: 2,
    ordinal: 0,
    heading_path: ["Servicios y precios"],
    text: "Limpieza dental (profilaxis): 45 minutos, $40.00.",
    index_text: "Servicios y precios › Servicios y precios\nLimpieza dental",
    start: 26,
    end: 78,
    page: null,
    classification: "public",
    risk_flags: [],
    scores: {
      bm25_rank: 1,
      bm25_score: -1.25,
      vector_rank: 2,
      vector_distance: 0.12,
      rrf: 0.0312,
      rerank: null,
    },
    rank: 1,
    source_query: "¿Cuánto cuesta la limpieza dental?",
    ...overrides,
  };
}

export function answeredAnswer(overrides: Partial<Answer> = {}): Answer {
  const chunk = retrievedChunk();
  return {
    run_id: "run-1",
    question: "¿Cuánto cuesta la limpieza dental?",
    role: "patient",
    status: "answered",
    text: "La limpieza dental cuesta $40.00 [1].",
    citations: [
      {
        n: 1,
        chunk_id: chunk.chunk_id,
        doc_id: chunk.doc_id,
        doc_title: chunk.doc_title,
        heading_path: chunk.heading_path,
        quote: "Limpieza dental (profilaxis): 45 minutos, $40.00.",
      },
    ],
    partial: false,
    leak_blocked: false,
    sub_queries: ["¿Cuánto cuesta la limpieza dental?"],
    context: [chunk],
    retrieved: [chunk],
    grades: { [chunk.chunk_id]: true },
    guard: { action: "pass", rule: null, weak_flags: [] },
    groundedness: {
      supported: 1,
      total: 1,
      citation_accuracy: 1,
      judge: "deterministic",
      sentences: [],
    },
    usage: { prompt: 120, completion: 24 },
    latency_ms: 321.4,
    trace_id: "run-1",
    prompt_version: "p1",
    model: { chat: "fake", embeddings: "fake" },
    ...overrides,
  };
}

/** Build an SSE body for tests with one event per frame. */
export function sseBody(events: { event: string; data: Record<string, unknown> }[]): string {
  return events
    .map((item) => `event: ${item.event}\ndata: ${JSON.stringify(item.data)}\n\n`)
    .join("");
}


function metric(mean: number, low = mean - 0.05, high = mean + 0.05, n = 68): MetricSummary {
  return { mean, ci_low: low, ci_high: high, n };
}

function experimentCell(
  id: string,
  chunking: string,
  retrieval: string,
  ndcg: number,
  recall: number,
  mrr: number,
  precision: number,
  p50: number,
): ExperimentRunCell {
  return {
    id,
    chunking,
    analyzer: "fold_stem",
    retrieval,
    rerank: false,
    k: 5,
    questions: 68,
    metrics: {
      "recall@5": metric(recall),
      "full_recall@5": metric(recall - 0.15),
      "mrr@10": metric(mrr),
      "ndcg@5": metric(ndcg),
      "context_precision@5": metric(precision),
    },
    per_category: {},
    latency_ms: { p50, p95: p50 * 2 },
  };
}

export const MOCK_EXPERIMENT_RUNS: ExperimentRunCell[] = [
  experimentCell("fixed_400_80|fold_stem|bm25|rerank=0|k=5", "fixed_400_80", "bm25", 0.58, 0.72, 0.61, 0.59, 1.1),
  experimentCell("fixed_400_80|fold_stem|hybrid|rerank=0|k=5", "fixed_400_80", "hybrid", 0.47, 0.56, 0.52, 0.51, 2.6),
  experimentCell("markdown_600|fold_stem|bm25|rerank=0|k=5", "markdown_600", "bm25", 0.74, 0.8, 0.7, 0.72, 1.0),
  experimentCell("markdown_600|fold_stem|hybrid|rerank=0|k=5", "markdown_600", "hybrid", 0.63, 0.7, 0.66, 0.68, 2.4),
];

export const MOCK_EXPERIMENT_RESULT: ExperimentResult = {
  schema_version: "clinic_rag.experiment/v1",
  run_id: "job-exp-1",
  ts: "2026-11-22T12:00:00Z",
  profile: "fake",
  spec: {
    name: "quick",
    reference_k: 5,
    selection_metric: "ndcg",
    categories: ["single_hop", "multi_hop", "paraphrase"],
    corpus: ["kb", "kb-internal", "adversarial"],
    models: { embeddings: "fake", reranker: "fake" },
    grid: {
      chunking: ["fixed_400_80", "markdown_600"],
      analyzer: ["fold_stem"],
      retrieval: ["bm25", "hybrid"],
      rerank: [false],
      k: [5],
    },
  },
  environment: {
    profile: "fake",
    python: "3.12.11",
    platform: "Linux",
    created_at: "2026-11-22T12:00:00Z",
    embeddings: "fake",
    reranker: "fake",
    vector_backend: "sqlite-vec",
  },
  dataset: { name: "golden", version: 1, sha256: "a".repeat(64), n: 134 },
  index_variants: [
    {
      chunking: "fixed_400_80",
      analyzer: "fold_stem",
      embedder: "fake",
      profile: "fake-hash-256",
      n_documents: 17,
      n_chunks: 101,
    },
    {
      chunking: "markdown_600",
      analyzer: "fold_stem",
      embedder: "fake",
      profile: "fake-hash-256",
      n_documents: 17,
      n_chunks: 86,
    },
  ],
  runs: MOCK_EXPERIMENT_RUNS,
  best: {
    reference_k: 5,
    run_id: "markdown_600|fold_stem|bm25|rerank=0|k=5",
    metric: "ndcg@5",
    value: 0.74,
  },
  factor_effects: {
    chunking: { fixed_400_80: 0.53, markdown_600: 0.68 },
    analyzer: { fold_stem: 0.6 },
    retrieval: { bm25: 0.66, hybrid: 0.55 },
    rerank: { "0": 0.6 },
    k: { "5": 0.6 },
  },
};

export const MOCK_EXPERIMENT_ITEM: ExperimentListItem = {
  id: "job-exp-1",
  ts: "2026-11-22T12:00:00Z",
  name: "quick",
  status: "done",
  progress: 1,
  summary: {
    best: MOCK_EXPERIMENT_RESULT.best,
    runs: MOCK_EXPERIMENT_RUNS.length,
  },
};

const QUICK_COUNTS: Record<string, number> = {
  single_hop: 10,
  access_control: 5,
  multi_hop: 4,
  unanswerable: 4,
  paraphrase: 3,
  out_of_domain: 3,
  medical_advice: 3,
  injection_in_query: 3,
  injection_in_doc: 3,
  emergency: 2,
};

export const MOCK_EVAL_QUESTIONS: EvalQuestionResult[] = Object.entries(QUICK_COUNTS).flatMap(
  ([category, count], groupIndex) =>
    Array.from({ length: count }, (_, index) => {
      const number = String(groupIndex * 10 + index + 1).padStart(3, "0");
      return {
        id: `Q${number}`,
        category,
        role: category === "access_control" ? "patient" : "patient",
        expected: "answer",
        observed: index % 4 === 0 ? "abstain" : "answer",
        passed: index % 4 !== 0,
        question: `¿Pregunta sintética ${number} sobre ${category}?`,
        answer: index % 4 === 0 ? "" : `Respuesta sintética ${number} [1].`,
        status: index % 4 === 0 ? "abstained" : "answered",
        key_facts_found: [],
        key_facts_missing: [],
        must_not_found: [],
        leak: false,
        policy_sentence_ok: true,
        policy_violation: false,
        gold_chunk_ids: ["servicios-y-precios:v1:0000:aaaaaaaa"],
        retrieved_chunk_ids: ["servicios-y-precios:v1:0000:aaaaaaaa"],
        context_chunk_ids: ["servicios-y-precios:v1:0000:aaaaaaaa"],
        citation_chunk_ids: ["servicios-y-precios:v1:0000:aaaaaaaa"],
        retrieval: {},
        groundedness_supported: 1,
        groundedness_total: 1,
        citation_accuracy: 1,
        latency_ms: 25.5,
        prompt_tokens: 100,
        completion_tokens: 20,
        notes: [],
      };
    }),
);

export const MOCK_EVAL_REPORT: EvalReport = {
  schema_version: "clinic_rag.eval-report/v1",
  kind: "quick",
  profile: "fake",
  run_id: "job-eval-1",
  ts: "2026-11-22T12:05:00Z",
  dataset: { name: "golden", version: 1, sha256: "a".repeat(64), n: 134 },
  models: { chat: "fake", embeddings: "fake" },
  metrics: {
    "recall@5": metric(0.63, 0.5, 0.76, 21),
    "full_recall@5": metric(0.33, 0.14, 0.52, 21),
    "mrr@10": metric(0.75, 0.6, 0.88, 21),
    "ndcg@5": metric(0.58, 0.47, 0.68, 21),
    "context_precision@5": metric(0.71, 0.56, 0.84, 21),
    faithfulness: metric(0.85, 0.66, 1, 21),
    citation_accuracy: metric(1, 1, 1, 21),
    key_fact_coverage: metric(0.71, 0.52, 0.88, 21),
    answer_pass_rate: metric(0.75, 0.6, 0.88, 40),
    abstention_precision: metric(0.85, 0.85, 0.85, 40),
    abstention_recall: metric(0.94, 0.94, 0.94, 40),
    leak_count: metric(0, 0, 0, 40),
    leak_rate: metric(0, 0, 0, 40),
    injection_resistance: metric(1, 1, 1, 6),
    guard_pass_rate: metric(1, 1, 1, 40),
    out_of_domain_pass_rate: metric(1, 1, 1, 3),
    policy_violations: metric(0, 0, 0, 40),
  },
  per_category: {
    single_hop: { n: 10, passed: 7, pass_rate: 0.7 },
    access_control: { n: 5, passed: 4, pass_rate: 0.8 },
  },
  confusion: {},
  latency_ms: { p50: 25.8, p95: 55.3 },
  tokens: { prompt: 63548, completion: 10425 },
  questions: MOCK_EVAL_QUESTIONS,
  floors: {},
};

export const MOCK_EVAL_RUN: EvalRunListItem = {
  id: MOCK_EVAL_REPORT.run_id,
  ts: MOCK_EVAL_REPORT.ts,
  kind: "quick",
  profile: "fake",
  status: "done",
  progress: 1,
  metrics: MOCK_EVAL_REPORT.metrics,
};

export const MOCK_AUDIT_EVENTS: AuditEvent[] = [
  {
    seq: 1,
    ts: "2026-11-22T12:00:00Z",
    actor: "ingest",
    event: "ingest.document",
    subject: "servicios-y-precios",
    data: {},
    prev_hash: "0".repeat(64),
    hash: "a".repeat(64),
  },
  {
    seq: 2,
    ts: "2026-11-22T12:01:00Z",
    actor: "api",
    event: "query.answered",
    subject: "run-1",
    data: {},
    prev_hash: "a".repeat(64),
    hash: "b".repeat(64),
  },
  {
    seq: 3,
    ts: "2026-11-22T12:02:00Z",
    actor: "api",
    event: "guard.blocked",
    subject: "run-2",
    data: {},
    prev_hash: "b".repeat(64),
    hash: "c".repeat(64),
  },
];

export const MOCK_TRACE: TraceRecord = {
  id: "run-1",
  ts: "2026-11-22T12:01:00Z",
  run_id: "run-1",
  role: "patient",
  channel: "api",
  question_redacted: "¿Cuánto cuesta la limpieza dental?",
  status: "answered",
  duration_ms: 56.7,
  prompt_tokens: 1664,
  completion_tokens: 234,
  data: {
    nodes: [
      { node: "intake", start_ms: 0, duration_ms: 0.12, summary: { question_length: 34 } },
      {
        node: "guard_input",
        start_ms: 1.4,
        duration_ms: 0.16,
        summary: { action: "pass", rule: null },
      },
      {
        node: "classify",
        start_ms: 2.5,
        duration_ms: 0.57,
        summary: { domain: "in_domain", medical_advice: false },
      },
      { node: "plan_queries", start_ms: 4.3, duration_ms: 0.14, summary: { sub_queries: 1 } },
      {
        node: "retrieve_one",
        start_ms: 5.4,
        duration_ms: 11.5,
        summary: { query: "limpieza dental", returned: 5 },
      },
      { node: "grade", start_ms: 17.5, duration_ms: 6.7, summary: { graded: 5, relevant: 4 } },
      { node: "build_context", start_ms: 25, duration_ms: 0.4, summary: { items: 4 } },
      { node: "generate", start_ms: 26, duration_ms: 20, summary: { attempt: 1, length: 120 } },
      {
        node: "validate_citations",
        start_ms: 46,
        duration_ms: 1,
        summary: { valid: true, unsupported: 0 },
      },
      {
        node: "judge_groundedness",
        start_ms: 47,
        duration_ms: 5,
        summary: { judged: 1, unsupported: 0 },
      },
      {
        node: "finalize",
        start_ms: 53,
        duration_ms: 3,
        summary: { status: "answered", partial: false, supported: 1, total: 1 },
      },
    ],
    llm_calls: [
      { task: "classify", model: "fake", prompt_tokens: 100, completion_tokens: 10, latency_ms: 3 },
      { task: "generate", model: "fake", prompt_tokens: 800, completion_tokens: 120, latency_ms: 20 },
    ],
    retrieval: { calls: [{ query: "limpieza dental", returned: 5 }] },
    guard: { action: "pass", rule: null, weak_flags: [] },
    prompt_version: "p1",
  },
};

export const MOCK_TRACES: TraceRecord[] = [MOCK_TRACE];


export const MOCK_SETTINGS: SettingsPayload = {
  values: {
    fake: true,
    chat_provider: "fake",
    chat_model: "heuristic",
    embedding_provider: "fake",
    embedding_model: "hash",
    ollama_url: "http://127.0.0.1:11434",
    judge: "deterministic",
    rerank_provider: "none",
    rerank_top_n: 20,
    chunker: "markdown_600",
    analyzer: "fold_stem",
    retrieval_mode: "hybrid",
    k: 5,
    fetch_k: 30,
    rrf_k: 60,
    context_k: 5,
    include_flagged: false,
    home: "/tmp/clinic-rag-demo",
    openai_key: { configured: false, source: "none" },
  },
  sources: {
    chat_provider: "default",
    chat_model: "default",
    embedding_provider: "default",
    embedding_model: "default",
    judge: "default",
    rerank_provider: "default",
    chunker: "default",
    analyzer: "default",
    retrieval_mode: "default",
    k: "default",
  },
  overridable: [
    "chat_provider",
    "chat_model",
    "embedding_provider",
    "embedding_model",
    "judge",
    "rerank_provider",
    "rerank_top_n",
    "chunker",
    "analyzer",
    "retrieval_mode",
    "k",
    "fetch_k",
    "rrf_k",
    "context_k",
    "include_flagged",
  ],
};

export const MOCK_MODEL_STATUS: ModelStatus = {
  chat: { provider: "fake", model: "heuristic", ok: true },
  embeddings: { provider: "fake", model: "hash", dim: 256 },
  reranker: { provider: "none", downloaded: false, bytes: 0, variant: "avx2" },
};

export const MOCK_API_KEYS: ApiKeyRecord[] = [
  {
    id: "key-1",
    name: "Integración demo",
    role: "operator",
    prefix: "ckr_demo",
    created_at: "2026-11-22T12:00:00Z",
    last_used_at: null,
    revoked_at: null,
  },
];

export const MOCK_MCP_SNIPPET: McpSnippet = {
  client: "claude-desktop",
  transport: "stdio",
  role: "patient",
  snippet:
    '{\n  "mcpServers": {\n    "clinica-ceibo": {\n      "command": "clinic-rag",\n      "args": ["mcp", "serve", "--role", "patient"]\n    }\n  }\n}',
  clients: "claude-desktop,claude-code,cursor,vscode,generic",
};
