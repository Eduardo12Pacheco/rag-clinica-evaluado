import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { API_BASE } from "../../api/types";
import { t } from "../../i18n/es-EC";
import { MOCK_TRACES } from "../../test/fixtures";
import { renderRoutes, renderScreen } from "../../test/render";
import { server } from "../../test/setup";
import { TrazasPage } from "./TrazasPage";

describe("TrazasPage", () => {
  it("renders the trace list and timeline with every graph node", async () => {
    renderRoutes("/trazas/run-1");
    const detail = await screen.findByTestId("trace-detail");
    expect(within(detail).getByText("guard_input")).toBeInTheDocument();
    expect(within(detail).getByText("finalize")).toBeInTheDocument();
    expect(within(detail).getByText(t("trazas.detail.llmCalls"))).toBeInTheDocument();
    expect(within(detail).getByText(t("traza.node.guard_input"))).toBeInTheDocument();
    expect(within(detail).getByText(t("traza.channel.api"))).toBeInTheDocument();
    expect(within(detail).getAllByText(t("traza.task.generate")).length).toBeGreaterThan(0);
    expect(within(detail).getAllByText("generate").length).toBeGreaterThan(0);
    expect(within(detail).getByText(t("trazas.detail.retrievalCalls", { count: 1 }))).toBeInTheDocument();
  });

  it("humanises node summaries and hides raw JSON until expanded", async () => {
    renderRoutes("/trazas/run-1");
    const detail = await screen.findByTestId("trace-detail");

    expect(within(detail).getByText("Pregunta de 34 caracteres")).toBeInTheDocument();
    expect(within(detail).getByText("Sin bloqueos")).toBeInTheDocument();
    expect(within(detail).getByText("5 fragmentos para «limpieza dental»")).toBeInTheDocument();
    expect(within(detail).getByText("Respondida · 1 de 1 oración respaldada")).toBeInTheDocument();
    expect(detail.textContent).not.toContain("question_length");
    expect(detail.textContent).not.toContain("returned");
    expect(detail.textContent).not.toContain("rule:");
    expect(detail.textContent).not.toContain('{"query"');

    const timeline = within(detail).getByTestId("trace-timeline");
    fireEvent.click(within(timeline).getAllByRole("button", { name: "Detalles técnicos" })[0]!);
    expect(within(timeline).getByText(/"question_length": 34/)).toBeInTheDocument();
  });

  it("selects the newest trace when no deep link is present", async () => {
    renderRoutes("/trazas");
    expect(await screen.findByTestId("trace-detail")).toBeInTheDocument();
    expect(screen.getByTestId("trace-list")).toBeInTheDocument();
  });

  it("shows a loading list before the traces arrive", async () => {
    server.use(
      http.get(`${API_BASE}/traces`, async () => {
        await new Promise((resolve) => setTimeout(resolve, 120));
        return HttpResponse.json({ items: MOCK_TRACES, total: MOCK_TRACES.length });
      }),
    );
    renderScreen(<TrazasPage />, "/trazas");
    expect(await screen.findByTestId("trace-list-loading")).toBeInTheDocument();
  });

  it("renders the empty state", async () => {
    server.use(http.get(`${API_BASE}/traces`, () => HttpResponse.json({ items: [], total: 0 })));
    renderScreen(<TrazasPage />, "/trazas");
    expect((await screen.findAllByText(t("trazas.list.empty"))).length).toBeGreaterThan(0);
  });

  it("renders list errors", async () => {
    server.use(
      http.get(`${API_BASE}/traces`, () =>
        HttpResponse.json({ error: { code: "boom", message: "Falló" } }, { status: 500 }),
      ),
    );
    renderScreen(<TrazasPage />, "/trazas");
    expect(await screen.findByText(t("trazas.list.error"))).toBeInTheDocument();
  });

  it("reports an unknown deep link as not found", async () => {
    server.use(
      http.get(`${API_BASE}/traces/:traceId`, () =>
        HttpResponse.json(
          { error: { code: "not_found", message: "Traza no encontrada." } },
          { status: 404 },
        ),
      ),
    );
    renderRoutes("/trazas/missing");
    await waitFor(() =>
      expect(screen.getByText(t("trazas.detail.notFound"))).toBeInTheDocument(),
    );
  });
});
