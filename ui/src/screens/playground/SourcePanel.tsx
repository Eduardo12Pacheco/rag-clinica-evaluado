import { FileText } from "lucide-react";
import { Link } from "react-router";

import type { RetrievedChunk } from "../../api/types";
import { ClassificationBadge } from "../../components/domain/ClassificationBadge";
import { EmptyState } from "../../components/ui/EmptyState";
import { t } from "../../i18n/es-EC";
import { formatMetric } from "../../lib/format";

interface SourcePanelProps {
  chunk: RetrievedChunk | null;
  quote: string | null;
}

interface QuoteSpan {
  start: number;
  end: number;
}

function escapeRegExp(value: string): string {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/** Locate the exact quote inside a chunk, tolerating whitespace differences. */
export function findQuoteSpan(text: string, quote: string | null): QuoteSpan | null {
  const trimmed = quote?.trim() ?? "";
  if (trimmed === "") {
    return null;
  }
  const direct = text.indexOf(trimmed);
  if (direct >= 0) {
    return { start: direct, end: direct + trimmed.length };
  }
  const pattern = trimmed
    .split(/\s+/)
    .map((part) => escapeRegExp(part))
    .join("\\s+");
  const match = new RegExp(pattern, "i").exec(text);
  return match != null ? { start: match.index, end: match.index + match[0].length } : null;
}

function score(value: number | null | undefined, digits: number): string {
  return formatMetric(value, digits);
}

/** Selected source card with the cited sentence highlighted (S48, T28). */
export function SourcePanel({ chunk, quote }: SourcePanelProps) {
  if (chunk === null) {
    return <EmptyState icon={FileText} title={t("playground.source.title")} body={t("playground.source.empty")} />;
  }

  const span = findQuoteSpan(chunk.text, quote);
  const before = span != null ? chunk.text.slice(0, span.start) : chunk.text;
  const marked = span != null ? chunk.text.slice(span.start, span.end) : "";
  const after = span != null ? chunk.text.slice(span.end) : "";

  return (
    <div className="space-y-4" data-testid="source-panel">
      <div className="space-y-1">
        <h3 className="text-[15px] font-semibold text-fg">{chunk.doc_title}</h3>
        <p className="text-xs text-muted">{chunk.heading_path.join(" › ")}</p>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <ClassificationBadge classification={chunk.classification} />
        <span className="text-xs text-muted">
          {t("playground.source.version", { version: chunk.version })}
        </span>
        <span className="text-xs text-muted" data-testid="source-rank">
          {t("playground.source.rank", { rank: chunk.rank })}
        </span>
      </div>
      <p className="whitespace-pre-wrap text-sm leading-[22px] text-fg" data-testid="source-text">
        {before}
        {marked !== "" ? <mark className="rounded bg-accent-soft px-0.5 text-fg">{marked}</mark> : null}
        {after}
      </p>
      <dl className="grid grid-cols-2 gap-x-4 gap-y-1 border-t border-border pt-3" data-testid="source-scores">
        <dt className="text-xs text-muted">{t("playground.retrieval.bm25")}</dt>
        <dd className="text-right font-mono text-xs tabular-nums text-fg">
          {score(chunk.scores.bm25_score, 2)}
        </dd>
        <dt className="text-xs text-muted">{t("playground.retrieval.vector")}</dt>
        <dd className="text-right font-mono text-xs tabular-nums text-fg">
          {score(chunk.scores.vector_distance, 2)}
        </dd>
        <dt className="text-xs text-muted">{t("playground.retrieval.rrf")}</dt>
        <dd className="text-right font-mono text-xs tabular-nums text-fg">
          {score(chunk.scores.rrf, 2)}
        </dd>
        <dt className="text-xs text-muted">{t("playground.retrieval.rerank")}</dt>
        <dd className="text-right font-mono text-xs tabular-nums text-fg">
          {score(chunk.scores.rerank, 2)}
        </dd>
      </dl>
      <Link
        to={`/documentos/${encodeURIComponent(chunk.doc_id)}`}
        className="inline-flex text-sm font-medium text-accent underline-offset-2 hover:underline"
      >
        {t("playground.source.open")}
      </Link>
    </div>
  );
}
