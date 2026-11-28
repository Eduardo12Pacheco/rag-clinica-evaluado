import type { TraceRecord } from "../../api/types";
import { StatusBadge } from "../../components/domain/StatusBadge";
import { TraceTimeline, type TraceStep } from "../../components/domain/TraceTimeline";
import { Badge } from "../../components/ui/Badge";
import { Card } from "../../components/ui/Card";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { Skeleton } from "../../components/ui/Skeleton";
import { Table, type Column } from "../../components/ui/Table";
import { t } from "../../i18n/es-EC";
import { channelLabel, llmTaskLabel } from "../../lib/labels";
import { formatMetric, formatRunDate } from "../formatMetrics";

interface TraceDetailProps {
  trace: TraceRecord | undefined;
  isLoading: boolean;
  error: string | null;
  onRetry: () => void;
}

interface LlmCallRow {
  task: string;
  model: string;
  prompt_tokens: number;
  completion_tokens: number;
  latency_ms: number;
}

function summaryText(summary: Record<string, unknown>): string {
  return Object.entries(summary)
    .map(([key, value]) => `${key}: ${String(value)}`)
    .join(" · ");
}

function asSteps(trace: TraceRecord): TraceStep[] {
  return (trace.data.nodes ?? []).map((node) => ({
    node: node.node,
    duration_ms: node.duration_ms,
    summary: summaryText(node.summary ?? {}),
    data: node.summary ?? {},
  }));
}

/** Trace timeline, LLM calls and retrieval summary (S52, DESIGN §4). */
export function TraceDetail({ trace, isLoading, error, onRetry }: TraceDetailProps) {
  if (isLoading) {
    return (
      <div className="space-y-4 p-6" data-testid="trace-detail-loading">
        <Skeleton className="h-16 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }
  if (error || !trace) {
    return (
      <div className="p-6">
        <ErrorBanner message={error ?? t("trazas.detail.error")} onRetry={onRetry} />
      </div>
    );
  }

  const steps = asSteps(trace);
  const llmCalls: LlmCallRow[] = (trace.data.llm_calls ?? []).map((call) => ({
    task: call.task,
    model: call.model,
    prompt_tokens: call.prompt_tokens,
    completion_tokens: call.completion_tokens,
    latency_ms: call.latency_ms,
  }));
  const retrievalCalls = trace.data.retrieval?.calls ?? [];

  const columns: Column<LlmCallRow>[] = [
    {
      key: "task",
      header: t("trazas.detail.llmTask"),
      render: (row) => (
        <span className="flex min-w-0 items-baseline gap-1.5">
          <span className="truncate">{llmTaskLabel(row.task)}</span>
          <span className="font-mono text-[11px] text-subtle">{row.task}</span>
        </span>
      ),
    },
    {
      key: "model",
      header: t("trazas.detail.llmModel"),
      render: (row) => <span className="font-mono text-xs">{row.model}</span>,
    },
    {
      key: "tokens",
      header: t("trazas.detail.llmTokens"),
      align: "right",
      render: (row) => row.prompt_tokens + row.completion_tokens,
    },
    {
      key: "latency",
      header: t("trazas.detail.llmLatency"),
      align: "right",
      render: (row) => formatMetric(row.latency_ms, 1),
    },
  ];

  return (
    <div className="space-y-4 overflow-y-auto p-6" data-testid="trace-detail">
      <div className="flex flex-wrap items-center gap-2">
        <StatusBadge status={trace.status} />
        <Badge tone="info">{t(`playground.role.${trace.role}`)}</Badge>
        <span className="text-xs text-muted">{formatRunDate(trace.ts)}</span>
      </div>

      <Card title={t("trazas.detail.question")} bodyClassName="p-4">
        <p className="text-sm text-fg">{trace.question_redacted}</p>
        <dl className="mt-3 grid grid-cols-2 gap-2 text-xs text-muted sm:grid-cols-4">
          <div>
            <dt>{t("trazas.detail.channel")}</dt>
            <dd className="text-fg">
              {channelLabel(trace.channel)}
              <span className="ml-1.5 font-mono text-[11px] text-subtle">{trace.channel}</span>
            </dd>
          </div>
          <div>
            <dt>{t("trazas.detail.duration")}</dt>
            <dd className="font-mono tabular-nums text-fg">
              {t("common.millis", { value: formatMetric(trace.duration_ms, 1) })}
            </dd>
          </div>
          <div>
            <dt>{t("trazas.detail.tokens")}</dt>
            <dd className="font-mono tabular-nums text-fg">
              {trace.prompt_tokens + trace.completion_tokens}
            </dd>
          </div>
          <div>
            <dt>{t("trazas.detail.retrieval")}</dt>
            <dd className="font-mono tabular-nums text-fg">{retrievalCalls.length}</dd>
          </div>
        </dl>
      </Card>

      <Card title={t("trazas.detail.retrieval")} bodyClassName="p-4">
        <p className="text-sm text-fg" data-testid="trace-retrieval-summary">
          {t("trazas.detail.retrievalCalls", { count: retrievalCalls.length })}
        </p>
        {retrievalCalls.length > 0 ? (
          <ul className="mt-2 space-y-1">
            {retrievalCalls.map((call, index) => (
              <li key={index} className="font-mono text-xs text-muted">
                {JSON.stringify(call)}
              </li>
            ))}
          </ul>
        ) : null}
      </Card>

      <Card title={t("trazas.detail.timeline")} bodyClassName="p-4">
        {steps.length === 0 ? (
          <p className="text-sm text-muted">{t("trazas.detail.noTimeline")}</p>
        ) : (
          <TraceTimeline steps={steps} />
        )}
      </Card>

      <Card title={t("trazas.detail.llmCalls")} bodyClassName="p-0">
        {llmCalls.length === 0 ? (
          <p className="p-4 text-sm text-muted">{t("trazas.detail.llmEmpty")}</p>
        ) : (
          <Table columns={columns} rows={llmCalls} getRowKey={(row) => `${row.task}-${row.model}-${row.latency_ms}`} pageSize={50} />
        )}
      </Card>
    </div>
  );
}
