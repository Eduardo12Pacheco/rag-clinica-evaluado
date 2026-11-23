import { http, HttpResponse } from "msw";

import { API_BASE } from "../api/types";
import type { CurrentUser, ReadyResponse } from "../api/types";
import {
  CANONICAL_TEXT,
  MOCK_CHUNKS,
  MOCK_DOCUMENTS,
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
  http.get(`${API_BASE}/models/status`, () =>
    HttpResponse.json({
      chat: { provider: "fake", model: "heuristic", ok: true },
      embeddings: { provider: "fake", model: "hash", dim: 256 },
      reranker: { provider: "none", downloaded: false, bytes: 0, variant: "int8" },
    }),
  ),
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
