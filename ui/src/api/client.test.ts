import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";

import { server } from "../test/setup";
import { ApiError, createApiClient } from "./client";
import { API_BASE } from "./types";

describe("API client", () => {
  it("sends the CSRF token on unsafe methods", async () => {
    let csrf: string | null = null;
    let contentType: string | null = null;
    server.use(
      http.post(`${API_BASE}/query`, async ({ request }) => {
        csrf = request.headers.get("x-csrf-token");
        contentType = request.headers.get("content-type");
        return HttpResponse.json({ run_id: "r1", status: "answered", text: "ok" });
      }),
    );
    const client = createApiClient({ getCsrfToken: () => "csrf-123" });
    await client.query({ question: "¿Horario?" });
    expect(csrf).toBe("csrf-123");
    expect(contentType).toContain("application/json");
  });

  it("does not send a CSRF token on safe methods", async () => {
    let csrf: string | null = "unset";
    server.use(
      http.get(`${API_BASE}/health`, ({ request }) => {
        csrf = request.headers.get("x-csrf-token");
        return HttpResponse.json({ status: "ok", version: "0.1.0" });
      }),
    );
    const client = createApiClient({ getCsrfToken: () => "csrf-123" });
    await client.health();
    expect(csrf).toBeNull();
  });

  it("calls onUnauthorized and throws on 401", async () => {
    server.use(
      http.get(`${API_BASE}/documents`, () => new HttpResponse(null, { status: 401 })),
    );
    const onUnauthorized = vi.fn();
    const client = createApiClient({ onUnauthorized });
    await expect(client.request("/documents")).rejects.toMatchObject({ status: 401 });
    expect(onUnauthorized).toHaveBeenCalledOnce();
  });

  it("does not redirect when login is rejected", async () => {
    const onUnauthorized = vi.fn();
    const client = createApiClient({ onUnauthorized });
    await expect(client.login("recepcion", "bad")).rejects.toBeInstanceOf(ApiError);
    expect(onUnauthorized).not.toHaveBeenCalled();
  });

  it("normalises the D24 error envelope", async () => {
    server.use(
      http.get(`${API_BASE}/documents`, () =>
        HttpResponse.json(
          { error: { code: "not_found", message: "Documento no encontrado.", detail: { id: "x" } } },
          { status: 404 },
        ),
      ),
    );
    const client = createApiClient();
    const error = await client.request("/documents").catch((caught: unknown) => caught);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({
      status: 404,
      code: "not_found",
      message: "Documento no encontrado.",
      detail: { id: "x" },
    });
  });

  it("falls back to a readable message when the body is not JSON", async () => {
    server.use(
      http.get(`${API_BASE}/documents`, () => new HttpResponse("boom", { status: 500 })),
    );
    const client = createApiClient();
    const error = await client.request("/documents").catch((caught: unknown) => caught);
    expect(error).toMatchObject({ status: 500, code: "http_500" });
  });
});
