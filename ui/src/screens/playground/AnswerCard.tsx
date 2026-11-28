import { CheckCircle2, MessageSquare, TriangleAlert } from "lucide-react";

import type { Answer, Citation } from "../../api/types";
import { StatusBadge } from "../../components/domain/StatusBadge";
import { Badge } from "../../components/ui/Badge";
import { Card } from "../../components/ui/Card";
import { EmptyState } from "../../components/ui/EmptyState";
import { Skeleton } from "../../components/ui/Skeleton";
import { t, type TranslationKey } from "../../i18n/es-EC";
import { formatInteger, formatLatency } from "../../lib/format";
import type { TraceStep } from "../../components/domain/TraceTimeline";
import { AgentSteps } from "./AgentSteps";
import { AnswerText } from "./CitationChip";

const JUDGE_LABELS: Record<string, TranslationKey> = {
  off: "playground.options.judge.off",
  deterministic: "playground.options.judge.deterministic",
  llm: "playground.options.judge.llm",
};

function judgeLabel(judge: string): string {
  const key = JUDGE_LABELS[judge];
  return key != null ? t(key) : judge;
}

interface AnswerCardProps {
  answer: Answer | null;
  isStreaming: boolean;
  trace: TraceStep[];
  rounds: number;
  onSelectCitation: (citation: Citation) => void;
}

/** Answer card: status, answer with inline citations, verification and agent steps. */
export function AnswerCard({ answer, isStreaming, trace, rounds, onSelectCitation }: AnswerCardProps) {
  const groundedness = answer?.groundedness ?? null;
  const status = answer?.status ?? null;

  return (
    <Card
      title={t("playground.answer.title")}
      action={
        status ? (
          <StatusBadge status={status} />
        ) : isStreaming ? (
          <Badge tone="accent">{t("playground.asking")}</Badge>
        ) : null
      }
    >
      {answer === null && isStreaming ? (
        <div className="space-y-2" data-testid="answer-loading">
          <Skeleton className="h-4 w-11/12" />
          <Skeleton className="h-4 w-10/12" />
          <Skeleton className="h-4 w-7/12" />
        </div>
      ) : answer === null ? (
        <EmptyState icon={MessageSquare} title={t("playground.empty.title")} body={t("playground.answer.empty")} />
      ) : (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
            <span data-volatile>
              <Badge tone="neutral">
                {t("playground.answer.latency")}: {formatLatency(answer.latency_ms)}
              </Badge>
            </span>
            <span data-volatile>
              <Badge tone="neutral">
                {formatInteger(answer.usage.prompt + answer.usage.completion)} {t("playground.answer.tokens")}
              </Badge>
            </span>
            {answer.partial ? <Badge tone="warning">{t("playground.answer.partial")}</Badge> : null}
          </div>

          <div data-testid="answer-text">
            <AnswerText text={answer.text} citations={answer.citations} onSelect={onSelectCitation} />
          </div>

          <div className="flex flex-wrap items-center gap-2 border-t border-border pt-2 text-xs text-muted">
            <span className="font-medium">{t("playground.answer.verification")}</span>
            {groundedness ? (
              <Badge
                tone={groundedness.supported === groundedness.total ? "success" : "warning"}
                icon={
                  groundedness.supported === groundedness.total ? (
                    <CheckCircle2 size={12} aria-hidden="true" />
                  ) : (
                    <TriangleAlert size={12} aria-hidden="true" />
                  )
                }
              >
                {t("playground.answer.supported", {
                  supported: groundedness.supported,
                  total: groundedness.total,
                })}
              </Badge>
            ) : (
              <span>{t("playground.answer.noVerification")}</span>
            )}
            {groundedness ? (
              <span>{t("playground.answer.judge", { judge: judgeLabel(groundedness.judge) })}</span>
            ) : null}
          </div>

          <AgentSteps
            trace={trace}
            guard={answer.guard}
            subQueries={answer.sub_queries}
            rounds={rounds}
            isStreaming={isStreaming}
          />
        </div>
      )}
    </Card>
  );
}
