import type { DocumentSummary } from "../../api/types";
import { ClassificationBadge } from "../../components/domain/ClassificationBadge";
import { StatusBadge } from "../../components/domain/StatusBadge";
import { ShortId } from "../../components/ui/ShortId";
import { Table, type Column } from "../../components/ui/Table";
import { t } from "../../i18n/es-EC";
import { formatDate } from "../../lib/format";
import { sourceTypeLabel } from "../../lib/labels";

interface DocumentTableProps {
  documents: DocumentSummary[];
  isLoading: boolean;
  error: string | null;
  onRetry: () => void;
  onRowClick: (document: DocumentSummary) => void;
}

/** Documents table: title + one meta line (id, class, type, version, status) and activity (S49). */
export function DocumentTable({
  documents,
  isLoading,
  error,
  onRetry,
  onRowClick,
}: DocumentTableProps) {
  const columns: Column<DocumentSummary>[] = [
    {
      key: "title",
      header: t("documentos.table.title"),
      render: (row) => (
        <div className="min-w-0">
          <span className="block truncate text-fg" title={row.title}>
            {row.title}
          </span>
          <span
            data-testid="document-meta"
            className="mt-0.5 flex min-w-0 items-center gap-2 overflow-hidden whitespace-nowrap text-xs text-muted"
          >
            <ShortId value={row.id} label={t("documentos.table.copyId", { id: row.id })} />
            <span aria-hidden="true">·</span>
            <ClassificationBadge classification={row.classification} compact />
            <span aria-hidden="true">·</span>
            <span>{sourceTypeLabel(row.source_type)}</span>
            <span aria-hidden="true">·</span>
            <span className="tabular-nums">
              {t("documentos.table.versionShort", { version: row.version })}
            </span>
            <span aria-hidden="true">·</span>
            <StatusBadge status={row.status} />
          </span>
        </div>
      ),
    },
    {
      key: "chunks",
      header: t("documentos.table.chunks"),
      align: "right",
      render: (row) => row.n_chunks,
    },
    {
      key: "updated",
      header: t("documentos.table.updated"),
      render: (row) => (
        <span className="inline-block w-[10.5rem] whitespace-nowrap tabular-nums text-muted" data-volatile>
          {formatDate(row.updated_at)}
        </span>
      ),
    },
  ];

  return (
    <div data-testid="document-table">
      <Table
        columns={columns}
        rows={documents}
        getRowKey={(row) => row.id}
        isLoading={isLoading}
        error={error}
        onRetry={onRetry}
        emptyMessage={t("documentos.empty")}
        onRowClick={onRowClick}
      />
    </div>
  );
}
