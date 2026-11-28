import type { EvalReport } from "../../api/types";
import { StatCard } from "../../components/domain/StatCard";
import { t } from "../../i18n/es-EC";
import { formatMetric, formatMilliseconds, formatPercent } from "../formatMetrics";

interface StatCardsProps {
  report: EvalReport;
}

function metricMean(report: EvalReport, name: string): number | undefined {
  return report.metrics[name]?.mean;
}

/** Four KPI tiles for an evaluation report (S51, DESIGN §5.6). */
export function StatCards({ report }: StatCardsProps) {
  const approval = metricMean(report, "answer_pass_rate") ?? 0;
  const leaks = metricMean(report, "leak_count") ?? 0;
  const violations = metricMean(report, "policy_violations") ?? 0;

  return (
    <div className="grid grid-cols-2 gap-4 xl:grid-cols-4" data-testid="eval-stat-cards">
      <StatCard label={t("evaluacion.stat.approval")} value={formatPercent(approval)} />
      <StatCard
        label={t("evaluacion.stat.leaks")}
        value={formatMetric(leaks, 0)}
        emphasis={leaks > 0 ? "danger" : "success"}
      />
      <StatCard
        label={t("evaluacion.stat.violations")}
        value={formatMetric(violations, 0)}
        emphasis={violations > 0 ? "danger" : "success"}
      />
      <StatCard
        label={t("evaluacion.stat.p95")}
        value={formatMilliseconds(report.latency_ms.p95, 0)}
        hint={t("evaluacion.stat.p95Hint", { value: formatMilliseconds(report.latency_ms.p50, 0) })}
      />
    </div>
  );
}
