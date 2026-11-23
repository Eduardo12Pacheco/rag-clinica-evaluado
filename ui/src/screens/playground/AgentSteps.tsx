import { ChevronDown } from "lucide-react";
import { useState } from "react";

import type { GuardOutcome } from "../../api/types";
import { TraceTimeline, type TraceStep } from "../../components/domain/TraceTimeline";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { t, type TranslationKey } from "../../i18n/es-EC";

const GUARD_KEYS: Record<GuardOutcome["action"], TranslationKey> = {
  pass: "playground.guard.pass",
  injection: "playground.guard.injection",
  emergency: "playground.guard.emergency",
  medical: "playground.guard.medical",
};

interface AgentStepsProps {
  trace: TraceStep[];
  guard: GuardOutcome | null;
  subQueries: string[];
  rounds: number;
  isStreaming: boolean;
}

/** Collapsed agent-step timeline with guard decision, sub-queries and rounds (S48). */
export function AgentSteps({ trace, guard, subQueries, rounds, isStreaming }: AgentStepsProps) {
  const [open, setOpen] = useState(false);

  return (
    <div className="rounded-[var(--radius-sm)] border border-border" data-testid="agent-steps">
      <Button
        variant="ghost"
        size="sm"
        className="w-full justify-between px-3"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
        icon={
          <ChevronDown
            size={14}
            aria-hidden="true"
            className={`transition-transform ${open ? "rotate-180" : ""}`}
          />
        }
      >
        {open ? t("playground.steps.collapse") : t("playground.steps.expand")}
      </Button>
      {open ? (
        <div className="space-y-3 border-t border-border p-3">
          <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
            <Badge tone={guard && guard.action !== "pass" ? "warning" : "success"}>
              {t("playground.steps.guard", { action: t(GUARD_KEYS[guard?.action ?? "pass"]) })}
            </Badge>
            <span>{t("playground.steps.rounds", { count: rounds })}</span>
            {isStreaming ? <span>{t("playground.asking")}</span> : null}
          </div>
          {subQueries.length > 0 ? (
            <div className="space-y-1">
              <p className="text-xs font-medium uppercase tracking-[0.04em] text-muted">
                {t("playground.steps.subqueries")}
              </p>
              <div className="flex flex-wrap gap-1">
                {subQueries.map((query) => (
                  <Badge key={query} tone="accent">
                    {query}
                  </Badge>
                ))}
              </div>
            </div>
          ) : null}
          <TraceTimeline steps={trace} />
        </div>
      ) : null}
    </div>
  );
}
