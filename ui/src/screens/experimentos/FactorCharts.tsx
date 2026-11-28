import {
  Bar,
  BarChart,
  CartesianGrid,
  ErrorBar,
  LabelList,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip as ChartTooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { ExperimentResult } from "../../api/types";
import { Card } from "../../components/ui/Card";
import { t, type TranslationKey } from "../../i18n/es-EC";
import {
  factorAxisDomain,
  factorChartData,
  type FactorName,
  type FactorPoint,
} from "./factorData";

const FACTOR_LABELS: Record<FactorName, TranslationKey> = {
  chunking: "experimentos.charts.chunking",
  analyzer: "experimentos.charts.analyzer",
  retrieval: "experimentos.charts.retrieval",
  rerank: "experimentos.charts.rerank",
  k: "experimentos.charts.k",
};

const CHART_FACTORS: FactorName[] = ["chunking", "retrieval", "rerank", "k"];

interface FactorChartsProps {
  result: ExperimentResult;
}

function levelLabel(factor: FactorName, level: string): string {
  if (factor === "rerank") {
    return level === "1" ? t("common.yes") : t("common.no");
  }
  return level;
}

function chartRows(factor: FactorName, points: FactorPoint[]) {
  return points.map((point) => ({
    level: levelLabel(factor, point.level),
    value: point.value,
    error: [point.value - point.ciLow, point.ciHigh - point.value],
    ciLow: point.ciLow,
    ciHigh: point.ciHigh,
    n: point.n,
  }));
}

/** 2×2 factor-effect charts: mean nDCG per level with 95% CI whiskers (S50). */
export function FactorCharts({ result }: FactorChartsProps) {
  const factors = CHART_FACTORS.map((factor) => ({
    factor,
    points: factorChartData(result, factor),
  })).filter((item) => item.points.length > 0);

  return (
    <Card title={t("experimentos.charts.title")} bodyClassName="p-4">
      {factors.length === 0 ? (
        <p className="text-sm text-muted">{t("experimentos.charts.empty")}</p>
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {factors.map(({ factor, points }) => {
            const data = chartRows(factor, points);
            const domain = factorAxisDomain(points);
            const diverging = domain[0] < 0;
            return (
              <figure key={factor} className="min-w-0" data-testid={`factor-chart-${factor}`}>
                <figcaption className="mb-2 flex items-baseline justify-between gap-2 text-xs font-medium uppercase tracking-[0.04em] text-muted">
                  <span>{t(FACTOR_LABELS[factor])}</span>
                  <span className="normal-case tracking-normal text-subtle">
                    {t("experimentos.charts.metric", { k: result.spec.reference_k })}
                  </span>
                </figcaption>
                <div className="h-48 w-full" aria-hidden="true" inert>
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data} margin={{ top: 16, right: 8, bottom: 4, left: -16 }}>
                      <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" />
                      <XAxis
                        dataKey="level"
                        tick={{ fill: "var(--text-muted)", fontSize: 12 }}
                        stroke="var(--border)"
                      />
                      <YAxis
                        domain={domain}
                        tick={{ fill: "var(--text-muted)", fontSize: 12 }}
                        stroke="var(--border)"
                      />
                      <ChartTooltip
                        contentStyle={{
                          background: "var(--surface)",
                          border: "1px solid var(--border)",
                          color: "var(--text)",
                          fontSize: 12,
                        }}
                      />
                      {diverging ? (
                        <ReferenceLine y={0} stroke="var(--text-subtle)" strokeDasharray="3 3" />
                      ) : null}
                      <Bar dataKey="value" name={t("experimentos.charts.value")} fill="var(--accent)">
                        <ErrorBar
                          dataKey="error"
                          width={4}
                          stroke="var(--text-muted)"
                          strokeWidth={1.5}
                        />
                        <LabelList
                          dataKey="value"
                          position="top"
                          formatter={(value: unknown) =>
                            typeof value === "number" ? value.toFixed(3) : String(value)
                          }
                          fill="var(--text-muted)"
                          fontSize={11}
                        />
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
                <ul className="sr-only">
                  {points.map((point) => (
                    <li key={point.level}>
                      {t("experimentos.charts.point", {
                        level: levelLabel(factor, point.level),
                        value: point.value.toFixed(4),
                        low: point.ciLow.toFixed(4),
                        high: point.ciHigh.toFixed(4),
                        n: point.n,
                      })}
                    </li>
                  ))}
                </ul>
              </figure>
            );
          })}
        </div>
      )}
    </Card>
  );
}
