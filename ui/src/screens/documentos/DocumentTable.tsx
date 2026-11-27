import type { DocumentSummary } from "../../api/types";
import { ClassificationBadge } from "../../components/domain/ClassificationBadge";
import { StatusBadge } from "../../components/domain/StatusBadge";
import { Table, type Column } from "../../components/ui/Table";
import { t } from "../../i18n/es-EC";
import { formatDateTime } from "./format";

interface DocumentTableProps {
  documents: DocumentSummary[];
  isLoading: boolean;
  error: string | null;
  onRetry: () => void;
  onRowClick: (document: DocumentSummary) => void;
}

/** Documents table: title + id, type, classification, version, chunks, status (S49). */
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
          <span className="block truncate text-fg">{row.title}</span>
          <span className="block truncate font-mono text-xs text-muted">{row.id}</span>
        </div>
      ),
    },
    {
      key: "type",
      header: t("documentos.table.type"),
      render: (row) => <span className="text-muted">{row.source_type}</span>,
    },
    {
      key: "classification",
      header: t("documentos.table.classification"),
      render: (row) => <ClassificationBadge classification={row.classification} compact />,
    },
    {
      key: "version",
      header: t("documentos.table.version"),
      align: "right",
      render: (row) => row.version,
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
          {formatDateTime(row.updated_at)}
        </span>
      ),
    },
    {
      key: "status",
      header: t("documentos.table.status"),
      render: (row) => <StatusBadge status={row.status} />,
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
