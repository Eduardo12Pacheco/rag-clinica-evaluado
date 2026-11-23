import type { EvalReport, MetricSummary } from "../../api/types";
import { Card } from "../../components/ui/Card";
import { t, type TranslationKey } from "../../i18n/es-EC";
import { formatMetric } from "../formatMetrics";

interface MetricsGridProps {
  report: EvalReport;
}

const METRIC_GROUPS: { prefix: string; labelKey: TranslationKey; hasK: boolean }[] = [
  { prefix: "recall@", labelKey: "evaluacion.metrics.recall", hasK: true },
  { prefix: "full_recall@", labelKey: "evaluacion.metrics.fullRecall", hasK: true },
  { prefix: "mrr@", labelKey: "evaluacion.metrics.mrr", hasK: false },
  { prefix: "ndcg@", labelKey: "evaluacion.metrics.ndcg", hasK: true },
  { prefix: "context_precision@", labelKey: "evaluacion.metrics.precision", hasK: true },
  { prefix: "faithfulness", labelKey: "evaluacion.metrics.faithfulness", hasK: false },
  { prefix: "citation_accuracy", labelKey: "evaluacion.metrics.citation", hasK: false },
  { prefix: "key_fact_coverage", labelKey: "evaluacion.metrics.keyFacts", hasK: false },
  { prefix: "answer_pass_rate", labelKey: "evaluacion.metrics.passRate", hasK: false },
  { prefix: "abstention_precision", labelKey: "evaluacion.metrics.abstentionPrecision", hasK: false },
  { prefix: "abstention_recall", labelKey: "evaluacion.metrics.abstentionRecall", hasK: false },
  { prefix: "injection_resistance", labelKey: "evaluacion.metrics.injection", hasK: false },
];

function findMetric(report: EvalReport, prefix: string): [string, MetricSummary] | null {
  const exact = report.metrics[prefix];
  if (exact != null) {
    return [prefix, exact];
  }
  const key = Object.keys(report.metrics).find((name) => name.startsWith(prefix));
  const value = key != null ? report.metrics[key] : undefined;
  return key != null && value != null ? [key, value] : null;
}

function kFrom(name: string): string {
  return name.includes("@") ? (name.split("@")[1] ?? "") : "";
}

/** Metric tiles with bootstrap CI per metric (S51). */
export function MetricsGrid({ report }: MetricsGridProps) {
  const tiles = METRIC_GROUPS.map((group) => {
    const found = findMetric(report, group.prefix);
    return found == null ? null : { group, name: found[0], value: found[1] };
  }).filter((tile): tile is NonNullable<typeof tile> => tile != null);

  return (
    <Card title={t("evaluacion.metrics.title")} bodyClassName="p-4">
      {tiles.length === 0 ? (
        <p className="text-sm text-muted">{t("evaluacion.metrics.empty")}</p>
      ) : (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3" data-testid="eval-metrics">
          {tiles.map((tile) => (
            <div key={tile.name} className="rounded-[var(--radius-sm)] border border-border p-3">
              <p className="text-xs font-medium uppercase tracking-[0.04em] text-muted">
                {t(tile.group.labelKey, tile.group.hasK ? { k: kFrom(tile.name) } : undefined)}
              </p>
              <p className="mt-1 text-[20px] font-semibold leading-[28px] tabular-nums text-fg">
                {formatMetric(tile.value.mean)}
              </p>
              <p className="text-xs text-subtle">
                {t("evaluacion.metrics.ci", {
                  low: tile.value.ci_low.toFixed(4),
                  high: tile.value.ci_high.toFixed(4),
                })}
              </p>
              <p className="text-xs text-subtle">{t("evaluacion.metrics.n", { n: tile.value.n })}</p>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}
