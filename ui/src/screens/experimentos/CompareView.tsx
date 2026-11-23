import type { ExperimentResult, ExperimentRunCell } from "../../api/types";
import { Table, type Column } from "../../components/ui/Table";
import { t } from "../../i18n/es-EC";
import { cn } from "../../components/ui/utils";
import { deltaTone, formatMetric, formatSignedDelta } from "../formatMetrics";

interface CompareViewProps {
  result: ExperimentResult;
  compare: ExperimentRunCell;
}

interface CompareRow {
  key: string;
  label: string;
  a: number;
  b: number;
  digits?: number;
}

/** A | B | Δ side-by-side view between the best run and a chosen one (S50). */
export function CompareView({ result, compare }: CompareViewProps) {
  const [first] = result.runs;
  if (first == null) {
    return null;
  }
  const best = result.runs.find((run) => run.id === result.best.run_id) ?? first;
  const k = result.spec.reference_k;
  const value = (run: ExperimentRunCell, name: string): number =>
    run.metrics[name]?.mean ?? 0;
  const rows: CompareRow[] = [
    {
      key: "ndcg",
      label: t("experimentos.comparison.ndcg", { k }),
      a: value(best, `ndcg@${best.k}`),
      b: value(compare, `ndcg@${compare.k}`),
    },
    {
      key: "recall",
      label: t("experimentos.comparison.recall", { k }),
      a: value(best, `recall@${best.k}`),
      b: value(compare, `recall@${compare.k}`),
    },
    {
      key: "mrr",
      label: t("experimentos.comparison.mrr"),
      a: value(best, "mrr@10"),
      b: value(compare, "mrr@10"),
    },
    {
      key: "precision",
      label: t("experimentos.comparison.precision", { k }),
      a: value(best, `context_precision@${best.k}`),
      b: value(compare, `context_precision@${compare.k}`),
    },
    {
      key: "latency",
      label: t("experimentos.comparison.latency"),
      a: best.latency_ms.p50,
      b: compare.latency_ms.p50,
      digits: 1,
    },
  ];

  const columns: Column<CompareRow>[] = [
    { key: "metric", header: t("experimentos.compare.metric"), render: (row) => row.label },
    {
      key: "a",
      header: t("experimentos.compare.a", { name: best.id }),
      align: "right",
      render: (row) => formatMetric(row.a, row.digits ?? 4),
    },
    {
      key: "b",
      header: t("experimentos.compare.b", { name: compare.id }),
      align: "right",
      render: (row) => formatMetric(row.b, row.digits ?? 4),
    },
    {
      key: "delta",
      header: t("experimentos.compare.delta"),
      align: "right",
      render: (row) => {
        const delta = row.a - row.b;
        return (
          <span
            className={cn(
              "font-medium tabular-nums",
              deltaTone(delta) === "success" && "text-success-fg",
              deltaTone(delta) === "danger" && "text-danger-fg",
            )}
          >
            {formatSignedDelta(delta)}
          </span>
        );
      },
    },
  ];

  return (
    <div data-testid="experiment-compare-view">
      <Table columns={columns} rows={rows} getRowKey={(row) => row.key} pageSize={20} />
    </div>
  );
}
