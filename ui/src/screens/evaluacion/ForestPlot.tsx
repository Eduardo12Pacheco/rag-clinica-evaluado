import type { EvalReport, MetricSummary } from "../../api/types";
import { Badge } from "../../components/ui/Badge";
import { Card } from "../../components/ui/Card";
import { Tooltip } from "../../components/ui/Tooltip";
import { t } from "../../i18n/es-EC";
import { formatCiPercent, formatMetric, formatPercent } from "../../lib/format";
import {
  buildForestGroups,
  type ForestRow,
  SMALL_SAMPLE_THRESHOLD,
} from "./evaluationData";

interface ForestPlotProps {
  report: EvalReport;
  previousMetrics?: Record<string, MetricSummary> | null;
}

const ROW_GRID =
  "grid grid-cols-[minmax(116px,150px)_minmax(0,1fr)_54px_72px] items-center gap-2";

function percentLeft(value: number): string {
  return `${value * 100}%`;
}

function rowLabel(row: ForestRow): string {
  return t(row.labelKey, row.hasK ? { k: row.k } : undefined);
}

function rowTooltip(row: ForestRow): string {
  return [
    rowLabel(row),
    formatCiPercent(row.ciLow, row.ciHigh),
    t("evaluacion.metrics.target", { value: formatPercent(row.target) }),
    row.smallSample ? t("evaluacion.forest.smallSample") : null,
  ]
    .filter((part): part is string => part != null)
    .join(" · ");
}

function ForestRowView({ row }: { row: ForestRow }) {
  const label = rowLabel(row);
  const tooltip = `${rowLabel(row)}: ${t(row.definitionKey)} ${t("evaluacion.metrics.target", {
    value: formatPercent(row.target),
  })}`;

  return (
    <div
      className={`${ROW_GRID} border-b border-border/60 py-0 last:border-b-0`}
      data-testid={`forest-row-${row.name}`}
      data-forest-row="true"
      data-metric={row.name}
    >
      <div className="min-w-0">
        <Tooltip label={`${tooltip} ${t("evaluacion.metrics.n", { n: row.n })}`}>
          <span
            tabIndex={0}
            aria-label={`${tooltip} ${t("evaluacion.metrics.n", { n: row.n })}`}
            className="block truncate text-xs font-medium text-fg"
          >
            {label}
          </span>
        </Tooltip>
        {row.smallSample ? (
          <Badge
            tone="warning"
            className="mt-0"
            title={t("evaluacion.forest.smallSampleHint", { threshold: SMALL_SAMPLE_THRESHOLD })}
          >
            {t("evaluacion.forest.smallSample")}
          </Badge>
        ) : null}
        <span className="sr-only">
          {`${label}: ${formatPercent(row.mean)}, ${formatCiPercent(row.ciLow, row.ciHigh)}, ${t(
            "evaluacion.metrics.n",
            { n: row.n },
          )}${row.constantCi ? `, ${t("evaluacion.forest.noCi")}` : ""}`}
        </span>
      </div>

      <div
        className="relative h-5"
        aria-hidden="true"
        data-testid="forest-track"
        title={rowTooltip(row)}
      >
        <div className="absolute inset-x-0 top-1/2 h-px bg-border" />
        <span
          data-testid="forest-target-line"
          className="absolute inset-y-0 border-l border-dashed border-[var(--text-subtle)]"
          style={{ left: percentLeft(row.target) }}
        />
        {row.previousMean != null ? (
          <span
            data-testid="forest-previous-marker"
            className="absolute top-1/2 h-2.5 w-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full border border-[var(--text-subtle)] bg-surface"
            style={{ left: percentLeft(row.previousMean) }}
          />
        ) : null}
        {row.constantCi ? null : (
          <>
            <span
              data-testid="forest-ci"
              className="absolute top-1/2 h-0.5 -translate-y-1/2 rounded-full bg-accent opacity-50"
              style={{
                left: percentLeft(row.ciLow),
                width: percentLeft(Math.max(0, row.ciHigh - row.ciLow)),
              }}
            />
            <span
              className="absolute top-1/2 h-2.5 -translate-x-1/2 -translate-y-1/2 border-l border-accent"
              style={{ left: percentLeft(row.ciLow) }}
            />
            <span
              className="absolute top-1/2 h-2.5 -translate-x-1/2 -translate-y-1/2 border-l border-accent"
              style={{ left: percentLeft(row.ciHigh) }}
            />
          </>
        )}
        <span
          data-testid="forest-point"
          className="absolute top-1/2 h-2 w-2 -translate-x-1/2 -translate-y-1/2 rounded-full bg-accent ring-2 ring-surface"
          style={{ left: percentLeft(row.mean) }}
        />
      </div>

      <span className="text-right text-xs font-semibold tabular-nums text-fg">
        {formatPercent(row.mean)}
      </span>
      <span
        className="whitespace-nowrap text-right text-xs tabular-nums text-subtle"
        data-testid={row.constantCi ? "forest-no-ci" : undefined}
      >
        {t("evaluacion.metrics.n", { n: row.n })}
        {row.constantCi ? (
          <span className="block text-[10px]">{t("evaluacion.forest.noCi")}</span>
        ) : null}
      </span>
    </div>
  );
}

