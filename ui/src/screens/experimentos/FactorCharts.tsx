import type { ExperimentResult } from "../../api/types";
import { Card } from "../../components/ui/Card";
import { cn } from "../../components/ui/utils";
import { t, type TranslationKey } from "../../i18n/es-EC";
import { chunkingLabel, retrievalLabel } from "../../lib/labels";
import { formatCi, formatMetric, formatSignedDelta } from "../../lib/format";
import {
  factorAxisDomain,
  factorComparisons,
  type FactorComparison,
  type FactorComparisonSet,
  type FactorName,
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
  if (factor === "retrieval") {
    return retrievalLabel(level);
  }
  if (factor === "chunking") {
    return chunkingLabel(level);
  }
  if (factor === "k") {
    return `k=${level}`;
  }
  return level;
}

function position(value: number, domain: [number, number]): number {
  const [low, high] = domain;
  const span = high - low;
  if (span <= 0) {
    return 0;
  }
  return Math.min(100, Math.max(0, ((value - low) / span) * 100));
}

function deltaValue(point: FactorComparison): string {
  if (point.isBaseline) {
    return t("experimentos.charts.baseline");
  }
  return formatSignedDelta(point.delta);
}

function deltaLabel(point: FactorComparison): string {
  return point.isBaseline
    ? t("experimentos.charts.baseline")
    : t("experimentos.charts.delta", { value: deltaValue(point) });
}

function Axis({ domain, k }: { domain: [number, number]; k: number }) {
  const ticks = domain[0] < 0 ? [domain[0], 0, domain[1]] : [0, 0.5, 1];
  return (
    <div className="relative mt-1 h-4 text-[11px] text-subtle" aria-hidden="true">
      {ticks.map((tick) => (
        <span
          key={tick}
          className="absolute -translate-x-1/2 tabular-nums"
          style={{ left: `${position(tick, domain)}%` }}
        >
          {formatMetric(tick, 2)}
        </span>
      ))}
      <span className="sr-only">{t("experimentos.charts.axis", { k })}</span>
    </div>
  );
}

