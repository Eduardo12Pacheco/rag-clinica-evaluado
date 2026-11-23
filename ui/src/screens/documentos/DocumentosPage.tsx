import { Plus, RefreshCw } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router";

import { useDocuments, useIndexEmbed, useSession } from "../../api/hooks";
import type { Classification, DocumentSummary } from "../../api/types";
import { Button } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { Input } from "../../components/ui/Input";
import { OfflineBanner } from "../../components/ui/OfflineBanner";
import { PageHeader } from "../../components/ui/PageHeader";
import { Select } from "../../components/ui/Select";
import { useToast } from "../../components/ui/Toast";
import { t } from "../../i18n/es-EC";
import { DocumentDrawer } from "./DocumentDrawer";
import { DocumentTable } from "./DocumentTable";
import { UploadDialog } from "./UploadDialog";
import { useReady } from "../../api/hooks";

/** Documents screen: filters, table, detail drawer and admin upload (S49). */
export function DocumentosPage() {
  const navigate = useNavigate();
  const session = useSession();
  const ready = useReady();
  const { show } = useToast();
  const [query, setQuery] = useState("");
  const [classification, setClassification] = useState<"" | Classification>("");
  const [status, setStatus] = useState("");
  const [selected, setSelected] = useState<DocumentSummary | null>(null);
  const [uploadOpen, setUploadOpen] = useState(false);

  const documents = useDocuments({
    q: query.trim() === "" ? undefined : query.trim(),
    classification: classification === "" ? undefined : classification,
    status: status === "" ? undefined : status,
  });
  const reindex = useIndexEmbed();

  const isAdmin = session.data?.role === "admin";
  const offline = ready.data != null && !ready.data.chat.ok;

  function startReindex() {
    reindex.mutate(undefined, {
      onSuccess: () => show(t("documentos.reindex.started"), "success"),
      onError: () => show(t("documentos.reindex.error"), "danger"),
    });
  }

  return (
    <div className="flex min-h-full flex-col" data-testid="documentos-page">
      <PageHeader
        title={t("documentos.title")}
        actions={
          isAdmin ? (
            <div className="flex items-center gap-2">
              <Button
                variant="ghost"
                icon={<RefreshCw size={16} aria-hidden="true" />}
                isLoading={reindex.isPending}
                onClick={startReindex}
              >
                {t("documentos.reindex")}
              </Button>
              <Button
                variant="primary"
                icon={<Plus size={16} aria-hidden="true" />}
                onClick={() => setUploadOpen(true)}
              >
                {t("documentos.ingest")}
              </Button>
            </div>
          ) : null
        }
      />

      <div className="space-y-4 p-6">
        {offline ? <OfflineBanner /> : null}
        <Card bodyClassName="p-4">
          <div className="flex flex-wrap items-end gap-3">
            <div className="min-w-[220px] flex-1">
              <label htmlFor="document-search" className="mb-1.5 block text-[13px] font-medium text-muted">
                {t("common.search")}
              </label>
              <Input
                id="document-search"
                value={query}
                placeholder={t("documentos.searchPlaceholder")}
                onChange={(event) => setQuery(event.target.value)}
              />
            </div>
            <div className="w-48">
              <label
                htmlFor="document-classification"
                className="mb-1.5 block text-[13px] font-medium text-muted"
              >
                {t("documentos.filter.classification")}
              </label>
              <Select
                id="document-classification"
                value={classification}
                onValueChange={(value) => setClassification(value as "" | Classification)}
                options={[
                  { value: "", label: t("documentos.filter.all") },
                  { value: "public", label: t("badge.classification.public") },
                  { value: "internal", label: t("badge.classification.internal") },
                ]}
              />
            </div>
            <div className="w-44">
              <label
                htmlFor="document-status"
                className="mb-1.5 block text-[13px] font-medium text-muted"
              >
                {t("documentos.filter.status")}
              </label>
              <Select
                id="document-status"
                value={status}
                onValueChange={setStatus}
                options={[
                  { value: "", label: t("documentos.filter.all") },
                  { value: "active", label: t("badge.status.active") },
                  { value: "quarantined", label: t("badge.status.quarantined") },
                  { value: "deleted", label: t("badge.status.deleted") },
                ]}
              />
            </div>
            <Button
              variant="ghost"
              onClick={() => {
                setQuery("");
                setClassification("");
                setStatus("");
              }}
            >
              {t("documentos.filter.clear")}
            </Button>
          </div>
        </Card>

        <DocumentTable
          documents={documents.data?.items ?? []}
          isLoading={documents.isLoading}
          error={documents.isError ? t("documentos.error") : null}
          onRetry={() => void documents.refetch()}
          onRowClick={(document) => setSelected(document)}
        />
      </div>

      {selected ? (
        <DocumentDrawer
          document={selected}
          open
          isAdmin={isAdmin}
          onClose={() => setSelected(null)}
          onOpenViewer={() => {
            const id = selected.id;
            setSelected(null);
            void navigate(`/documentos/${encodeURIComponent(id)}`);
          }}
        />
      ) : null}

      <UploadDialog open={uploadOpen} onOpenChange={setUploadOpen} />
    </div>
  );
}
