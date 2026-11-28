import type { ExperimentListItem } from "../../api/types";
import { StatusBadge } from "../../components/domain/StatusBadge";
import { EmptyState } from "../../components/ui/EmptyState";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { Pane } from "../../components/ui/Pane";
import { Skeleton } from "../../components/ui/Skeleton";
import { t } from "../../i18n/es-EC";
import { cn } from "../../components/ui/utils";
import { formatMetric, formatDate } from "../../lib/format";
import { experimentNameLabel, metricLabel } from "../../lib/labels";

interface RunListProps {
  runs: ExperimentListItem[];
  selectedId: string | null;
  isLoading: boolean;
  error: string | null;
  onSelect: (id: string) => void;
  onRetry: () => void;
}

/** Left pane listing experiment runs with status and progress (S50). */
export function RunList({
  runs,
  selectedId,
  isLoading,
  error,
  onSelect,
  onRetry,
}: RunListProps) {
  return (
    <Pane
      title={t("experimentos.list.title")}
      className="w-[320px] shrink-0 border-r border-border"
      bodyClassName="p-2"
    >
      <div data-testid="experiment-run-list" className="space-y-1">
        {isLoading ? (
          <div className="space-y-2 p-2" data-testid="experiment-list-loading">
            {Array.from({ length: 4 }, (_, index) => (
              <Skeleton key={index} className="h-14 w-full" />
            ))}
          </div>
        ) : error ? (
          <div className="p-2">
            <ErrorBanner message={error} onRetry={onRetry} />
          </div>
        ) : runs.length === 0 ? (
          <EmptyState title={t("empty.title")} body={t("experimentos.list.empty")} />
        ) : (
          runs.map((run) => {
            const selected = run.id === selectedId;
            return (
              <button
                key={run.id}
                type="button"
                aria-current={selected ? "true" : undefined}
                onClick={() => onSelect(run.id)}
                className={cn(
                  "w-full rounded-[var(--radius-sm)] border border-transparent px-3 py-2 text-left transition-colors hover:bg-surface-2",
                  selected && "border-border bg-accent-soft",
                )}
              >
                <span className="flex items-center justify-between gap-2">
                  <span className="min-w-0 truncate text-sm font-medium text-fg">{experimentNameLabel(run.name)}</span>
                  <StatusBadge status={run.status} />
                </span>
                <span
                  data-volatile
                  className={cn("mt-0.5 block truncate text-xs", selected ? "text-muted" : "text-subtle")}
                >
                  {formatDate(run.ts)}
                </span>
                {run.status === "running" ? (
                  <span
                    role="progressbar"
                    aria-label={t("badge.status.running")}
                    aria-valuenow={Math.round(run.progress * 100)}
                    aria-valuemin={0}
                    aria-valuemax={100}
                    className="mt-2 block h-1.5 overflow-hidden rounded-full bg-surface-2"
                  >
                    <span
                      className="block h-full rounded-full bg-accent"
                      style={{ width: `${Math.max(4, Math.round(run.progress * 100))}%` }}
                    />
                  </span>
                ) : null}
                {run.summary?.best ? (
                  <span className="mt-1 block truncate text-xs text-muted">
                    {t("experimentos.detail.bestMetric", {
                      metric: metricLabel(run.summary.best.metric),
                      value: formatMetric(run.summary.best.value),
                    })}
                  </span>
                ) : null}
              </button>
            );
          })
        )}
      </div>
    </Pane>
  );
}
