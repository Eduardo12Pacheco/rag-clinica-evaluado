import { Fragment, useEffect, useRef, type ReactNode } from "react";

import type { ChunkView } from "../../api/types";
import { t } from "../../i18n/es-EC";
import { cn } from "../../components/ui/utils";

interface TextWithSpansProps {
  text: string;
  chunks: ChunkView[];
  selectedChunkId: string | null;
  onSelect: (chunkId: string) => void;
}

/** Canonical text with alternating chunk tints and the selected span outlined (S49). */
export function TextWithSpans({ text, chunks, selectedChunkId, onSelect }: TextWithSpansProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const ordered = [...chunks].sort((left, right) => left.start - right.start);
  const parts: ReactNode[] = [];
  let cursor = 0;

  ordered.forEach((chunk, index) => {
    const start = Math.max(cursor, chunk.start);
    const end = Math.min(text.length, chunk.end);
    if (end <= start) {
      return;
    }
    if (start > cursor) {
      parts.push(<Fragment key={`gap-${String(index)}`}>{text.slice(cursor, start)}</Fragment>);
    }
    const selected = chunk.chunk_id === selectedChunkId;
    const ordinal = chunk.ordinal + 1;
    parts.push(
      <span
        key={chunk.chunk_id}
        data-chunk-id={chunk.chunk_id}
        data-testid={selected ? "selected-chunk-span" : "chunk-span"}
        role="button"
        tabIndex={0}
        aria-label={t("documentos.viewer.selectChunk", { ordinal })}
        aria-pressed={selected}
        onClick={() => onSelect(chunk.chunk_id)}
        onKeyDown={(event) => {
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            onSelect(chunk.chunk_id);
          }
        }}
        className={cn(
          "cursor-pointer rounded-[2px] transition-shadow",
          index % 2 === 0 ? "bg-surface-2" : "bg-accent-soft",
          selected && "ring-2 ring-accent ring-offset-1 ring-offset-surface",
        )}
      >
        {text.slice(start, end)}
      </span>,
    );
    cursor = end;
  });

  if (cursor < text.length) {
    parts.push(<Fragment key="tail">{text.slice(cursor)}</Fragment>);
  }

  useEffect(() => {
    if (selectedChunkId === null || containerRef.current === null) {
      return;
    }
    const target = containerRef.current.querySelector<HTMLElement>(
      `[data-chunk-id="${selectedChunkId}"]`,
    );
    target?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [selectedChunkId]);

  return (
    <div
      ref={containerRef}
      className="whitespace-pre-wrap text-sm leading-[24px] text-fg"
      data-testid="document-text"
    >
      {parts}
    </div>
  );
}
