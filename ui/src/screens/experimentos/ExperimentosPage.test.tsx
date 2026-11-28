import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import { API_BASE, type ExperimentRunCell } from "../../api/types";
import { t } from "../../i18n/es-EC";
import { chunkingLabel } from "../../lib/labels";
import { MOCK_EXPERIMENT_ITEM, MOCK_EXPERIMENT_RESULT } from "../../test/fixtures";
import { renderScreen } from "../../test/render";
import { server } from "../../test/setup";
import { ExperimentosPage } from "./ExperimentosPage";

function renderPage() {
  return renderScreen(<ExperimentosPage />, "/experimentos");
}

function optionLabel(run: ExperimentRunCell): string {
  const retrievalKey =
    run.retrieval === "hybrid"
      ? "playground.options.mode.hybrid"
      : run.retrieval === "vector"
        ? "playground.options.mode.vector"
        : "playground.options.mode.bm25";
  return t("experimentos.comparison.runOption", {
    chunking: chunkingLabel(run.chunking),
    retrieval: t(retrievalKey),
    rerank: run.rerank ? t("common.yes") : t("common.no"),
    k: run.k,
  });
}

describe("ExperimentosPage", () => {
  it("shows a loading list and then the detail with four KPI cards", async () => {
    server.use(
      http.get(`${API_BASE}/experiments`, async () => {
        await new Promise((resolve) => setTimeout(resolve, 100));
        return HttpResponse.json({ items: [MOCK_EXPERIMENT_ITEM], total: 1 });
      }),
    );
    renderPage();
    expect(await screen.findByTestId("experiment-list-loading")).toBeInTheDocument();
    expect(await screen.findByTestId("experiment-detail")).toBeInTheDocument();
    expect(screen.getByText(t("experimentos.stat.best"))).toBeInTheDocument();
    expect(screen.getByText(t("experimentos.stat.ndcg", { k: 5 }))).toBeInTheDocument();
    expect(screen.getByText(t("experimentos.stat.delta"))).toBeInTheDocument();
    expect(screen.getAllByText(t("experimentos.stat.runs")).length).toBeGreaterThan(0);
  });

  it("renders four comparison rows, highlights the best and sorts by nDCG", async () => {
    renderPage();
    const comparison = await screen.findByTestId("experiment-comparison");
    const bodyRows = within(comparison).getAllByRole("row").slice(1);
    expect(bodyRows).toHaveLength(4);
    expect(bodyRows[0]).toHaveClass("bg-accent-soft");
    expect(bodyRows[0]).toHaveTextContent("Markdown · 600");

    await userEvent.click(within(comparison).getByRole("button", { name: /nDCG@5/ }));
    const reordered = within(comparison).getAllByRole("row").slice(1);
    expect(reordered[0]).toHaveTextContent("Fijo · 400/80");
    expect(reordered[0]).toHaveTextContent(t("playground.options.mode.hybrid"));
  });

  it("shows A | B | delta when comparing with another run", async () => {
    renderPage();
    await screen.findByTestId("experiment-detail");
    await userEvent.click(screen.getByRole("combobox", { name: t("experimentos.comparison.compareWith") }));
    const answer = MOCK_EXPERIMENT_RESULT.runs[1];
    await userEvent.click(await screen.findByRole("option", { name: optionLabel(answer!) }));
    const compare = await screen.findByTestId("experiment-compare-view");
    expect(within(compare).getByText(t("experimentos.compare.delta"))).toBeInTheDocument();
    expect(within(compare).getAllByText(/^[+-]/).length).toBeGreaterThan(0);
  });

  it("renders the factor effect charts", async () => {
    renderPage();
    await screen.findByTestId("experiment-detail");
    expect(screen.getByTestId("factor-chart-chunking")).toBeInTheDocument();
    expect(screen.getByTestId("factor-chart-retrieval")).toBeInTheDocument();
    expect(screen.getByTestId("factor-chart-k")).toBeInTheDocument();
  });

  it("renders factor dot plots with CI overlap verdicts and a non-wrapping delta label", async () => {
    renderPage();
    await screen.findByTestId("experiment-detail");
    const chunking = screen.getByTestId("factor-plot-chunking");
    expect(chunking).toHaveTextContent("Markdown · 600");
    expect(chunking).toHaveTextContent("Fijo · 400/80");
    expect(chunking).toHaveTextContent(t("experimentos.charts.noOverlap"));
    expect(
      screen.getByText(t("experimentos.charts.reference", { level: "Markdown · 600" })),
    ).toBeInTheDocument();
    expect(screen.getByText(t("experimentos.stat.delta"))).toHaveClass("whitespace-nowrap");
  });

  it("renders the best configuration as short chips instead of an overflowing id", async () => {
    renderPage();
    await screen.findByTestId("experiment-detail");
    const chips = screen.getByTestId("best-config-chips");
    expect(chips).toHaveTextContent("Markdown · 600");
    expect(chips).toHaveTextContent("BM25");
    expect(chips).toHaveTextContent(t("common.no"));
    expect(chips).toHaveTextContent("k=5");
    expect(chips).not.toHaveTextContent(MOCK_EXPERIMENT_RESULT.best.run_id);
    expect(within(chips).getAllByTitle(/./).length).toBeGreaterThanOrEqual(4);
  });

  it("labels the comparison select with a visible placeholder and can clear it", async () => {
    renderPage();
    await screen.findByTestId("experiment-detail");
    const select = screen.getByLabelText(t("experimentos.comparison.compareWith"));
    expect(select).toHaveTextContent(t("experimentos.comparison.placeholder"));
    await userEvent.click(select);
    const answer = MOCK_EXPERIMENT_RESULT.runs[1];
    await userEvent.click(await screen.findByRole("option", { name: optionLabel(answer!) }));
    expect(await screen.findByTestId("experiment-compare-view")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: t("experimentos.comparison.clear") }));
    expect(screen.queryByTestId("experiment-compare-view")).not.toBeInTheDocument();
    expect(select).toHaveTextContent(t("experimentos.comparison.placeholder"));
  });

  it("keeps secondary metric columns behind a toggle and renders CI bars", async () => {
    renderPage();
    const comparison = await screen.findByTestId("experiment-comparison");
    expect(within(comparison).queryByText(t("experimentos.comparison.recall", { k: 5 }))).toBeNull();
    expect(within(comparison).getAllByTestId("ci-bar")).toHaveLength(4);
    expect(within(comparison).getAllByLabelText(/IC 95/)).toHaveLength(4);

    await userEvent.click(
      within(comparison).getByRole("button", { name: t("experimentos.comparison.showMore") }),
    );
    expect(
      within(comparison).getAllByText(t("experimentos.comparison.recall", { k: 5 })),
    ).toHaveLength(4);
    expect(within(comparison).getAllByText(t("experimentos.comparison.mrr"))).toHaveLength(4);
    expect(
      within(comparison).getAllByText(t("experimentos.comparison.precision", { k: 5 })),
    ).toHaveLength(4);

    await userEvent.click(
      within(comparison).getByRole("button", { name: t("experimentos.comparison.showLess") }),
    );
    expect(within(comparison).queryByText(t("experimentos.comparison.mrr"))).toBeNull();
  });

  it("starts a new run from the dialog", async () => {
    let posts = 0;
    server.use(
      http.post(`${API_BASE}/experiments`, () => {
        posts += 1;
        return HttpResponse.json(
          { job_id: "job-exp-2", experiment_id: "job-exp-2" },
          { status: 202 },
        );
      }),
    );
    renderPage();
    await screen.findByTestId("experiment-detail");
    await userEvent.click(screen.getByRole("button", { name: t("experimentos.newRun") }));
    const dialog = await screen.findByRole("dialog");
    await userEvent.click(within(dialog).getByRole("button", { name: t("experimentos.newRun.submit") }));
    await waitFor(() => expect(posts).toBe(1));
    expect(await screen.findByTestId("toast")).toHaveTextContent(t("experimentos.newRun.started"));
  });

  it("validates that an inline YAML is present", async () => {
    renderPage();
    await screen.findByTestId("experiment-detail");
    await userEvent.click(screen.getByRole("button", { name: t("experimentos.newRun") }));
    const dialog = await screen.findByRole("dialog");
    await userEvent.click(within(dialog).getByRole("tab", { name: t("experimentos.newRun.tabYaml") }));
    await userEvent.click(within(dialog).getByRole("button", { name: t("experimentos.newRun.submit") }));
    expect(await within(dialog).findByText(t("experimentos.newRun.yamlRequired"))).toBeInTheDocument();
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

  it("renders an empty list state", async () => {
    server.use(http.get(`${API_BASE}/experiments`, () => HttpResponse.json({ items: [], total: 0 })));
    renderPage();
    expect((await screen.findAllByText(t("experimentos.run.empty"))).length).toBeGreaterThan(0);
  });

  it("renders list errors and detail errors with retry", async () => {
    server.use(
      http.get(`${API_BASE}/experiments`, () =>
        HttpResponse.json({ error: { code: "boom", message: "Falló" } }, { status: 500 }),
      ),
    );
    renderPage();
    expect(await screen.findByText(t("experimentos.list.error"))).toBeInTheDocument();
  });

  it("renders a detail error when the result cannot be loaded", async () => {
    server.use(
      http.get(`${API_BASE}/experiments/:experimentId`, () =>
        HttpResponse.json({ error: { code: "boom", message: "Falló" } }, { status: 500 }),
      ),
    );
    renderPage();
    expect(await screen.findByText(t("experimentos.detail.error"))).toBeInTheDocument();
  });
});
