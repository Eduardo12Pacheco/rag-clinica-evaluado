import { FileText } from "lucide-react";
import { Link } from "react-router";

import type { RetrievedChunk } from "../../api/types";
import { ClassificationBadge } from "../../components/domain/ClassificationBadge";
import { EmptyState } from "../../components/ui/EmptyState";
import { t } from "../../i18n/es-EC";

interface SourcePanelProps {
  chunk: RetrievedChunk | null;
  quote: string | null;
}

/** Selected source card with the cited sentence highlighted (S48). */
export function SourcePanel({ chunk, quote }: SourcePanelProps) {
  if (chunk === null) {
    return <EmptyState icon={FileText} title={t("playground.source.title")} body={t("playground.source.empty")} />;
  }

  const trimmed = quote?.trim() ?? "";
  const index = trimmed === "" ? -1 : chunk.text.indexOf(trimmed);
  const before = index >= 0 ? chunk.text.slice(0, index) : chunk.text;
  const marked = index >= 0 ? chunk.text.slice(index, index + trimmed.length) : "";
  const after = index >= 0 ? chunk.text.slice(index + trimmed.length) : "";

  return (
    <div className="space-y-3" data-testid="source-panel">
      <div className="space-y-1">
        <h3 className="text-[15px] font-semibold text-fg">{chunk.doc_title}</h3>
        <p className="text-xs text-muted">{chunk.heading_path.join(" › ")}</p>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <ClassificationBadge classification={chunk.classification} />
        <span className="text-xs text-muted">
          {t("playground.source.version", { version: chunk.version })}
        </span>
      </div>
      <p className="whitespace-pre-wrap text-sm leading-[22px] text-fg" data-testid="source-text">
        {before}
        {marked !== "" ? <mark className="rounded bg-accent-soft px-0.5 text-fg">{marked}</mark> : null}
        {after}
      </p>
      <Link
        to={`/documentos/${encodeURIComponent(chunk.doc_id)}`}
        className="inline-flex text-sm font-medium text-accent underline-offset-2 hover:underline"
      >
        {t("playground.source.open")}
      </Link>
    </div>
  );
}
