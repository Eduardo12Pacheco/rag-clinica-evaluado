import { Check, X } from "lucide-react";
import { useEffect } from "react";

import type { Classification } from "../../api/types";
import { ClassificationBadge } from "../../components/domain/ClassificationBadge";
import { Badge } from "../../components/ui/Badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "../../components/ui/Tabs";
import { t } from "../../i18n/es-EC";
import { ShortId } from "../../components/ui/ShortId";
import { formatMetric } from "../../lib/format";
import type { ContextRow, RetrievalRow } from "./useQueryStream";
import { cn } from "../../components/ui/utils";

const SCORE_COLUMNS = [
  { key: "bm25", label: "playground.retrieval.bm25" },
  { key: "vector", label: "playground.retrieval.vector" },
  { key: "rrf", label: "playground.retrieval.rrf" },
  { key: "rerank", label: "playground.retrieval.rerank" },
] as const;

function formatScore(value: number | null | undefined, digits: number): string {
  return formatMetric(value, digits);
}

function scoreFor(row: RetrievalRow, key: (typeof SCORE_COLUMNS)[number]["key"]): string {
  if (row.scores === null) {
    return "—";
  }
  switch (key) {
    case "bm25":
      return formatScore(row.scores.bm25_score, 2);
    case "vector":
      return formatScore(row.scores.vector_distance, 2);
    case "rrf":
      return formatScore(row.scores.rrf, 3);
    case "rerank":
      return formatScore(row.scores.rerank, 2);
  }
}

interface RetrievalTableProps {
  rows: RetrievalRow[];
  contextRows: ContextRow[];
  subQueries: string[];
  selectedChunkId: string | null;
  onSelect: (chunkId: string, classification: Classification) => void;
  isStreaming: boolean;
}

