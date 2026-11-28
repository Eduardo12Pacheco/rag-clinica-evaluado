import type { VersionRow } from "../../api/types";
import { Badge } from "../../components/ui/Badge";
import { Table, type Column } from "../../components/ui/Table";
import { t } from "../../i18n/es-EC";
import { ShortId } from "../../components/ui/ShortId";
import { formatDate, formatInteger } from "../../lib/format";
import { sourceTypeLabel } from "../../lib/labels";

function CurrentBadge({ current }: { current: boolean }) {
  if (!current) {
    return null;
  }
  return <Badge tone="success">{t("documentos.viewer.versions.current")}</Badge>;
}

interface VersionsTableProps {
  versions: VersionRow[];
  isLoading: boolean;
  error: string | null;
  onRetry: () => void;
}

/** Immutable version history of one document (S49). */
export function VersionsTable({ versions, isLoading, error, onRetry }: VersionsTableProps) {
  const columns: Column<VersionRow>[] = [
    {
      key: "version",
      header: t("documentos.viewer.versions.version"),
      render: (row) => String(row.version),
    },
    {
      key: "hash",
      header: t("documentos.viewer.versions.hash"),
      render: (row) => (
        <ShortId
          value={row.content_hash}
          label={t("common.copyHash", { value: row.content_hash.slice(0, 8) })}
        />
      ),
    },
    {
      key: "date",
      header: t("documentos.viewer.versions.date"),
      render: (row) => formatDate(row.created_at),
    },
    {
      key: "parser",
      header: t("documentos.viewer.versions.parser"),
      render: (row) => sourceTypeLabel(row.parser),
    },
    {
      key: "size",
      header: t("documentos.viewer.versions.size"),
      align: "right",
      render: (row) => formatInteger(row.text_length),
    },
    {
      key: "current",
      header: t("common.actions"),
      render: (row) => <CurrentBadge current={row.is_current} />,
    },
  ];

  return (
    <Table
      columns={columns}
      rows={versions}
      getRowKey={(row) => String(row.version)}
      isLoading={isLoading}
      error={error}
      onRetry={onRetry}
    />
  );
}
