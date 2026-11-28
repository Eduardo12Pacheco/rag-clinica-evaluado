import { AlertTriangle } from "lucide-react";

import type { ChunkView } from "../../api/types";
import { Badge } from "../../components/ui/Badge";
import { Skeleton } from "../../components/ui/Skeleton";
import { t } from "../../i18n/es-EC";
import { cn } from "../../components/ui/utils";
import { formatInteger } from "../../lib/format";

interface ChunkListProps {
  chunks: ChunkView[];
  isLoading: boolean;
  selectedChunkId: string | null;
  onSelect: (chunkId: string) => void;
}

/** Chunk list of the viewer's left pane. */
export function ChunkList({ chunks, isLoading, selectedChunkId, onSelect }: ChunkListProps) {
  if (isLoading) {
    return (
      <div className="space-y-2" data-testid="chunk-list-loading">
        {Array.from({ length: 5 }, (_, index) => (
          <Skeleton key={`chunk-skeleton-${String(index)}`} className="h-14 w-full" />
        ))}
      </div>
    );
  }

  if (chunks.length === 0) {
    return <p className="px-1 py-6 text-center text-sm text-muted">{t("documentos.viewer.chunksEmpty")}</p>;
  }

  return (
    <ul className="space-y-1" data-testid="chunk-list">
      {chunks.map((chunk) => {
        const selected = chunk.chunk_id === selectedChunkId;
        return (
          <li key={chunk.chunk_id}>
            <button
              type="button"
              data-chunk-id={chunk.chunk_id}
              aria-label={t("documentos.viewer.selectChunk", { ordinal: chunk.ordinal + 1 })}
              aria-pressed={selected}
              onClick={() => onSelect(chunk.chunk_id)}
              className={cn(
                "w-full rounded-[var(--radius-sm)] border border-transparent px-2 py-2 text-left transition-colors hover:bg-surface-2",
                selected && "border-accent bg-accent-soft",
              )}
            >
              <span className="flex items-center justify-between gap-2">
                <span className="font-mono text-xs text-muted">{`#${String(chunk.ordinal + 1).padStart(4, "0")}`}</span>
                <span className="text-xs text-subtle">
                  {t("documentos.viewer.chars", { value: formatInteger(chunk.text.length) })}
                </span>
              </span>
              <span className="mt-0.5 block truncate text-sm text-fg">
                {chunk.heading_path.join(" › ") || chunk.chunk_id}
              </span>
              {chunk.risk_flags.length > 0 ? (
                <span className="mt-1 inline-flex">
                  <Badge tone="warning" icon={<AlertTriangle size={12} aria-hidden="true" />}>
                    {t("documentos.viewer.flagged")}
                  </Badge>
                </span>
              ) : null}
            </button>
          </li>
        );
      })}
    </ul>
  );
}
