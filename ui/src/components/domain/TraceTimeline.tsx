import { ChevronRight } from "lucide-react";
import { useState } from "react";

import { t } from "../../i18n/es-EC";
import { traceNodeLabel } from "../../lib/labels";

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

/** Vertical node timeline with relative duration bars and collapsed JSON (DESIGN §4). */
export function TraceTimeline({ steps, title }: TraceTimelineProps) {
  const [expanded, setExpanded] = useState<string | null>(null);
  const maxDuration = Math.max(0, ...steps.map((step) => step.duration_ms));

  return (
    <div className="space-y-1" data-testid="trace-timeline">
      {title ? <p className="text-xs font-medium uppercase tracking-[0.04em] text-muted">{title}</p> : null}
      {steps.length === 0 ? <p className="text-sm text-muted">—</p> : null}
      {steps.map((step, index) => {
        const key = `${step.node}-${index}`;
        const width = maxDuration > 0 ? Math.max(4, Math.round((step.duration_ms / maxDuration) * 100)) : 4;
        const isOpen = expanded === key;
        return (
          <div key={key} className="rounded-[var(--radius-sm)] border border-border">
            <button
              type="button"
              className="flex w-full items-center gap-2 px-2 py-1.5 text-left text-sm"
              aria-expanded={isOpen}
              onClick={() => setExpanded(isOpen ? null : key)}
            >
              <ChevronRight
                size={14}
                aria-hidden="true"
                className={`shrink-0 text-muted transition-transform ${isOpen ? "rotate-90" : ""}`}
              />
              <span className="w-44 shrink-0">
                <span className="block truncate text-[13px] text-fg">{traceNodeLabel(step.node)}</span>
                <span className="block truncate font-mono text-[10px] text-subtle">{step.node}</span>
              </span>
              <span className="h-1.5 flex-1 overflow-hidden rounded-full bg-surface-2">
                <span
                  className="block h-full rounded-full bg-accent"
                  style={{ width: `${width}%` }}
                />
              </span>
              <span className="w-16 shrink-0 text-right font-mono text-xs tabular-nums text-muted">
                {t("common.millis", { value: Math.round(step.duration_ms) })}
              </span>
            </button>
            {step.summary ? <p className="px-8 pb-1 text-xs text-muted">{step.summary}</p> : null}
            {isOpen ? (
              <pre className="mx-2 mb-2 max-h-52 overflow-auto rounded bg-surface-2 p-2 font-mono text-xs text-fg">
                {JSON.stringify(step.data ?? {}, null, 2)}
              </pre>
            ) : null}
          </div>
        );
      })}
    </div>
  );
}