function Legend() {
  return (
    <div className="flex flex-wrap items-center justify-end gap-3 text-[11px] text-muted">
      <span className="inline-flex items-center gap-1.5">
        <span className="h-2 w-2 rounded-full bg-accent" aria-hidden="true" />
        {t("evaluacion.forest.legend.current")}
      </span>
      <span className="inline-flex items-center gap-1.5">
        <span
          className="h-2 w-2 rounded-full border border-[var(--text-subtle)] bg-surface"
          aria-hidden="true"
        />
        {t("evaluacion.forest.legend.previous")}
      </span>
      <span className="inline-flex items-center gap-1.5">
        <span className="h-3 border-l border-dashed border-[var(--text-subtle)]" aria-hidden="true" />
        {t("evaluacion.forest.legend.target")}
      </span>
    </div>
  );
}

/** Grouped point-estimate + 95 % CI forest plot for every evaluation metric (T28). */
export function ForestPlot({ report, previousMetrics = null }: ForestPlotProps) {
  const groups = buildForestGroups(report, previousMetrics);
  const violations = report.metrics["policy_violations"]?.mean;
  const ticks = [0, 25, 50, 75, 100];

  return (
    <Card title={t("evaluacion.metrics.title")} action={<Legend />} bodyClassName="p-4" className="h-full">
      {groups.length === 0 ? (
        <p className="text-sm text-muted">{t("evaluacion.metrics.empty")}</p>
      ) : (
        <div data-testid="eval-metrics">
          <div data-testid="eval-forest-plot" className="space-y-2">
            <div className={`${ROW_GRID} pb-0.5`} aria-hidden="true">
              <span />
              <div className="relative h-3 text-[10px] text-subtle" data-testid="forest-axis">
                {ticks.map((tick) => (
                  <span
                    key={tick}
                    className="absolute top-0 whitespace-nowrap"
                    style={{
                      left: `${String(tick)}%`,
                      transform:
                        tick === 0
                          ? "none"
                          : tick === 100
                            ? "translateX(-100%)"
                            : "translateX(-50%)",
                    }}
                  >
                    {formatPercent(tick / 100)}
                  </span>
                ))}
              </div>
              <span className="sr-only">{t("evaluacion.forest.axis")}</span>
              <span />
            </div>

            {groups.map((group) => (
              <section key={group.id} aria-label={t(group.labelKey)} data-testid={`forest-group-${group.id}`}>
                <header className="flex min-h-4 items-center justify-between gap-2">
                  <h3 className="text-xs font-medium uppercase tracking-[0.04em] text-muted">
                    {t(group.labelKey)}
                  </h3>
                  {group.id === "safety" && violations != null ? (
                    <Badge tone={violations > 0 ? "danger" : "success"}>
                      {t("evaluacion.safety.violations", { count: formatMetric(violations, 0) })}
                    </Badge>
                  ) : null}
                </header>
                {group.rows.map((row) => (
                  <ForestRowView key={row.name} row={row} />
                ))}
              </section>
            ))}
          </div>
        </div>
      )}
    </Card>
  );
}
