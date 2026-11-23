import { http, HttpResponse } from "msw";

import { API_BASE } from "../api/types";
import type { CurrentUser, ReadyResponse } from "../api/types";
import {
  CANONICAL_TEXT,
  MOCK_AUDIT_EVENTS,
  MOCK_CHUNKS,
  MOCK_DOCUMENTS,
  MOCK_EVAL_REPORT,
  MOCK_EVAL_RUN,
  MOCK_API_KEYS,
  MOCK_EXPERIMENT_ITEM,
  MOCK_EXPERIMENT_RESULT,
  MOCK_MCP_SNIPPET,
  MOCK_MODEL_STATUS,
  MOCK_SETTINGS,
  MOCK_TRACES,
  MOCK_VERSION,
  PUBLIC_DOCUMENT,
} from "./fixtures";

export const demoUser: CurrentUser = {
  kind: "session",
  name: "recepcion",
  role: "recepcion",
  retrieval_roles: ["patient", "operator"],
  csrf_token: "test-csrf",
};

export const readyPayload: ReadyResponse = {
  ready: true,
  db: true,
  migrations: true,
  vector_backend: "sqlite-vec",
  embeddings: { provider: "fake", model: "hash", dim: 256, missing: 0 },
  chat: { provider: "fake", model: "heuristic", ok: true },
  reranker: { provider: "none", ready: false },
  ui_built: true,
  documents: 16,
  chunks: 86,
};

