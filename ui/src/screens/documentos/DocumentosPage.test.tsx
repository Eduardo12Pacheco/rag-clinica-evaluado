import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { MemoryRouter } from "react-router";
import { describe, expect, it, vi } from "vitest";

import { API_BASE } from "../../api/types";
import { ToastProvider } from "../../components/ui/Toast";
import { TooltipProvider } from "../../components/ui/Tooltip";
import { t } from "../../i18n/es-EC";
import { AppRoutes } from "../../router";
import { server } from "../../test/setup";
import {
  INTERNAL_DOCUMENT,
  MOCK_DOCUMENTS,
  PUBLIC_DOCUMENT,
  QUARANTINED_DOCUMENT,
} from "../../test/fixtures";
import { demoUser } from "../../test/handlers";
import { DocumentosPage } from "./DocumentosPage";

function renderPage(path = "/documentos") {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <TooltipProvider>
        <ToastProvider>
          <MemoryRouter initialEntries={[path]}>
            <DocumentosPage />
          </MemoryRouter>
        </ToastProvider>
      </TooltipProvider>
    </QueryClientProvider>,
  );
}

function renderRoute(path: string) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <TooltipProvider>
        <ToastProvider>
          <MemoryRouter initialEntries={[path]}>
            <AppRoutes />
          </MemoryRouter>
        </ToastProvider>
      </TooltipProvider>
    </QueryClientProvider>,
  );
}

function asAdmin() {
  server.use(
    http.get(`${API_BASE}/auth/me`, () =>
      HttpResponse.json({ ...demoUser, name: "admin", role: "admin" }),
    ),
  );
}

