import { useState } from "react";

import type { ExperimentResult, ExperimentRunCell, MetricSummary } from "../../api/types";
import { Table, type Column } from "../../components/ui/Table";
import { t } from "../../i18n/es-EC";
import { formatCi, formatMetric } from "../formatMetrics";

type SortKey = "ndcg" | "recall" | "mrr" | "precision" | "latency";

interface ComparisonTableProps {
  result: ExperimentResult;
}

const EMPTY_METRIC: MetricSummary = { mean: 0, ci_low: 0, ci_high: 0, n: 0 };

function summary(run: ExperimentRunCell, name: string): MetricSummary {
  return run.metrics[name] ?? EMPTY_METRIC;
}

/** Sortable experiment comparison with the best row highlighted (S50). */
export function ComparisonTable({ result }: ComparisonTableProps) {
  const [sort, setSort] = useState<{ key: SortKey; direction: "asc" | "desc" }>({
    key: "ndcg",
    direction: "desc",
  });
  const k = result.spec.reference_k;

  function value(run: ExperimentRunCell, key: SortKey): number {
    switch (key) {
      case "ndcg":
        return summary(run, `ndcg@${run.k}`).mean;
      case "recall":
        return summary(run, `recall@${run.k}`).mean;
      case "mrr":
        return summary(run, "mrr@10").mean;
      case "precision":
        return summary(run, `context_precision@${run.k}`).mean;
      case "latency":
        return run.latency_ms.p50;
    }
  }

  const rows = [...result.runs].sort((left, right) => {
    const delta = value(left, sort.key) - value(right, sort.key);
    if (delta !== 0) {
      return sort.direction === "asc" ? delta : -delta;
    }
    return left.id.localeCompare(right.id);
  });

  function sortHeader(key: SortKey, label: string) {
    const active = sort.key === key;
    return (
      <button
        type="button"
        className={`inline-flex items-center gap-1 uppercase tracking-[0.04em] ${
          active ? "text-accent" : "text-muted"
        }`}
        aria-label={`${label}${active ? ` (${sort.direction})` : ""}`}
        onClick={() =>
          setSort((current) =>
            current.key === key
              ? { key, direction: current.direction === "asc" ? "desc" : "asc" }
              : { key, direction: key === "latency" ? "asc" : "desc" },
          )
        }
      >
        {label}
        <span aria-hidden="true">{active ? (sort.direction === "asc" ? "▲" : "▼") : "↕"}</span>
      </button>
    );
  }

  const columns: Column<ExperimentRunCell>[] = [
    {
      key: "chunking",
      header: t("experimentos.comparison.chunking"),
      render: (run) => <span className="font-mono text-xs">{run.chunking}</span>,
    },
    {
      key: "retrieval",
      header: t("experimentos.comparison.retrieval"),
      render: (run) => run.retrieval,
    },
    {
      key: "rerank",
      header: t("experimentos.comparison.rerank"),
      align: "right",
      render: (run) => (run.rerank ? t("common.yes") : t("common.no")),
    },
    {
      key: "k",
      header: t("experimentos.comparison.k"),
      align: "right",
      render: (run) => run.k,
    },
    {
      key: "ndcg",
      header: sortHeader("ndcg", t("experimentos.comparison.ndcg", { k })),
      render: (run) => (
        <span className="whitespace-nowrap">
          {formatMetric(summary(run, `ndcg@${run.k}`).mean)}{" "}
          <span className="text-xs text-muted">
            [{formatCi(summary(run, `ndcg@${run.k}`).ci_low, summary(run, `ndcg@${run.k}`).ci_high)}]
          </span>
        </span>
      ),
    },
    {
      key: "recall",
      header: sortHeader("recall", t("experimentos.comparison.recall", { k })),
      render: (run) => formatMetric(summary(run, `recall@${run.k}`).mean),
    },
    {
      key: "mrr",
      header: sortHeader("mrr", t("experimentos.comparison.mrr")),
      render: (run) => formatMetric(summary(run, "mrr@10").mean),
    },
    {
      key: "precision",
      header: sortHeader("precision", t("experimentos.comparison.precision", { k })),
      render: (run) => formatMetric(summary(run, `context_precision@${run.k}`).mean),
    },
    {
      key: "latency",
      header: sortHeader("latency", t("experimentos.comparison.latency")),
      render: (run) => formatMetric(run.latency_ms.p50, 1),
    },
  ];

  return (
    <div data-testid="experiment-comparison">
      <Table
        columns={columns}
        rows={rows}
        getRowKey={(run) => run.id}
        pageSize={100}
        rowClassName={(run) => (run.id === result.best.run_id ? "bg-accent-soft" : undefined)}
      />
    </div>
  );
}
