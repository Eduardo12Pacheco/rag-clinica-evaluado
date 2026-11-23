import {
  Bar,
  BarChart,
  CartesianGrid,
  LabelList,
  ResponsiveContainer,
  Tooltip as ChartTooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { ExperimentResult } from "../../api/types";
import { Card } from "../../components/ui/Card";
import { t, type TranslationKey } from "../../i18n/es-EC";

const FACTOR_LABELS: Record<string, string> = {
  chunking: "experimentos.charts.chunking",
  retrieval: "experimentos.charts.retrieval",
  rerank: "experimentos.charts.rerank",
  k: "experimentos.charts.k",
};

interface FactorChartsProps {
  result: ExperimentResult;
}

function levelLabel(factor: string, level: string): string {
  if (factor === "rerank") {
    return level === "1" || level === "true" ? t("common.yes") : t("common.no");
  }
  return level;
}

/** 2×2 factor-effect bar charts using token colours and printed values (S50). */
export function FactorCharts({ result }: FactorChartsProps) {
  const factors = Object.keys(FACTOR_LABELS).filter(
    (factor) => (Object.keys(result.factor_effects[factor] ?? {})).length > 0,
  );

  return (
    <Card title={t("experimentos.charts.title")} bodyClassName="p-4">
      {factors.length === 0 ? (
        <p className="text-sm text-muted">{t("experimentos.charts.empty")}</p>
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {factors.map((factor) => {
            const data = Object.entries(result.factor_effects[factor] ?? {}).map(
              ([level, value]) => ({
                level: levelLabel(factor, level),
                value,
              }),
            );
            return (
              <figure key={factor} className="min-w-0" data-testid={`factor-chart-${factor}`}>
                <figcaption className="mb-2 text-xs font-medium uppercase tracking-[0.04em] text-muted">
                  {t(FACTOR_LABELS[factor] as TranslationKey)}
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
                        domain={[0, 1]}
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
                      <Bar dataKey="value" name={t("experimentos.charts.value")} fill="var(--accent)">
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
                  {data.map((item) => (
                    <li key={item.level}>
                      {item.level}: {item.value.toFixed(4)}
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
