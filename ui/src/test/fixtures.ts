import type {
  Answer,
  ChunkView,
  DocumentSummary,
  RetrievedChunk,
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
