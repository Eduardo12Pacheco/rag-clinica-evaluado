import { formatTraceDuration } from "../../lib/format";
import { traceNodeLabel } from "../../lib/labels";
import { TechnicalDetails } from "../ui/TechnicalDetails";

export interface TraceStep {
  node: string;
  duration_ms: number;
  status?: "ok" | "error" | "skipped";
  summary?: string;
  data?: Record<string, unknown>;
}

interface TraceTimelineProps {
  steps: TraceStep[];
  title?: string;
}

/** Vertical node timeline with relative duration bars and collapsed technical JSON (DESIGN §4). */
export function TraceTimeline({ steps, title }: TraceTimelineProps) {
  const maxDuration = Math.max(0, ...steps.map((step) => step.duration_ms));

  return (
    <div className="space-y-1" data-testid="trace-timeline">
      {title ? <p className="text-xs font-medium uppercase tracking-[0.04em] text-muted">{title}</p> : null}
      {steps.length === 0 ? <p className="text-sm text-muted">—</p> : null}
      {steps.map((step, index) => {
        const hasDuration = step.duration_ms > 0;
        const width =
          hasDuration && maxDuration > 0
            ? Math.max(4, Math.round((step.duration_ms / maxDuration) * 100))
            : 0;
        return (
          <div key={`${step.node}-${String(index)}`} className="rounded-[var(--radius-sm)] border border-border px-2 py-1.5">
            <div className="flex items-center gap-2">
              <span className="w-44 shrink-0">
                <span className="block truncate text-[13px] text-fg">{traceNodeLabel(step.node)}</span>
                <span className="block truncate font-mono text-[10px] text-subtle">{step.node}</span>
              </span>
              <span className="h-1.5 flex-1 overflow-hidden rounded-full bg-surface-2">
                {hasDuration ? (
                  <span
                    data-trace-bar
                    className="block h-full rounded-full bg-accent"
                    style={{ width: `${width}%` }}
                  />
                ) : null}
              </span>
              <span className="w-16 shrink-0 text-right font-mono text-xs tabular-nums text-muted">
                {formatTraceDuration(step.duration_ms)}
              </span>
            </div>
            {step.summary ? <p className="px-1 pb-0.5 pl-5 text-xs text-muted">{step.summary}</p> : null}
            <TechnicalDetails data={step.data ?? {}} className="pl-4" />
          </div>
        );
      })}
    </div>
  );
}
