import { useState } from "react";

import type { ExperimentResult, ExperimentRunCell } from "../../api/types";
import { StatCard } from "../../components/domain/StatCard";
import { Badge } from "../../components/ui/Badge";
import { Card } from "../../components/ui/Card";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { Select } from "../../components/ui/Select";
import { Skeleton } from "../../components/ui/Skeleton";
import { t } from "../../i18n/es-EC";
import { cn } from "../../components/ui/utils";
import { deltaTone, formatMetric, formatSignedDelta } from "../formatMetrics";
import { CompareView } from "./CompareView";
import { ComparisonTable } from "./ComparisonTable";
import { FactorCharts } from "./FactorCharts";

interface RunDetailProps {
  result: ExperimentResult | undefined;
  isLoading: boolean;
  error: string | null;
  running: boolean;
  onRetry: () => void;
}

function defaultRun(result: ExperimentResult): ExperimentRunCell | undefined {
  return (
    result.runs.find(
      (run) => run.retrieval === "hybrid" && run.chunking.startsWith("markdown"),
    ) ??
    result.runs.find((run) => run.retrieval === "hybrid") ??
    result.runs[0]
  );
}

/** Selected experiment run: KPI cards, comparison, A/B view and charts (S50). */
export function RunDetail({ result, isLoading, error, running, onRetry }: RunDetailProps) {
  const [compareId, setCompareId] = useState("");

  if (running) {
    return (
      <div className="p-6" data-testid="experiment-running">
        <div className="flex items-center gap-2 rounded-[var(--radius-sm)] bg-info-soft px-3 py-2 text-sm text-info-fg">
          <Badge tone="info">{t("badge.status.running")}</Badge>
          {t("experimentos.detail.running")}
        </div>
      </div>
    );
  }
  if (isLoading) {
    return (
      <div className="space-y-4 p-6" data-testid="experiment-detail-loading">
        <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
          {Array.from({ length: 4 }, (_, index) => (
            <Skeleton key={index} className="h-24 w-full" />
          ))}
        </div>
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }
  if (error || !result) {
    return (
      <div className="p-6">
        <ErrorBanner message={error ?? t("experimentos.detail.error")} onRetry={onRetry} />
      </div>
    );
  }

  const best = result.runs.find((run) => run.id === result.best.run_id) ?? result.runs[0];
  const baseline = defaultRun(result);
  if (best == null || baseline == null) {
    return (
      <div className="p-6">
        <ErrorBanner message={t("experimentos.detail.error")} onRetry={onRetry} />
      </div>
    );
  }
  const bestSummary = best.metrics[result.best.metric] ?? {
    mean: 0,
    ci_low: 0,
    ci_high: 0,
    n: 0,
  };
  const bestNdcg = best.metrics[`ndcg@${best.k}`]?.mean ?? 0;
  const baselineNdcg = baseline.metrics[`ndcg@${baseline.k}`]?.mean ?? 0;
  const delta = bestNdcg - baselineNdcg;
  const compare = result.runs.find((run) => run.id === compareId);

  return (
    <div className="space-y-4 overflow-y-auto p-6" data-testid="experiment-detail">
      <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
        <StatCard
          label={t("experimentos.stat.best")}
          value={best.id}
          hint={result.spec.name}
          className="col-span-2 xl:col-span-1"
        />
        <StatCard
          label={t("experimentos.stat.ndcg", { k: result.spec.reference_k })}
          value={formatMetric(bestSummary.mean)}
          hint={t("experimentos.detail.ciHint", {
            low: bestSummary.ci_low.toFixed(4),
            high: bestSummary.ci_high.toFixed(4),
          })}
        />
        <StatCard
          label={t("experimentos.stat.delta")}
          value={formatSignedDelta(delta)}
          hint={t("experimentos.stat.deltaHint")}
          emphasis={deltaTone(delta) === "danger" ? "danger" : "success"}
        />
        <StatCard
          label={t("experimentos.stat.runs")}
          value={String(result.runs.length)}
          hint={t("experimentos.stat.runsHint", { count: result.runs.length })}
        />
      </div>

      <Card
        title={t("experimentos.comparison.title")}
        action={
          <Select
            ariaLabel={t("experimentos.comparison.compareWith")}
            value={compareId}
            onValueChange={setCompareId}
            className="w-56"
            options={[
              { value: "", label: t("experimentos.comparison.none") },
              ...result.runs
                .filter((run) => run.id !== best.id)
                .map((run) => ({ value: run.id, label: run.id })),
            ]}
          />
        }
        bodyClassName="p-0"
      >
        <ComparisonTable result={result} />
      </Card>

      {compare ? <CompareView result={result} compare={compare} /> : null}

      <FactorCharts result={result} />

      <div className="grid grid-cols-1 gap-3 text-xs text-muted lg:grid-cols-3">
        <p className="font-mono text-fg">
          {t("experimentos.detail.dataset", {
            name: result.dataset.name,
            version: result.dataset.version,
          })}
        </p>
        <p className="font-mono text-fg">
          {t("experimentos.detail.datasetN", { n: result.dataset.n })}
        </p>
        <p>
          <span className={cn(result.profile === "fake" ? "text-info-fg" : "text-success-fg")}>
            {result.profile === "fake"
              ? t("experimentos.detail.profileFake")
              : t("experimentos.detail.profileReal")}
          </span>
        </p>
      </div>
    </div>
  );
}
