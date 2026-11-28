import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";

import { API_BASE } from "../../api/types";
import { t } from "../../i18n/es-EC";
import { MOCK_API_KEYS, MOCK_MODEL_STATUS, MOCK_SETTINGS } from "../../test/fixtures";
import { demoUser } from "../../test/handlers";
import { renderScreen } from "../../test/render";
import { server } from "../../test/setup";
import { AjustesPage } from "./AjustesPage";

function renderPage() {
  return renderScreen(<AjustesPage />, "/ajustes");
}

function asAdmin() {
  server.use(
    http.get(`${API_BASE}/auth/me`, () =>
      HttpResponse.json({ ...demoUser, name: "admin", role: "admin" }),
    ),
  );
}

describe("AjustesPage", () => {
  it("renders every settings card with the configured values", async () => {
    renderPage();
    expect(await screen.findByText(t("ajustes.model.title"))).toBeInTheDocument();
    expect(screen.getByText(t("ajustes.retrieval.title"))).toBeInTheDocument();
    expect(screen.getByText(t("ajustes.access.title"))).toBeInTheDocument();
    expect(screen.getByText(t("ajustes.policies.title"))).toBeInTheDocument();
    expect(screen.getByText(t("ajustes.data.title"))).toBeInTheDocument();
    expect(screen.getByText(t("ajustes.about.title"))).toBeInTheDocument();
    expect(screen.getByLabelText(t("ajustes.retrieval.chunker"))).toHaveTextContent(
      "Markdown · 600",
    );
    expect(screen.queryByText(MOCK_SETTINGS.values.chunker)).not.toBeInTheDocument();
    expect(screen.getByText("Modelo demo · determinista")).toBeInTheDocument();
    expect(screen.queryByText(/heuristic/)).not.toBeInTheDocument();
    expect(screen.getByLabelText(t("ajustes.retrieval.analyzer"))).toHaveTextContent(
      t("ajustes.retrieval.analyzer.fold_stem"),
    );
    expect(screen.getByText(MOCK_SETTINGS.values.home as string)).toBeInTheDocument();
    expect(screen.getByText(t("ajustes.policies.readOnly"))).toBeInTheDocument();
    expect(screen.getByText(t("ajustes.about.disclaimer"))).toBeInTheDocument();
  });

  it("shows a loading grid while settings load", async () => {
    server.use(
      http.get(`${API_BASE}/settings`, async () => {
        await new Promise((resolve) => setTimeout(resolve, 120));
        return HttpResponse.json(MOCK_SETTINGS);
      }),
    );
    renderPage();
    expect(await screen.findByTestId("ajustes-loading")).toBeInTheDocument();
  });

  it("shows an error banner with retry when settings fail", async () => {
    server.use(
      http.get(`${API_BASE}/settings`, () =>
        HttpResponse.json({ error: { code: "boom", message: "Falló" } }, { status: 500 }),
      ),
    );
    renderPage();
    expect(await screen.findByText(t("ajustes.error"))).toBeInTheDocument();
    expect(screen.getByRole("button", { name: t("common.retry") })).toBeInTheDocument();
  });

  it("tests the chat connection and reports the result", async () => {
    let target = "";
    server.use(
      http.post(`${API_BASE}/settings/test-connection`, async ({ request }) => {
        target = ((await request.json()) as { target: string }).target;
        return HttpResponse.json({ ok: true, detail: "fake", latency_ms: 3 });
      }),
    );
    renderPage();
    await userEvent.click(
      await screen.findByRole("button", { name: t("ajustes.model.testChat") }),
    );
    expect(await screen.findByTestId("toast")).toHaveTextContent(
      t("ajustes.model.testOk", { detail: "fake", latency: 3 }),
    );
    expect(target).toBe("chat");
  });

  it("saves the OpenAI key write-only and shows the configured badge", async () => {
    asAdmin();
    let saved = "";
    server.use(
      http.put(`${API_BASE}/settings/openai-key`, async ({ request }) => {
        saved = ((await request.json()) as { api_key: string }).api_key;
        return HttpResponse.json({ configured: true, source: "file" });
      }),
    );
    renderPage();
    const input = await screen.findByLabelText(t("ajustes.model.openaiKey"));
    await userEvent.type(input, "sk-test-secret-value");
    await userEvent.click(screen.getByRole("button", { name: t("ajustes.model.saveKey") }));
    expect(await screen.findByText(t("ajustes.model.configured", { source: "archivo" }))).toBeInTheDocument();
    expect(saved).toBe("sk-test-secret-value");
    expect(input).toHaveValue("");
    expect(document.body.textContent).not.toContain("sk-test-secret-value");
  });

  it("persists retrieval defaults through the settings endpoint", async () => {
    asAdmin();
    let patch: Record<string, unknown> = {};
    server.use(
      http.put(`${API_BASE}/settings`, async ({ request }) => {
        patch = (await request.json()) as Record<string, unknown>;
        return HttpResponse.json({
          ...MOCK_SETTINGS,
          values: { ...MOCK_SETTINGS.values, ...patch },
        });
      }),
    );
    renderPage();
    const k = await screen.findByLabelText(t("ajustes.retrieval.k"));
    await userEvent.clear(k);
    await userEvent.type(k, "7");
    await userEvent.click(screen.getByRole("button", { name: t("ajustes.retrieval.save") }));
    await waitFor(() => expect(patch.k).toBe(7));
    expect(patch.retrieval_mode).toBe("hybrid");
    expect(await screen.findByTestId("toast")).toHaveTextContent(t("ajustes.retrieval.saved"));
  });

  it("creates an API key and shows it exactly once", async () => {
    asAdmin();
    let created: Record<string, unknown> = {};
    server.use(
      http.post(`${API_BASE}/api-keys`, async ({ request }) => {
        created = (await request.json()) as Record<string, unknown>;
        return HttpResponse.json(
          {
            key: "ckr_once_only_secret",
            api_key: { ...MOCK_API_KEYS[0], id: "key-9", name: String(created.name) },
          },
          { status: 201 },
        );
      }),
    );
    renderPage();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: t("ajustes.access.create") }));
    const dialog = await screen.findByRole("dialog");
    await user.type(within(dialog).getByLabelText(/Nombre de la clave/), "CI pipeline");
    await user.click(within(dialog).getByRole("button", { name: t("ajustes.access.createSubmit") }));
    expect(await screen.findByTestId("created-api-key")).toHaveTextContent("ckr_once_only_secret");
    expect(created).toMatchObject({ name: "CI pipeline", role: "operator" });
    await user.click(screen.getByRole("button", { name: t("common.close") }));
    await waitFor(() =>
      expect(screen.queryByTestId("created-api-key")).not.toBeInTheDocument(),
    );
    expect(screen.queryByText("ckr_once_only_secret")).not.toBeInTheDocument();
  });

  it("copies an MCP snippet to the clipboard", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      value: { writeText },
      configurable: true,
    });
    renderPage();
    const snippet = await screen.findByTestId("mcp-snippet");
    await within(snippet).findByText(/clinica-ceibo/);
    expect(snippet).toHaveTextContent("clinica-ceibo");
    await userEvent.click(screen.getByRole("button", { name: t("ajustes.access.mcpCopy") }));
    await waitFor(() => expect(writeText).toHaveBeenCalled());
    expect(await screen.findByTestId("toast")).toHaveTextContent(t("ajustes.access.mcpCopied"));
  });

  it("downloads the reranker through a job and shows progress", async () => {
    asAdmin();
    let polls = 0;
    server.use(
      http.get(`${API_BASE}/models/status`, () =>
        HttpResponse.json({
          ...MOCK_MODEL_STATUS,
          reranker: { provider: "onnx", downloaded: false, bytes: 0, variant: "avx2" },
        }),
      ),
      http.post(`${API_BASE}/models/reranker/pull`, () =>
        HttpResponse.json({ job_id: "job-reranker" }, { status: 202 }),
      ),
      http.get(`${API_BASE}/jobs/:jobId`, () => {
        polls += 1;
        return HttpResponse.json({
          id: "job-reranker",
          kind: "model.pull",
          status: polls < 2 ? "running" : "done",
          progress: polls < 2 ? 0.5 : 1,
          result: null,
          error: null,
        });
      }),
    );
    renderPage();
    await userEvent.click(
      await screen.findByRole("button", { name: t("ajustes.retrieval.download") }),
    );
    await waitFor(() =>
      expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "50"),
    );
    await waitFor(() => {
      const toasts = screen.getAllByTestId("toast");
      expect(toasts.at(-1)!).toHaveTextContent(t("ajustes.retrieval.downloaded"));
    });
  });

  it("renders admin write controls only for admins", async () => {
    renderPage();
    expect(await screen.findByText(t("ajustes.model.title"))).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: t("ajustes.access.create") })).not.toBeInTheDocument();
    expect(screen.getByLabelText(t("ajustes.model.chatProvider"))).toBeDisabled();
    expect(screen.getByLabelText(t("ajustes.model.openaiKey"))).toBeDisabled();
  });

  it("lists API keys in the access table", async () => {
    renderPage();
    const table = await screen.findByRole("region", { name: t("ajustes.access.keys") });
    expect(await within(table).findByText(MOCK_API_KEYS[0]!.name)).toBeInTheDocument();
    expect(within(table).getByText("ckr_demo…")).toBeInTheDocument();
  });
});
