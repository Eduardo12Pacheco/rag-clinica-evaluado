import type { TraceRecord } from "../../api/types";
import { StatusBadge } from "../../components/domain/StatusBadge";
import { EmptyState } from "../../components/ui/EmptyState";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { Pane } from "../../components/ui/Pane";
import { Skeleton } from "../../components/ui/Skeleton";
import { t } from "../../i18n/es-EC";
import { cn } from "../../components/ui/utils";
import { formatMetric, formatRunDate } from "../formatMetrics";

interface TraceListProps {
  traces: TraceRecord[];
  selectedId: string | null;
  isLoading: boolean;
  error: string | null;
  onSelect: (id: string) => void;
  onRetry: () => void;
}

/** Left pane with recent run traces (S52). */
export function TraceList({
  traces,
  selectedId,
  isLoading,
  error,
  onSelect,
  onRetry,
}: TraceListProps) {
  return (
    <Pane
      title={t("trazas.list.title")}
      className="w-[320px] shrink-0 border-r border-border"
      bodyClassName="p-2"
    >
      <div data-testid="trace-list" className="space-y-1">
        {isLoading ? (
          <div className="space-y-2 p-2" data-testid="trace-list-loading">
            {Array.from({ length: 4 }, (_, index) => (
              <Skeleton key={index} className="h-16 w-full" />
            ))}
          </div>
        ) : error ? (
          <div className="p-2">
            <ErrorBanner message={error} onRetry={onRetry} />
          </div>
        ) : traces.length === 0 ? (
          <EmptyState title={t("empty.title")} body={t("trazas.list.empty")} />
        ) : (
          traces.map((trace) => {
            const selected = trace.id === selectedId;
            return (
              <button
                key={trace.id}
                type="button"
                aria-current={selected ? "true" : undefined}
                onClick={() => onSelect(trace.id)}
                className={cn(
                  "w-full rounded-[var(--radius-sm)] border border-transparent px-3 py-2 text-left transition-colors hover:bg-surface-2",
                  selected && "border-border bg-accent-soft",
                )}
              >
                <span className="flex items-center justify-between gap-2">
                  <span className={cn("text-xs", selected ? "text-muted" : "text-subtle")}>{formatRunDate(trace.ts)}</span>
                  <StatusBadge status={trace.status} />
                </span>
                <span className="mt-1 block truncate text-sm text-fg">
                  {trace.question_redacted}
                </span>
                <span className="mt-0.5 flex items-center justify-between text-xs text-muted">
                  <span>{t(`playground.role.${trace.role}`)}</span>
                  <span className="font-mono tabular-nums">
                    {t("common.millis", { value: formatMetric(trace.duration_ms, 1) })}
                  </span>
                </span>
              </button>
            );
          })
        )}
      </div>
    </Pane>
  );
}
