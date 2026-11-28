import { useState, type ReactNode } from "react";

import type { DocumentSummary } from "../../api/types";
import {
  useDeleteDocument,
  useDocument,
  useReingestDocument,
  useReleaseDocument,
} from "../../api/hooks";
import { StatusBadge } from "../../components/domain/StatusBadge";
import { Button } from "../../components/ui/Button";
import { Dialog } from "../../components/ui/Dialog";
import { Drawer } from "../../components/ui/Drawer";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { ShortId } from "../../components/ui/ShortId";
import { useToast } from "../../components/ui/Toast";
import { t } from "../../i18n/es-EC";
import { formatDate, formatInteger } from "../../lib/format";
import { sourceTypeLabel } from "../../lib/labels";

interface DocumentDrawerProps {
  document: DocumentSummary;
  open: boolean;
  isAdmin: boolean;
  onClose: () => void;
  onOpenViewer: () => void;
}

function MetadataRow({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="grid grid-cols-[140px_minmax(0,1fr)] gap-2 border-b border-border py-2 text-sm last:border-b-0">
      <dt className="text-muted">{label}</dt>
      <dd className="min-w-0 break-words text-fg">{value}</dd>
    </div>
  );
}

/** Document detail drawer with metadata and admin actions (S49, DESIGN §4). */
export function DocumentDrawer({
  document,
  open,
  isAdmin,
  onClose,
  onOpenViewer,
}: DocumentDrawerProps) {
  const detail = useDocument(document.id);
  const reingest = useReingestDocument(document.id);
  const release = useReleaseDocument(document.id);
  const remove = useDeleteDocument(document.id);
  const { show } = useToast();
  const [confirmDelete, setConfirmDelete] = useState(false);

  const quarantined = document.status === "quarantined";
  const hash = detail.data?.content_hash ?? document.content_hash;
  const actionError = reingest.error ?? release.error ?? remove.error;

  function confirmRemoval() {
    remove.mutate(undefined, {
      onSuccess: () => {
        setConfirmDelete(false);
        show(t("documentos.drawer.deleted"), "success");
        onClose();
      },
    });
  }

  return (
    <>
      <Drawer
        open={open}
        onOpenChange={(next) => {
          if (!next) {
            onClose();
          }
        }}
        title={document.title}
        description={document.id}
      >
        <div className="space-y-4" data-testid="document-drawer">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge status={document.status} />
          </div>

          {actionError ? <ErrorBanner message={actionError.message} /> : null}

          {quarantined && isAdmin ? (
            <div className="flex items-center justify-between gap-3 rounded-[var(--radius-sm)] bg-warning-soft px-3 py-2 text-sm text-warning-fg">
              <span>{t("badge.status.quarantined")}</span>
              <Button
                size="sm"
                variant="secondary"
                isLoading={release.isPending}
                onClick={() =>
                  release.mutate(undefined, {
                    onSuccess: () => show(t("documentos.drawer.released"), "success"),
                  })
                }
              >
                {t("documentos.drawer.release")}
              </Button>
            </div>
          ) : null}

          <dl>
            <MetadataRow
              label={t("documentos.drawer.id")}
              value={
                <ShortId
                  value={document.id}
                  label={t("documentos.table.copyId", { id: document.id })}
                />
              }
            />
            <MetadataRow label={t("documentos.table.type")} value={sourceTypeLabel(document.source_type)} />
            <MetadataRow label={t("documentos.table.version")} value={String(document.version)} />
            <MetadataRow
              label={t("documentos.table.chunks")}
              value={formatInteger(document.n_chunks)}
            />
            <MetadataRow
              label={t("documentos.drawer.hash")}
              value={
                <ShortId
                  value={hash}
                  label={t("common.copyHash", { value: hash.slice(0, 8) })}
                />
              }
            />
            <MetadataRow
              label={t("documentos.drawer.updated")}
              value={formatDate(document.updated_at)}
            />
            {detail.data?.created_at ? (
              <MetadataRow
                label={t("documentos.drawer.created")}
                value={formatDate(detail.data.created_at)}
              />
            ) : null}
          </dl>

          <div className="flex flex-wrap justify-end gap-2 border-t border-border pt-3">
            <Button variant="secondary" onClick={onOpenViewer}>
              {t("documentos.drawer.open")}
            </Button>
            {isAdmin ? (
              <>
                <Button
                  variant="ghost"
                  isLoading={reingest.isPending}
                  onClick={() =>
                    reingest.mutate(undefined, {
                      onSuccess: () => show(t("documentos.drawer.reingested"), "success"),
                    })
                  }
                >
                  {t("documentos.drawer.reingest")}
                </Button>
                <Button variant="danger" onClick={() => setConfirmDelete(true)}>
                  {t("documentos.drawer.delete")}
                </Button>
              </>
            ) : null}
          </div>
        </div>
      </Drawer>

      <Dialog
        open={confirmDelete}
        onOpenChange={setConfirmDelete}
        title={t("documentos.drawer.deleteTitle")}
        description={t("documentos.drawer.deleteBody")}
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setConfirmDelete(false)}>
              {t("common.cancel")}
            </Button>
            <Button variant="danger" isLoading={remove.isPending} onClick={confirmRemoval}>
              {t("documentos.drawer.delete")}
            </Button>
          </div>
        }
      >
        <p className="text-sm text-fg">{document.title}</p>
      </Dialog>
    </>
  );
}