export const handlers = [
  http.get(`${API_BASE}/health`, () => HttpResponse.json({ status: "ok", version: "0.1.0" })),
  http.get(`${API_BASE}/ready`, () => HttpResponse.json(readyPayload)),
  http.get(`${API_BASE}/models/status`, () => HttpResponse.json(MOCK_MODEL_STATUS)),
  http.get(`${API_BASE}/settings`, () => HttpResponse.json(MOCK_SETTINGS)),
  http.put(`${API_BASE}/settings`, async ({ request }) => {
    const body = (await request.json()) as Record<string, unknown>;
    return HttpResponse.json({
      ...MOCK_SETTINGS,
      values: { ...MOCK_SETTINGS.values, ...body },
      sources: { ...MOCK_SETTINGS.sources, ...Object.fromEntries(Object.keys(body).map((key) => [key, "db"])) },
    });
  }),
  http.put(`${API_BASE}/settings/openai-key`, () =>
    HttpResponse.json({ configured: true, source: "file" }),
  ),
  http.post(`${API_BASE}/settings/test-connection`, () =>
    HttpResponse.json({ ok: true, detail: "fake", latency_ms: 0 }),
  ),
  http.get(`${API_BASE}/api-keys`, () =>
    HttpResponse.json({ items: MOCK_API_KEYS, total: MOCK_API_KEYS.length }),
  ),
  http.post(`${API_BASE}/api-keys`, async ({ request }) => {
    const body = (await request.json()) as { name: string; role: "patient" | "operator" };
    return HttpResponse.json(
      {
        key: "ckr_test_secret_value",
        api_key: {
          ...MOCK_API_KEYS[0],
          id: "key-2",
          name: body.name,
          role: body.role,
          prefix: "ckr_test",
        },
      },
      { status: 201 },
    );
  }),
  http.delete(`${API_BASE}/api-keys/:keyId`, () => new HttpResponse(null, { status: 204 })),
  http.post(`${API_BASE}/models/reranker/pull`, () =>
    HttpResponse.json({ job_id: "job-reranker" }, { status: 202 }),
  ),
  http.get(`${API_BASE}/mcp/snippets`, ({ request }) => {
    const url = new URL(request.url);
    return HttpResponse.json({
      ...MOCK_MCP_SNIPPET,
      client: url.searchParams.get("client") ?? "claude-desktop",
      transport: url.searchParams.get("transport") ?? "stdio",
      role: url.searchParams.get("role") ?? "patient",
    });
  }),
  http.get(`${API_BASE}/auth/me`, () => HttpResponse.json(demoUser)),
  http.post(`${API_BASE}/auth/logout`, () => new HttpResponse(null, { status: 204 })),
  http.get(`${API_BASE}/documents`, () =>
    HttpResponse.json({ items: MOCK_DOCUMENTS, total: MOCK_DOCUMENTS.length }),
  ),
  http.get(`${API_BASE}/documents/:docId`, ({ params }) => {
    const summary = MOCK_DOCUMENTS.find((item) => item.id === params.docId) ?? PUBLIC_DOCUMENT;
    return HttpResponse.json({ ...summary, canonical_text: CANONICAL_TEXT, metadata: {} });
  }),
  http.get(`${API_BASE}/documents/:docId/versions`, () =>
    HttpResponse.json({ items: [MOCK_VERSION], total: 1 }),
  ),
  http.get(`${API_BASE}/documents/:docId/chunks`, () =>
    HttpResponse.json({ items: MOCK_CHUNKS, total: MOCK_CHUNKS.length }),
  ),
  http.post(`${API_BASE}/documents`, () =>
    HttpResponse.json({
      doc_id: "subido",
      action: "added",
      version: 1,
      n_chunks: 2,
      warnings: [],
      risk_flags: [],
    }),
  ),
  http.post(`${API_BASE}/documents/:docId/reingest`, () =>
    HttpResponse.json({
      doc_id: "servicios-y-precios",
      action: "updated",
      version: 3,
      n_chunks: 2,
      warnings: [],
      risk_flags: [],
    }),
  ),
  http.post(`${API_BASE}/documents/:docId/release`, () =>
    HttpResponse.json({
      doc_id: "promociones-poisoned",
      action: "added",
      version: 1,
      n_chunks: 2,
      warnings: [],
      risk_flags: ["prompt_injection"],
    }),
  ),
  http.delete(`${API_BASE}/documents/:docId`, () => new HttpResponse(null, { status: 204 })),
  http.post(`${API_BASE}/index/embed`, () => HttpResponse.json({ job_id: "job-1" })),
  http.get(`${API_BASE}/experiments/presets`, () =>
    HttpResponse.json({ items: ["quick", "default", "analyzer"] }),
  ),
  http.get(`${API_BASE}/experiments`, () =>
    HttpResponse.json({ items: [MOCK_EXPERIMENT_ITEM], total: 1 }),
  ),
  http.get(`${API_BASE}/experiments/:experimentId`, () =>
    HttpResponse.json(MOCK_EXPERIMENT_RESULT),
  ),
  http.post(`${API_BASE}/experiments`, () =>
    HttpResponse.json({ job_id: "job-exp-2", experiment_id: "job-exp-2" }, { status: 202 }),
  ),
  http.get(`${API_BASE}/eval/runs`, () =>
    HttpResponse.json({ items: [MOCK_EVAL_RUN], total: 1 }),
  ),
  http.get(`${API_BASE}/eval/runs/:runId`, () => HttpResponse.json(MOCK_EVAL_REPORT)),
  http.post(`${API_BASE}/eval/runs`, () =>
    HttpResponse.json({ job_id: "job-eval-2", run_id: "job-eval-2" }, { status: 202 }),
  ),
  http.get(`${API_BASE}/jobs/:jobId`, ({ params }) =>
    HttpResponse.json({
      id: params.jobId,
      kind: "eval.run",
      status: "done",
      progress: 1,
      result: null,
      error: null,
    }),
  ),
  http.get(`${API_BASE}/audit`, () =>
    HttpResponse.json({
      items: MOCK_AUDIT_EVENTS,
      total: MOCK_AUDIT_EVENTS.length,
      chain: { ok: true, events: MOCK_AUDIT_EVENTS.length, first_bad_seq: null },
    }),
  ),
  http.get(`${API_BASE}/audit/verify`, () =>
    HttpResponse.json({ ok: true, events: MOCK_AUDIT_EVENTS.length, first_bad_seq: null }),
  ),
  http.get(`${API_BASE}/traces`, () =>
    HttpResponse.json({ items: MOCK_TRACES, total: MOCK_TRACES.length }),
  ),
  http.get(`${API_BASE}/traces/:traceId`, () => HttpResponse.json(MOCK_TRACES[0])),
  http.post(`${API_BASE}/auth/login`, async ({ request }) => {
    const body = (await request.json()) as { username: string; password: string };
    if (body.password !== "correct-password") {
      return HttpResponse.json(
        { error: { code: "invalid_credentials", message: "Usuario o contraseña incorrectos." } },
        { status: 401 },
      );
    }
    return HttpResponse.json({ user: { username: body.username, role: "recepcion" }, csrf_token: "csrf-1" });
  }),
];