/** Retrieval debug card with Recuperados / Contexto / Consultas tabs (S48). */
export function RetrievalTable({
  rows,
  contextRows,
  subQueries,
  selectedChunkId,
  onSelect,
  isStreaming,
}: RetrievalTableProps) {
  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (event.defaultPrevented || event.metaKey || event.ctrlKey || event.altKey) {
        return;
      }
      const target = event.target as HTMLElement | null;
      const tag = target?.tagName ?? "";
      if (["INPUT", "TEXTAREA", "SELECT", "BUTTON"].includes(tag) || target?.isContentEditable) {
        return;
      }
      if (rows.length === 0 || (event.key !== "j" && event.key !== "k")) {
        return;
      }
      event.preventDefault();
      const current = rows.findIndex((row) => row.chunk_id === selectedChunkId);
      const delta = event.key === "j" ? 1 : -1;
      const next = Math.min(rows.length - 1, Math.max(0, current + delta));
      const row = rows[next];
      if (row) {
        onSelect(row.chunk_id, row.classification);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onSelect, rows, selectedChunkId]);

  return (
    <section
      className="rounded-[var(--radius-md)] border border-border bg-surface shadow-[var(--shadow-1)]"
      data-testid="retrieval-debug"
    >
      <header className="flex min-h-14 items-center justify-between gap-3 border-b border-border px-4 py-2">
        <h3 className="text-[15px] font-semibold text-fg">{t("playground.retrieval.title")}</h3>
        {isStreaming ? <Badge tone="accent">{t("playground.asking")}</Badge> : null}
      </header>
      <div className="p-4">
        <Tabs defaultValue="retrieved">
          <TabsList ariaLabel={t("playground.retrieval.title")}>
            <TabsTrigger value="retrieved">{t("playground.retrieval.retrieved")}</TabsTrigger>
            <TabsTrigger value="context">{t("playground.retrieval.context")}</TabsTrigger>
            <TabsTrigger value="queries">{t("playground.retrieval.queries")}</TabsTrigger>
          </TabsList>

          <TabsContent value="retrieved">
            {rows.length === 0 ? (
              <p className="py-6 text-center text-sm text-muted">{t("playground.retrieval.empty")}</p>
            ) : (
              <div
                role="region"
                aria-label={t("playground.retrieval.title")}
                tabIndex={0}
                className="mt-3 overflow-x-auto"
                data-testid="retrieval-table"
              >
                <table className="w-full min-w-[720px] border-collapse text-left text-sm">
                  <thead>
                    <tr className="border-b border-border">
                      <th scope="col" className="px-2 py-2 text-xs font-medium uppercase tracking-[0.04em] text-muted">
                        {t("playground.retrieval.rank")}
                      </th>
                      <th scope="col" className="px-2 py-2 text-xs font-medium uppercase tracking-[0.04em] text-muted">
                        {t("playground.retrieval.document")}
                      </th>
                      <th scope="col" className="px-2 py-2 text-xs font-medium uppercase tracking-[0.04em] text-muted">
                        {t("playground.retrieval.classification")}
                      </th>
                      {SCORE_COLUMNS.map((column) => (
                        <th
                          key={column.key}
                          scope="col"
                          className="px-2 py-2 text-right text-xs font-medium uppercase tracking-[0.04em] text-muted"
                        >
                          {t(column.label)}
                        </th>
                      ))}
                      <th scope="col" className="px-2 py-2 text-xs font-medium uppercase tracking-[0.04em] text-muted">
                        {t("playground.retrieval.relevant")}
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((row) => (
                      <tr
                        key={row.chunk_id}
                        data-chunk-id={row.chunk_id}
                        onClick={() => onSelect(row.chunk_id, row.classification)}
                        className={cn(
                          "h-11 cursor-pointer border-b border-border last:border-b-0 hover:bg-surface-2",
                          row.chunk_id === selectedChunkId && "bg-accent-soft",
                        )}
                      >
                        <td className="px-2 py-2 tabular-nums text-fg">{row.rank}</td>
                        <td className="max-w-[260px] px-2 py-2">
                          <span className="block truncate text-fg">{row.doc_title}</span>
                          <ShortId value={row.doc_id} label={t("common.copy")} className="max-w-full" />
                        </td>
                        <td className="px-2 py-2">
                          <ClassificationBadge classification={row.classification} compact />
                        </td>
                        {SCORE_COLUMNS.map((column) => (
                          <td key={column.key} className="px-2 py-2 text-right tabular-nums text-fg">
                            {scoreFor(row, column.key)}
                          </td>
                        ))}
                        <td className="px-2 py-2">
                          {row.relevant === null ? (
                            <span className="text-muted">—</span>
                          ) : row.relevant ? (
                            <span className="inline-flex items-center gap-1 text-success-fg">
                              <Check size={14} aria-hidden="true" />
                              {t("common.yes")}
                            </span>
                          ) : (
                            <span className="inline-flex items-center gap-1 text-danger-fg">
                              <X size={14} aria-hidden="true" />
                              {t("common.no")}
                            </span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </TabsContent>

          <TabsContent value="context">
            {contextRows.length === 0 ? (
              <p className="py-6 text-center text-sm text-muted">{t("playground.context.empty")}</p>
            ) : (
              <ul className="mt-3 space-y-1">
                {contextRows.map((row) => (
                  <li key={`${String(row.n)}-${row.chunk_id}`}>
                    <button
                      type="button"
                      onClick={() => onSelect(row.chunk_id, row.classification)}
                      className="flex w-full items-center gap-2 rounded-[var(--radius-sm)] px-2 py-2 text-left text-sm hover:bg-surface-2"
                    >
                      <span className="w-6 shrink-0 tabular-nums text-muted">{`[${String(row.n)}]`}</span>
                      <span className="min-w-0 flex-1 truncate text-fg">{row.doc_title}</span>
                      <span className="truncate text-xs text-muted">{row.heading_path.join(" › ")}</span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </TabsContent>

          <TabsContent value="queries">
            {subQueries.length === 0 ? (
              <p className="py-6 text-center text-sm text-muted">{t("playground.queries.empty")}</p>
            ) : (
              <div className="mt-3 flex flex-wrap gap-1.5">
                {subQueries.map((query) => (
                  <Badge key={query} tone="accent">
                    {query}
                  </Badge>
                ))}
              </div>
            )}
          </TabsContent>
        </Tabs>
      </div>
    </section>
  );
}
