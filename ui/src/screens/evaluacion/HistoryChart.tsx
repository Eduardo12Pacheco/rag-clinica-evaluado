import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip as ChartTooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { EvalRunListItem } from "../../api/types";
import { Card } from "../../components/ui/Card";
import { t } from "../../i18n/es-EC";
import { formatDate, formatPercent } from "../../lib/format";

interface HistoryChartProps {
  runs: EvalRunListItem[];
}

function metricMean(run: EvalRunListItem, prefix: string): number | null {
  const key = Object.keys(run.metrics ?? {}).find((name) => name.startsWith(prefix));
  return key ? (run.metrics?.[key]?.mean ?? null) : null;
}

/** Evaluation history: approval, nDCG@5 and leaks across runs (S51). */
export function HistoryChart({ runs }: HistoryChartProps) {
  const points = [...runs]
    .filter((run) => run.status === "done" && run.metrics != null)
    .sort((left, right) => left.ts.localeCompare(right.ts))
    .map((run) => ({
      label: formatDate(run.ts),
      approval: metricMean(run, "answer_pass_rate"),
      ndcg: metricMean(run, "ndcg@"),
      leaks: metricMean(run, "leak_count"),
    }));

  return (
    <Card title={t("evaluacion.history.title")} bodyClassName="p-4" className="h-full">
      {points.length === 0 ? (
        <p className="text-sm text-muted" data-testid="eval-history-empty">
          {t("evaluacion.history.empty")}
        </p>
      ) : (
        <div data-testid="eval-history-chart" data-volatile>
          <div className="h-64 w-full" aria-hidden="true" inert>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={points} margin={{ top: 8, right: 12, bottom: 4, left: -16 }}>
                <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" />
                <XAxis dataKey="label" tick={{ fill: "var(--text-muted)", fontSize: 11 }} />
                <YAxis
                  domain={[0, 1]}
                  tick={{ fill: "var(--text-muted)", fontSize: 11 }}
                  tickFormatter={(value: number) => formatPercent(value)}
                />
                <ChartTooltip
                  formatter={(value) =>
                    typeof value === "number" ? formatPercent(value) : String(value)
                  }
                  contentStyle={{
                    background: "var(--surface)",
                    border: "1px solid var(--border)",
                    color: "var(--text)",
                    fontSize: 12,
                  }}
                />
                <Legend wrapperStyle={{ fontSize: 12, color: "var(--text-muted)" }} />
                <Line
                  type="monotone"
                  dataKey="approval"
                  name={t("evaluacion.history.approval")}
                  stroke="var(--accent)"
                  strokeWidth={2}
                  dot
                />
                <Line
                  type="monotone"
                  dataKey="ndcg"
                  name={t("evaluacion.history.ndcg")}
                  stroke="var(--success)"
                  strokeWidth={2}
                  dot
                />
                <Line
                  type="monotone"
                  dataKey="leaks"
                  name={t("evaluacion.history.leaks")}
                  stroke="var(--danger)"
                  strokeWidth={2}
                  dot
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <ul className="sr-only">
            {points.map((point) => (
              <li key={point.label}>
                {point.label}: {formatPercent(point.approval)}, {formatPercent(point.ndcg)}, {formatPercent(point.leaks)}
              </li>
            ))}
          </ul>
        </div>
      )}
    </Card>
  );
}
