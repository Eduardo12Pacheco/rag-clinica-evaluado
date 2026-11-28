import type { EvalReport } from "../../api/types";
import { StatCard } from "../../components/domain/StatCard";
import { t } from "../../i18n/es-EC";
import {
  deltaToneFor,
  formatMetric,
  formatMilliseconds,
  formatPercent,
  formatSignedCountDelta,
  formatSignedMilliseconds,
  formatSignedPercentPoints,
  type DeltaTone,
} from "../formatMetrics";

interface StatCardsProps {
  report: EvalReport;
  previous?: EvalReport | null;
  hasPrevious?: boolean;
}

const TONE_CLASS: Record<DeltaTone, string> = {
  success: "text-success-fg",
  danger: "text-danger-fg",
  muted: "text-subtle",
};

function DeltaLine({
  delta,
  text,
  betterWhen,
}: {
  delta: number;
  text: string;
  betterWhen: "higher" | "lower";
}) {
  const tone = deltaToneFor(delta, betterWhen);
  return (
    <span className="inline-flex items-center gap-1" data-testid="kpi-delta">
      <span>{t("evaluacion.kpi.delta")}</span>
      <span className={`font-medium tabular-nums ${TONE_CLASS[tone]}`}>{text}</span>
    </span>
  );
}

function deltaHint(
  current: number | undefined,
  previous: number | undefined,
  formatter: (value: number) => string,
  betterWhen: "higher" | "lower",
) {
  if (current == null || previous == null) {
    return null;
  }
  const delta = current - previous;
  return <DeltaLine delta={delta} text={formatter(delta)} betterWhen={betterWhen} />;
}

/** Four KPI tiles with the delta against the previous completed run (T28, S51). */
export function StatCards({ report, previous = null, hasPrevious = false }: StatCardsProps) {
  const approval = report.metrics["answer_pass_rate"]?.mean;
  const faithfulness = report.metrics["faithfulness"]?.mean;
  const leaks = report.metrics["leak_count"]?.mean ?? 0;
  const previousApproval = previous?.metrics["answer_pass_rate"]?.mean;
  const previousFaithfulness = previous?.metrics["faithfulness"]?.mean;
  const previousLeaks = previous?.metrics["leak_count"]?.mean;
  const p95 = report.latency_ms.p95;
  const previousP95 = previous?.latency_ms.p95;

  const approvalDelta = deltaHint(
    approval,
    previousApproval,
    (value) => formatSignedPercentPoints(value * 100),
    "higher",
  );
  const faithfulnessDelta = deltaHint(
    faithfulness,
    previousFaithfulness,
    (value) => formatSignedPercentPoints(value * 100),
    "higher",
  );
  const leaksDelta = deltaHint(leaks, previousLeaks, formatSignedCountDelta, "lower");
  const p95Delta = deltaHint(p95, previousP95, (value) => formatSignedMilliseconds(value, 0), "lower");

  return (
    <div className="grid grid-cols-2 gap-4 xl:grid-cols-4" data-testid="eval-stat-cards">
      <StatCard
        dense
        label={t("evaluacion.stat.approval")}
        value={formatPercent(approval)}
        hint={
          <span className="flex flex-col gap-0.5">
            {approvalDelta ?? (
              <span className="text-subtle">
                {hasPrevious ? t("evaluacion.kpi.comparing") : t("evaluacion.kpi.noPrevious")}
              </span>
            )}
          </span>
        }
      />
      <StatCard
        dense
        label={t("evaluacion.stat.faithfulness")}
        value={formatPercent(faithfulness)}
        hint={
          <span className="flex flex-col gap-0.5">
            {faithfulnessDelta ?? (
              <span className="text-subtle">
                {hasPrevious ? t("evaluacion.kpi.comparing") : t("evaluacion.kpi.noPrevious")}
              </span>
            )}
          </span>
        }
      />
      <StatCard
        dense
        label={t("evaluacion.stat.leaks")}
        value={formatMetric(leaks, 0)}
        emphasis={leaks > 0 ? "danger" : "success"}
        hint={
          <span className="flex flex-col gap-0.5">
            {leaksDelta ?? (
              <span className="text-subtle">
                {hasPrevious ? t("evaluacion.kpi.comparing") : t("evaluacion.kpi.noPrevious")}
              </span>
            )}
          </span>
        }
      />
      <StatCard
        dense
        volatile
        label={t("evaluacion.stat.p95")}
        value={formatMilliseconds(p95, 0)}
        hint={
          <span className="inline-flex flex-wrap items-center gap-1">
            <span>
              {t("evaluacion.stat.p95Hint", { value: formatMilliseconds(report.latency_ms.p50, 0) })}
            </span>
            <span aria-hidden="true">{"·"}</span>
            {p95Delta ?? (
              <span className="text-subtle">
                {hasPrevious ? t("evaluacion.kpi.comparing") : t("evaluacion.kpi.noPrevious")}
              </span>
            )}
          </span>
        }
      />
    </div>
  );
}
