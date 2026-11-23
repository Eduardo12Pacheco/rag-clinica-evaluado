import { Fragment, type ReactNode } from "react";

import type { Citation } from "../../api/types";
import { t } from "../../i18n/es-EC";

interface CitationChipProps {
  n: number;
  citation: Citation | undefined;
  onSelect: (citation: Citation) => void;
}

const MARKER = /\[(\d{1,2}(?:\s*,\s*\d{1,2})*)\]/g;

/** A clickable inline `[n]` citation token; plain text when no source matches. */
export function CitationChip({ n, citation, onSelect }: CitationChipProps) {
  if (!citation) {
    return <span className="text-muted">{`[${String(n)}]`}</span>;
  }
  return (
    <button
      type="button"
      aria-label={t("playground.citation", { n, title: citation.doc_title })}
      onClick={() => onSelect(citation)}
      className="mx-0.5 inline-flex h-5 items-center rounded-[var(--radius-sm)] bg-accent-soft px-1.5 text-xs font-medium text-accent transition-colors hover:opacity-80"
    >
      {`[${String(n)}]`}
    </button>
  );
}

interface AnswerTextProps {
  text: string;
  citations: Citation[];
  onSelect: (citation: Citation) => void;
}

/** Render answer text as React text nodes, turning `[n]` markers into chips. */
export function AnswerText({ text, citations, onSelect }: AnswerTextProps) {
  const byNumber = new Map(citations.map((citation) => [citation.n, citation]));
  const parts: ReactNode[] = [];
  let last = 0;
  let match = MARKER.exec(text);
  let key = 0;
  while (match !== null) {
    const start = match.index;
    if (start > last) {
      parts.push(<Fragment key={`text-${String(key)}`}>{text.slice(last, start)}</Fragment>);
      key += 1;
    }
    const numbers = (match[1] ?? "")
      .split(",")
      .map((value) => Number.parseInt(value.trim(), 10))
      .filter((value) => Number.isFinite(value));
    for (const n of numbers) {
      parts.push(
        <CitationChip key={`cite-${String(key)}-${String(n)}`} n={n} citation={byNumber.get(n)} onSelect={onSelect} />,
      );
    }
    last = start + match[0].length;
    match = MARKER.exec(text);
  }
  if (last < text.length) {
    parts.push(<Fragment key="tail">{text.slice(last)}</Fragment>);
  }
  return <p className="whitespace-pre-wrap text-sm leading-[22px] text-fg">{parts}</p>;
}