describe("DocumentosPage", () => {
  it("shows table skeleton rows while loading", async () => {
    server.use(
      http.get(`${API_BASE}/documents`, async () => {
        await new Promise((resolve) => setTimeout(resolve, 120));
        return HttpResponse.json({ items: MOCK_DOCUMENTS, total: MOCK_DOCUMENTS.length });
      }),
    );
    renderPage();
    expect(await screen.findAllByTestId("table-loading")).not.toHaveLength(0);
  });

  it("defaults the classification and status filters to Todas", async () => {
    renderPage();
    const classification = await screen.findByLabelText(t("documentos.filter.classification"));
    const status = screen.getByLabelText(t("documentos.filter.status"));
    expect(classification).toHaveTextContent(t("documentos.filter.all"));
    expect(status).toHaveTextContent(t("documentos.filter.all"));

    await userEvent.click(classification);
    await userEvent.click(await screen.findByRole("option", { name: t("badge.classification.public") }));
    expect(classification).toHaveTextContent(t("badge.classification.public"));
  });

  it("renders 16 documents with exactly one internal lock badge", async () => {
    renderPage();
    const table = await screen.findByTestId("document-table");
    await within(table).findByText(PUBLIC_DOCUMENT.title);
    expect(within(table).getAllByRole("row")).toHaveLength(17);
    expect(within(table).getAllByText(t("badge.classification.internal"))).toHaveLength(1);
    expect(within(table).getByText(INTERNAL_DOCUMENT.title)).toBeInTheDocument();
  });

  it("merges low-information columns into one meta line with a short copiable id", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });
    renderPage();
    const table = await screen.findByTestId("document-table");
    await within(table).findByText(PUBLIC_DOCUMENT.title);
    const row = within(table).getAllByRole("row")[1] as HTMLElement;
    const meta = within(row).getByTestId("document-meta");
    expect(meta).toHaveTextContent(t("badge.classification.public"));
    expect(meta).toHaveTextContent("markdown");
    expect(meta).toHaveTextContent(t("documentos.table.versionShort", { version: PUBLIC_DOCUMENT.version }));
    expect(meta).toHaveTextContent(t("badge.status.active"));
    expect(meta).toHaveTextContent("servicio…");
    expect(within(row).queryByText(t("documentos.table.type"))).not.toBeInTheDocument();
    await userEvent.click(
      within(row).getByRole("button", {
        name: t("documentos.table.copyId", { id: PUBLIC_DOCUMENT.id }),
      }),
    );
    expect(writeText).toHaveBeenCalledWith(PUBLIC_DOCUMENT.id);
  });

  it("shows the offline model banner when chat is unavailable", async () => {
    server.use(
      http.get(`${API_BASE}/ready`, () =>
        HttpResponse.json({
          ready: true,
          db: true,
          migrations: true,
          vector_backend: "sqlite-vec",
          embeddings: { provider: "fake", model: "hash", dim: 256, missing: 0 },
          chat: { provider: "ollama", model: "qwen2.5:7b-instruct", ok: false },
          reranker: { provider: "none", ready: false },
          ui_built: true,
          documents: 16,
          chunks: 86,
        }),
      ),
    );
    renderPage();
    expect(await screen.findByText(t("error.offline"))).toBeInTheDocument();
  });

  it("renders the in-frame empty state for an empty list", async () => {
    server.use(http.get(`${API_BASE}/documents`, () => HttpResponse.json({ items: [], total: 0 })));
    renderPage();
    expect(await screen.findByTestId("table-empty")).toHaveTextContent(t("documentos.empty"));
  });

  it("renders an error banner and retries the request", async () => {
    let attempts = 0;
    server.use(
      http.get(`${API_BASE}/documents`, () => {
        attempts += 1;
        if (attempts === 1) {
          return HttpResponse.json(
            { error: { code: "boom", message: "Falló" } },
            { status: 500 },
          );
        }
        return HttpResponse.json({ items: MOCK_DOCUMENTS, total: MOCK_DOCUMENTS.length });
      }),
    );
    renderPage();
    const error = await screen.findByTestId("table-error");
    expect(error).toHaveTextContent(t("documentos.error"));
    await userEvent.click(within(error).getByRole("button", { name: t("common.retry") }));
    await waitFor(() => expect(attempts).toBe(2));
    expect(await screen.findByText(PUBLIC_DOCUMENT.title)).toBeInTheDocument();
  });

  it("opens the drawer and the viewer link from a row", async () => {
    renderPage();
    const table = await screen.findByTestId("document-table");
    await userEvent.click(await within(table).findByText(PUBLIC_DOCUMENT.title));
    const drawer = await screen.findByTestId("document-drawer");
    const shortId = within(drawer).getAllByTestId("short-id")[0]!;
    expect(shortId).toHaveAttribute("title", PUBLIC_DOCUMENT.id);
    expect(shortId).toHaveTextContent("servicio…");
    expect(
      within(drawer).getByRole("button", {
        name: t("documentos.table.copyId", { id: PUBLIC_DOCUMENT.id }),
      }),
    ).toBeInTheDocument();
    expect(within(drawer).getByRole("button", { name: t("documentos.drawer.open") })).toBeInTheDocument();
  });

  it("shows a warning badge for quarantined documents", async () => {
    server.use(
      http.get(`${API_BASE}/documents`, () =>
        HttpResponse.json({ items: [QUARANTINED_DOCUMENT], total: 1 }),
      ),
    );
    renderPage();
    const table = await screen.findByTestId("document-table");
    expect(await within(table).findByText(t("badge.status.quarantined"))).toBeInTheDocument();
  });

  it("validates the upload form before sending anything", async () => {
    asAdmin();
    let requests = 0;
    server.use(
      http.post(`${API_BASE}/documents`, () => {
        requests += 1;
        return HttpResponse.json({
          doc_id: "x",
          action: "added",
          version: 1,
          n_chunks: 1,
          warnings: [],
          risk_flags: [],
        });
      }),
    );
    renderPage();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: t("documentos.ingest") }));
    const dialog = await screen.findByRole("dialog");
    await user.click(within(dialog).getByRole("button", { name: t("documentos.upload.submit") }));
    expect(await within(dialog).findByText(t("documentos.upload.fileRequired"))).toBeInTheDocument();

    await user.upload(
      within(dialog).getByLabelText(/Archivo/),
      new File(["%PDF"], "lista.pdf", { type: "application/pdf" }),
    );
    await user.click(within(dialog).getByRole("button", { name: t("documentos.upload.submit") }));
    expect(
      await within(dialog).findByText(t("documentos.upload.classificationRequired")),
    ).toBeInTheDocument();
    expect(requests).toBe(0);
  });

  it("uses multipart upload and reports quarantine from the server", async () => {
    asAdmin();
    let contentType: string | null = null;
    server.use(
      http.post(`${API_BASE}/documents`, ({ request }) => {
        contentType = request.headers.get("content-type");
        return HttpResponse.json({
          doc_id: "promociones-poisoned",
          action: "quarantined",
          version: 1,
          n_chunks: 2,
          warnings: [],
          risk_flags: ["prompt_injection"],
        });
      }),
    );
    renderPage();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: t("documentos.ingest") }));
    const dialog = await screen.findByRole("dialog");
    await user.upload(
      within(dialog).getByLabelText(/Archivo/),
      new File(["> poisoned"], "promociones-poisoned.md", { type: "text/markdown" }),
    );
    await user.click(within(dialog).getByRole("button", { name: t("documentos.upload.submit") }));

    expect(await screen.findByTestId("toast")).toHaveTextContent(t("documentos.upload.quarantined"));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(contentType).toContain("multipart/form-data");
  });

  it("deletes only after the confirmation dialog is accepted", async () => {
    asAdmin();
    let deletes = 0;
    server.use(
      http.delete(`${API_BASE}/documents/:docId`, () => {
        deletes += 1;
        return new HttpResponse(null, { status: 204 });
      }),
    );
    renderPage();
    const table = await screen.findByTestId("document-table");
    await userEvent.click(await within(table).findByText(PUBLIC_DOCUMENT.title));
    const drawer = await screen.findByTestId("document-drawer");
    await userEvent.click(within(drawer).getByRole("button", { name: t("documentos.drawer.delete") }));
    expect(deletes).toBe(0);
    const dialogs = await screen.findAllByRole("dialog");
    const confirm = within(dialogs[dialogs.length - 1] as HTMLElement).getByRole("button", {
      name: t("documentos.drawer.delete"),
    });
    await userEvent.click(confirm);
    await waitFor(() => expect(deletes).toBe(1));
  });
});

describe("DocumentViewerPage", () => {
  it("renders canonical text with chunk spans and selects a chunk", async () => {
    renderRoute(`/documentos/${PUBLIC_DOCUMENT.id}`);
    expect(await screen.findByTestId("document-viewer")).toBeInTheDocument();
    expect(await screen.findByText(/Limpieza dental \(profilaxis\): 45 minutos/)).toBeInTheDocument();
    const list = await screen.findByTestId("chunk-list");
    expect(within(list).getAllByRole("button")).toHaveLength(2);

    await userEvent.click(within(list).getByRole("button", { name: "Seleccionar fragmento 1" }));
    expect(await screen.findByTestId("selected-chunk-span")).toHaveTextContent(
      "Limpieza dental (profilaxis)",
    );
  });

  it("shows the version history tab", async () => {
    renderRoute(`/documentos/${PUBLIC_DOCUMENT.id}`);
    await screen.findByTestId("document-viewer");
    await userEvent.click(screen.getByRole("tab", { name: t("documentos.viewer.versions") }));
    expect(await screen.findByText(t("documentos.viewer.versions.current"))).toBeInTheDocument();
    expect(screen.getByText("markdown")).toBeInTheDocument();
  });
});
