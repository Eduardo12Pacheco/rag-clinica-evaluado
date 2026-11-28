import { useState } from "react";

import type { ExperimentResult, ExperimentRunCell, MetricSummary } from "../../api/types";
import { Button } from "../../components/ui/Button";
import { Table, type Column } from "../../components/ui/Table";
import { t } from "../../i18n/es-EC";
import { retrievalLabel } from "../../lib/labels";
import { formatMetric } from "../formatMetrics";

type SortKey = "ndcg" | "recall" | "mrr" | "precision" | "latency";

const SECONDARY_KEYS: SortKey[] = ["recall", "mrr", "precision"];

interface ComparisonTableProps {
  result: ExperimentResult;
}

const EMPTY_METRIC: MetricSummary = { mean: 0, ci_low: 0, ci_high: 0, n: 0 };

function summary(run: ExperimentRunCell, name: string): MetricSummary {
  return run.metrics[name] ?? EMPTY_METRIC;
}

function CiBar({ metric, digits = 4 }: { metric: MetricSummary; digits?: number }) {
  const low = Math.max(0, Math.min(1, metric.ci_low));
  const high = Math.max(low, Math.min(1, metric.ci_high));
  const label = t("experimentos.comparison.ciRange", {
    low: metric.ci_low.toFixed(digits),
    high: metric.ci_high.toFixed(digits),
  });
  return (
    <span
      data-testid="ci-bar"
      role="img"
      aria-label={label}
      title={label}
      className="relative inline-block h-1.5 w-12 shrink-0 overflow-hidden rounded-full bg-surface-2 align-middle"
    >
      <span
        className="absolute inset-y-0 rounded-full bg-accent"
        style={{ left: `${low * 100}%`, width: `${Math.max(2, (high - low) * 100)}%` }}
      />
    </span>
  );
}

function MetricWithCi({ metric }: { metric: MetricSummary }) {
  return (
    <span className="inline-flex items-center justify-end gap-2 whitespace-nowrap">
      <span>{formatMetric(metric.mean)}</span>
      <CiBar metric={metric} />
    </span>
  );
}

/** Sortable experiment comparison with the best row highlighted (S50). */
export function ComparisonTable({ result }: ComparisonTableProps) {
  const [sort, setSort] = useState<{ key: SortKey; direction: "asc" | "desc" }>({
    key: "ndcg",
    direction: "desc",
  });
  const [showSecondary, setShowSecondary] = useState(false);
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
      key: "configuration",
      header: t("experimentos.comparison.config"),
      render: (run) => (
        <div className="min-w-0" title={run.id}>
          <span className="block truncate font-mono text-xs text-fg">{run.chunking}</span>
          <span className="block truncate text-xs text-muted">
            {t("experimentos.comparison.configSummary", {
              retrieval: retrievalLabel(run.retrieval),
              rerank: run.rerank ? t("common.yes") : t("common.no"),
              k: run.k,
            })}
          </span>
        </div>
      ),
    },
    {
      key: "ndcg",
      header: sortHeader("ndcg", t("experimentos.comparison.ndcg", { k })),
      render: (run) => <MetricWithCi metric={summary(run, `ndcg@${run.k}`)} />,
    },
  ];
  if (showSecondary) {
    columns.push({
      key: "secondary",
      header: t("experimentos.comparison.secondary"),
      render: (run) => (
        <div className="space-y-0.5 text-xs">
          <div className="flex justify-between gap-2">
            <span className="text-muted">{t("experimentos.comparison.recall", { k })}</span>
            <span className="tabular-nums">{formatMetric(summary(run, `recall@${run.k}`).mean)}</span>
          </div>
          <div className="flex justify-between gap-2">
            <span className="text-muted">{t("experimentos.comparison.mrr")}</span>
            <span className="tabular-nums">{formatMetric(summary(run, "mrr@10").mean)}</span>
          </div>
          <div className="flex justify-between gap-2">
            <span className="text-muted">{t("experimentos.comparison.precision", { k })}</span>
            <span className="tabular-nums">
              {formatMetric(summary(run, `context_precision@${run.k}`).mean)}
            </span>
          </div>
        </div>
      ),
    });
  }
  columns.push({
    key: "latency",
    header: sortHeader("latency", t("experimentos.comparison.latency")),
    render: (run) => (
      <span className="whitespace-nowrap">{formatMetric(run.latency_ms.p50, 1)}</span>
    ),
  });

  function toggleSecondary() {
    setShowSecondary((current) => {
      const next = !current;
      if (!next && SECONDARY_KEYS.includes(sort.key)) {
        setSort({ key: "ndcg", direction: "desc" });
      }
      return next;
    });
  }

  return (
    <div data-testid="experiment-comparison">
      <div className="flex items-center justify-between gap-2 px-4 pb-2 pt-3">
        <span className="text-xs text-subtle">{t("experimentos.comparison.ci")}</span>
        <Button variant="ghost" size="sm" aria-pressed={showSecondary} onClick={toggleSecondary}>
          {showSecondary
            ? t("experimentos.comparison.showLess")
            : t("experimentos.comparison.showMore")}
        </Button>
      </div>
      <Table
        columns={columns}
        rows={rows}
        getRowKey={(run) => run.id}
        pageSize={100}
        dense
        rowClassName={(run) => (run.id === result.best.run_id ? "bg-accent-soft" : undefined)}
      />
    </div>
  );
}
