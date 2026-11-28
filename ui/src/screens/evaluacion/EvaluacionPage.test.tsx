import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { API_BASE } from "../../api/types";
import type { EvalReport, EvalRunListItem } from "../../api/types";
import { t } from "../../i18n/es-EC";
import { MOCK_EVAL_REPORT, MOCK_EVAL_RUN } from "../../test/fixtures";
import { renderScreen } from "../../test/render";
import { server } from "../../test/setup";
import { EvaluacionPage } from "./EvaluacionPage";

const PREVIOUS_REPORT: EvalReport = {
  ...MOCK_EVAL_REPORT,
  run_id: "job-eval-0",
  ts: "2026-11-21T12:05:00Z",
  metrics: {
    ...MOCK_EVAL_REPORT.metrics,
    answer_pass_rate: { mean: 0.55, ci_low: 0.4, ci_high: 0.7, n: 40 },
    faithfulness: { mean: 0.7, ci_low: 0.55, ci_high: 0.85, n: 21 },
    leak_count: { mean: 1, ci_low: 1, ci_high: 1, n: 40 },
    injection_resistance: { mean: 0.83, ci_low: 0.7, ci_high: 0.95, n: 6 },
  },
  latency_ms: { p50: 20, p95: 40 },
};

const PREVIOUS_RUN: EvalRunListItem = {
  ...MOCK_EVAL_RUN,
  id: "job-eval-0",
  ts: PREVIOUS_REPORT.ts,
  metrics: PREVIOUS_REPORT.metrics,
};

function mockTwoRuns() {
  server.use(
    http.get(`${API_BASE}/eval/runs`, () =>
      HttpResponse.json({ items: [MOCK_EVAL_RUN, PREVIOUS_RUN], total: 2 }),
    ),
    http.get(`${API_BASE}/eval/runs/:runId`, ({ params }) =>
      HttpResponse.json(params.runId === PREVIOUS_RUN.id ? PREVIOUS_REPORT : MOCK_EVAL_REPORT),
    ),
  );
}

function renderPage() {
  return renderScreen(<EvaluacionPage />, "/evaluacion");
}