function FactorPlot({
  factor,
  comparisons,
  baseline,
  domain,
  referenceK,
}: {
  factor: FactorName;
  comparisons: FactorComparison[];
  baseline: FactorComparison;
  domain: [number, number];
  referenceK: number;
}) {
  const baselinePosition = position(baseline.value, domain);
  return (
    <figure className="min-w-0" data-testid={`factor-chart-${factor}`}>
      <figcaption className="mb-2 flex flex-wrap items-baseline justify-between gap-x-2 gap-y-1 text-xs font-medium uppercase tracking-[0.04em] text-muted">
        <span>{t(FACTOR_LABELS[factor])}</span>
        <span className="normal-case tracking-normal text-subtle">
          {t("experimentos.charts.metric", { k: referenceK })}
        </span>
      </figcaption>
      <div
        className="space-y-1.5"
        data-testid={`factor-plot-${factor}`}
        role="img"
        aria-label={`${t(FACTOR_LABELS[factor])}. ${t("experimentos.charts.legend")}`}
      >
        {comparisons.map((point) => {
          const delta = point.delta;
          const tone =
            point.isBaseline || point.overlapsBaseline
              ? "text-muted"
              : delta > 0
                ? "text-success-fg"
                : "text-danger-fg";
          const overlap = point.isBaseline
            ? ""
            : point.overlapsBaseline
              ? t("experimentos.charts.overlap")
              : t("experimentos.charts.noOverlap");
          return (
            <div
              key={point.level}
              className="grid min-w-0 grid-cols-[minmax(74px,96px)_minmax(0,1fr)_auto] items-center gap-2"
              data-testid={`factor-level-${factor}-${point.level}`}
              title={t("experimentos.charts.pointDelta", {
                level: levelLabel(factor, point.level),
                value: formatMetric(point.value),
                ci: formatCi(point.ciLow, point.ciHigh),
                n: point.n,
                delta: deltaValue(point),
                baseline: levelLabel(factor, baseline.level),
                overlap: overlap || t("experimentos.charts.baseline"),
              })}
            >
              <span
                className={cn(
                  "min-w-0 truncate font-mono text-[12px]",
                  point.isBaseline ? "text-fg" : "text-muted",
                )}
              >
                {levelLabel(factor, point.level)}
              </span>
              <div className="relative h-6">
                <span
                  aria-hidden="true"
                  className="absolute inset-x-0 top-1/2 h-px -translate-y-1/2 bg-border"
                />
                <span
                  aria-hidden="true"
                  className="absolute top-0 bottom-0 border-l border-dashed border-subtle"
                  style={{ left: `${baselinePosition}%` }}
                />
                <span
                  aria-hidden="true"
                  className="absolute top-1/2 h-2 -translate-y-1/2 rounded-full bg-subtle"
                  style={{
                    left: `${position(point.ciLow, domain)}%`,
                    width: `${Math.max(1, position(point.ciHigh, domain) - position(point.ciLow, domain))}%`,
                  }}
                />
                <span
                  aria-hidden="true"
                  className={cn(
                    "absolute top-1/2 h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-surface",
                    point.isBaseline ? "bg-accent" : "bg-fg",
                  )}
                  style={{ left: `${position(point.value, domain)}%` }}
                />
              </div>
              <span className="flex shrink-0 items-baseline justify-end gap-1.5 whitespace-nowrap">
                <span className="font-mono text-xs tabular-nums text-fg">
                  {formatMetric(point.value)}
                </span>
                <span className={cn("text-[11px] font-medium", tone)}>
                  {deltaLabel(point)}
                </span>
                {overlap ? <span className="text-[11px] text-subtle">{overlap}</span> : null}
              </span>
            </div>
          );
        })}
        <div className="grid grid-cols-[minmax(74px,96px)_minmax(0,1fr)_auto] gap-2">
          <span />
          <Axis domain={domain} k={referenceK} />
          <span />
        </div>
      </div>
      <p className="mt-1 truncate text-[11px] text-subtle" title={t("experimentos.charts.reference", {
        level: levelLabel(factor, baseline.level),
      })}>
        {t("experimentos.charts.reference", { level: levelLabel(factor, baseline.level) })}
      </p>
      <ul className="sr-only">
        {comparisons.map((point) => (
          <li key={point.level}>
            {t("experimentos.charts.pointDelta", {
              level: levelLabel(factor, point.level),
              value: formatMetric(point.value),
              ci: formatCi(point.ciLow, point.ciHigh),
              n: point.n,
              delta: deltaValue(point),
              baseline: levelLabel(factor, baseline.level),
              overlap: point.isBaseline
                ? t("experimentos.charts.baseline")
                : point.overlapsBaseline
                  ? t("experimentos.charts.overlap")
                  : t("experimentos.charts.noOverlap"),
            })}
          </li>
        ))}
      </ul>
    </figure>
  );
}

/** 2×2 dot plots: mean nDCG per factor level with 95 % CI and Δ vs. the reference (S50). */
export function FactorCharts({ result }: FactorChartsProps) {
  const factors = CHART_FACTORS.map((factor) => ({
    factor,
    set: factorComparisons(result, factor),
  })).filter(
    (item): item is { factor: FactorName; set: FactorComparisonSet } => item.set != null,
  );

  return (
    <Card title={t("experimentos.charts.title")} bodyClassName="p-4">
      {factors.length === 0 ? (
        <p className="text-sm text-muted">{t("experimentos.charts.empty")}</p>
      ) : (
        <>
          <p className="mb-4 text-[11px] text-subtle">{t("experimentos.charts.legend")}</p>
          <div className="grid grid-cols-1 gap-x-6 gap-y-5 lg:grid-cols-2">
            {factors.map(({ factor, set }) => (
              <FactorPlot
                key={factor}
                factor={factor}
                comparisons={set.comparisons}
                baseline={set.baseline}
                domain={factorAxisDomain(set.comparisons)}
                referenceK={result.spec.reference_k}
              />
            ))}
          </div>
        </>
      )}
    </Card>
  );
}