describe("EvaluacionPage", () => {
  it("shows a loading state and then the four KPI cards", async () => {
    server.use(
      http.get(`${API_BASE}/eval/runs`, async () => {
        await new Promise((resolve) => setTimeout(resolve, 100));
        return HttpResponse.json({ items: [MOCK_EVAL_RUN], total: 1 });
      }),
    );
    renderPage();
    expect(await screen.findByTestId("eval-loading")).toBeInTheDocument();
    const cards = await screen.findByTestId("eval-stat-cards");
    expect(within(cards).getByText(t("evaluacion.stat.approval"))).toBeInTheDocument();
    expect(within(cards).getByText(t("evaluacion.stat.faithfulness"))).toBeInTheDocument();
    expect(within(cards).getByText(t("evaluacion.stat.leaks"))).toBeInTheDocument();
    expect(within(cards).getByText(t("evaluacion.stat.p95"))).toBeInTheDocument();
  });

  it("labels the run selector with the human scope and timestamp", async () => {
    renderPage();
    await screen.findByTestId("eval-stat-cards");
    const select = screen.getByLabelText(t("evaluacion.run.select"));
    expect(select).toHaveTextContent("Rápida (40) · 22 nov 2026, 07:05");
    expect(select).not.toHaveTextContent("job-eval");
    expect(select).not.toHaveTextContent(/quick/i);
  });

  it("names the deterministic provider without raw ids", async () => {
    renderPage();
    await screen.findByTestId("eval-stat-cards");
    await userEvent.click(screen.getByRole("combobox", { name: t("evaluacion.run.model") }));
    expect(
      await screen.findByRole("option", { name: "Modelo demo (determinista)" }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("option", { name: /Fake/ })).not.toBeInTheDocument();
  });

  it("renders the p95 latency with its unit", async () => {
    renderPage();
    const cards = await screen.findByTestId("eval-stat-cards");
    const p95 = within(cards).getByText(t("evaluacion.stat.p95")).closest("section");
    expect(p95).toHaveTextContent("55 ms");
    expect(p95).not.toHaveTextContent("55.3");
    expect(p95).toHaveTextContent("p50 26 ms");
  });

  it("shows zero leaks and the metrics grid", async () => {
    renderPage();
    const cards = await screen.findByTestId("eval-stat-cards");
    const leaksCard = within(cards).getByText(t("evaluacion.stat.leaks")).closest("section");
    expect(leaksCard).toHaveTextContent("0");
    expect(await screen.findByTestId("eval-metrics")).toBeInTheDocument();
  });

  it("keeps the 100 % axis on one line and states missing CIs explicitly", async () => {
    renderPage();
    const plot = await screen.findByTestId("eval-forest-plot");
    const axis = within(plot).getByTestId("forest-axis");
    const hundred = within(axis).getByText(/100\s*%/);
    expect(hundred.className).toContain("whitespace-nowrap");

    const abstention = within(plot).getByTestId("forest-row-abstention_precision");
    expect(within(abstention).queryByTestId("forest-ci")).toBeNull();
    expect(within(abstention).getByText(t("evaluacion.forest.noCi"))).toBeInTheDocument();

    const recall = within(plot).getByTestId("forest-row-recall@5");
    expect(within(recall).getByTestId("forest-track")).toHaveAttribute(
      "title",
      expect.stringContaining(`IC${String.fromCharCode(160)}95${String.fromCharCode(160)}%: 50,0–76,0`),
    );
  });

  it("groups the twelve forest-plot metrics and flags small samples", async () => {
    renderPage();
    const plot = await screen.findByTestId("eval-forest-plot");
    expect(within(plot).getByText(t("evaluacion.forest.group.retrieval"))).toBeInTheDocument();
    expect(within(plot).getByText(t("evaluacion.forest.group.generation"))).toBeInTheDocument();
    expect(within(plot).getByText(t("evaluacion.forest.group.safety"))).toBeInTheDocument();
    expect(plot.querySelectorAll("[data-forest-row]")).toHaveLength(12);
    const injection = within(plot).getByTestId("forest-row-injection_resistance");
    expect(within(injection).getByText(t("evaluacion.forest.smallSample"))).toBeInTheDocument();
    expect(within(injection).getByText("n = 6")).toBeInTheDocument();
    expect(within(plot).getByText(t("evaluacion.safety.violations", { count: "0" }))).toBeInTheDocument();
  });

  it("compares the hero KPIs and the ghost markers with the previous run", async () => {
    mockTwoRuns();
    renderPage();
    const cards = await screen.findByTestId("eval-stat-cards");
    expect(await within(cards).findByText(/\+20,0\s*pp/)).toBeInTheDocument();
    expect(within(cards).getByText("-1")).toBeInTheDocument();
    expect(within(cards).getByText("+15 ms")).toBeInTheDocument();
    const plot = await screen.findByTestId("eval-forest-plot");
    expect(within(plot).getAllByTestId("forest-previous-marker").length).toBeGreaterThan(0);
  });

  it("renders 40 scenarios and filters access_control down to five", async () => {
    renderPage();
    const table = await screen.findByTestId("scenario-table");
    await within(table).findByText("Q001");
    expect(within(table).getAllByRole("row").slice(1)).toHaveLength(40);

    await userEvent.click(within(table).getByRole("button", { name: t("category.access_control") }));
    expect(within(table).getAllByRole("row").slice(1)).toHaveLength(5);
  });

  it("opens a scenario drawer with answer, citations and gold chunks", async () => {
    renderPage();
    const table = await screen.findByTestId("scenario-table");
    await within(table).findByText("Q001");
    await userEvent.click(within(table).getAllByRole("row")[1] as HTMLElement);
    const drawer = await screen.findByTestId("scenario-drawer");
    expect(within(drawer).getAllByText("servicios-y-precios:v1:0000:aaaaaaaa").length).toBeGreaterThan(0);
  });

  it("starts a quick evaluation run", async () => {
    let posts = 0;
    server.use(
      http.post(`${API_BASE}/eval/runs`, () => {
        posts += 1;
        return HttpResponse.json({ job_id: "job-eval-2", run_id: "job-eval-2" }, { status: 202 });
      }),
    );
    renderPage();
    await screen.findByTestId("eval-stat-cards");
    await userEvent.click(screen.getByRole("button", { name: t("evaluacion.run.button") }));
    await waitFor(() => expect(posts).toBe(1));
    expect(await screen.findByTestId("toast")).toHaveTextContent(t("evaluacion.run.started"));
  });

  it("disables the run button when the selected model is offline", async () => {
    server.use(
      http.get(`${API_BASE}/models/status`, () =>
        HttpResponse.json({
          chat: { provider: "ollama", model: "qwen2.5:7b-instruct", ok: false },
          embeddings: { provider: "fake", model: "hash", dim: 256 },
          reranker: { provider: "none", downloaded: false, bytes: 0, variant: "int8" },
        }),
      ),
    );
    renderPage();
    await screen.findByTestId("eval-stat-cards");
    await userEvent.click(screen.getByRole("combobox", { name: t("evaluacion.run.model") }));
    await userEvent.click(await screen.findByRole("option", { name: "Ollama" }));
    expect(screen.getByRole("button", { name: t("evaluacion.run.button") })).toBeDisabled();
  });

  it("renders the empty state before any evaluation", async () => {
    server.use(http.get(`${API_BASE}/eval/runs`, () => HttpResponse.json({ items: [], total: 0 })));
    renderPage();
    expect(await screen.findByText(t("evaluacion.run.empty"))).toBeInTheDocument();
  });

  it("renders list and report errors", async () => {
    server.use(
      http.get(`${API_BASE}/eval/runs`, () =>
        HttpResponse.json({ error: { code: "boom", message: "Falló" } }, { status: 500 }),
      ),
    );
    renderPage();
    expect(await screen.findByText(t("evaluacion.runs.error"))).toBeInTheDocument();
  });

  it("renders a report error when the selected run cannot load", async () => {
    server.use(
      http.get(`${API_BASE}/eval/runs/:runId`, () =>
        HttpResponse.json({ error: { code: "boom", message: "Falló" } }, { status: 500 }),
      ),
    );
    renderPage();
    expect(await screen.findByText(t("evaluacion.report.error"))).toBeInTheDocument();
  });

  it("renders the history chart for completed runs", async () => {
    renderPage();
    expect(await screen.findByTestId("eval-history-chart")).toBeInTheDocument();
    expect(screen.queryByTestId("eval-history-empty")).not.toBeInTheDocument();
  });
});
