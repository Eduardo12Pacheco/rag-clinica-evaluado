import { ArrowLeft } from "lucide-react";
import { useState } from "react";
import { useNavigate, useParams } from "react-router";

import { useDocument, useDocumentChunks, useDocumentVersions } from "../../api/hooks";
import { ClassificationBadge } from "../../components/domain/ClassificationBadge";
import { Button } from "../../components/ui/Button";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { PageHeader } from "../../components/ui/PageHeader";
import { Pane } from "../../components/ui/Pane";
import { Select } from "../../components/ui/Select";
import { Skeleton } from "../../components/ui/Skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "../../components/ui/Tabs";
import { t } from "../../i18n/es-EC";
import { shortIdentifier } from "../../lib/labels";
import { ChunkList } from "./ChunkList";
import { ShortId } from "../../components/ui/ShortId";
import { formatDate, formatInteger } from "../../lib/format";
import { sourceTypeLabel } from "../../lib/labels";
import { TextWithSpans } from "./TextWithSpans";
import { VersionsTable } from "./VersionsTable";

/** Document viewer: chunk list + canonical text with spans, versions and metadata (S49). */
export function DocumentViewerPage() {
  const params = useParams<{ id: string }>();
  const navigate = useNavigate();
  const docId = params.id ?? "";
  const [version, setVersion] = useState<number | undefined>(undefined);
  const [selectedChunkId, setSelectedChunkId] = useState<string | null>(null);

  const document = useDocument(docId);
  const versions = useDocumentVersions(docId);
  const chunks = useDocumentChunks(docId, version);

  if (document.isLoading) {
    return (
      <div className="flex min-h-full flex-col">
        <PageHeader title={t("documentos.viewer.loading")} />
        <div className="space-y-3 p-6">
          <Skeleton className="h-8 w-64" />
          <Skeleton className="h-64 w-full" />
        </div>
      </div>
    );
  }

  if (document.isError || document.data === undefined) {
    return (
      <div className="flex min-h-full flex-col">
        <PageHeader title={t("documentos.viewer.title")} />
        <div className="space-y-4 p-6">
          <ErrorBanner message={t("documentos.viewer.notFound")} />
          <Button variant="secondary" icon={<ArrowLeft size={16} aria-hidden="true" />} onClick={() => void navigate("/documentos")}>
            {t("documentos.viewer.back")}
          </Button>
        </div>
      </div>
    );
  }

  const record = document.data;
  const currentVersion = record.version;
  const effectiveVersion = version ?? currentVersion;
  const isCurrent = effectiveVersion === currentVersion;
  const canonicalText = record.canonical_text ?? "";

  return (
    <div className="flex min-h-full flex-col" data-testid="document-viewer">
      <PageHeader
        title={record.title}
        subtitle={t("documentos.viewer.breadcrumb", { id: shortIdentifier(record.id) })}
        actions={
          <div className="flex items-center gap-2">
            <div className="w-28">
              <Select
                ariaLabel={t("documentos.viewer.version")}
                value={String(effectiveVersion)}
                onValueChange={(value) => {
                  const next = Number.parseInt(value, 10);
                  setVersion(next === currentVersion ? undefined : next);
                  setSelectedChunkId(null);
                }}
                options={(versions.data?.items ?? []).map((row) => ({
                  value: String(row.version),
                  label: t("documentos.viewer.version") + ` ${String(row.version)}`,
                }))}
              />
            </div>
            <Button
              variant="secondary"
              icon={<ArrowLeft size={16} aria-hidden="true" />}
              onClick={() => void navigate("/documentos")}
            >
              {t("documentos.viewer.back")}
            </Button>
          </div>
        }
      />

      <div className="grid min-h-0 flex-1 grid-cols-1 lg:grid-cols-[320px_minmax(0,1fr)]">
        <Pane
          title={t("documentos.viewer.chunks")}
          className="border-r border-border"
          bodyClassName="p-2"
        >
          <ChunkList
            chunks={chunks.data?.items ?? []}
            isLoading={chunks.isLoading}
            selectedChunkId={selectedChunkId}
            onSelect={setSelectedChunkId}
          />
        </Pane>

        <section className="flex min-h-0 min-w-0 flex-col bg-surface">
          <Tabs defaultValue="text" className="flex min-h-0 flex-1 flex-col">
            <div className="flex h-14 shrink-0 items-center justify-between gap-3 border-b border-border px-4">
              <TabsList ariaLabel={record.title}>
                <TabsTrigger value="text">{t("documentos.viewer.text")}</TabsTrigger>
                <TabsTrigger value="versions">{t("documentos.viewer.versions")}</TabsTrigger>
                <TabsTrigger value="metadata">{t("documentos.viewer.metadata")}</TabsTrigger>
              </TabsList>
              <ClassificationBadge classification={record.classification} />
            </div>

            <div className="min-h-0 flex-1 overflow-y-auto p-4">
              <TabsContent value="text">
                <div className="space-y-3">
                  <p className="text-xs text-muted">{t("documentos.viewer.chunkHint")}</p>
                  {!isCurrent ? <p className="text-xs text-warning-fg">{t("documentos.viewer.nonCurrent")}</p> : null}
                  {chunks.isError ? (
                    <ErrorBanner message={t("documentos.viewer.error")} onRetry={() => void chunks.refetch()} />
                  ) : null}
                  <TextWithSpans
                    text={canonicalText}
                    chunks={chunks.data?.items ?? []}
                    selectedChunkId={selectedChunkId}
                    onSelect={setSelectedChunkId}
                  />
                </div>
              </TabsContent>

              <TabsContent value="versions">
                <VersionsTable
                  versions={versions.data?.items ?? []}
                  isLoading={versions.isLoading}
                  error={versions.isError ? t("documentos.viewer.error") : null}
                  onRetry={() => void versions.refetch()}
                />
              </TabsContent>

              <TabsContent value="metadata">
                <dl className="max-w-2xl">
                  {[
                    [t("documentos.drawer.id"), record.id],
                    [t("documentos.drawer.sourceType"), sourceTypeLabel(record.source_type)],
                    [t("documentos.table.classification"), record.classification],
                    [t("documentos.viewer.version"), String(record.version)],
                    [t("documentos.table.chunks"), formatInteger(record.n_chunks)],
                    [t("documentos.drawer.hash"), <ShortId key="hash" value={record.content_hash} label={t("common.copyHash", { value: record.content_hash.slice(0, 8) })} />],
                    [t("documentos.drawer.updated"), formatDate(record.updated_at)],
                    [t("documentos.viewer.source"), record.source_path ?? "—"],
                  ].map(([label, value]) => (
                    <div
                      key={String(label)}
                      className="grid grid-cols-[160px_minmax(0,1fr)] gap-2 border-b border-border py-2 text-sm last:border-b-0"
                    >
                      <dt className="text-muted">{label}</dt>
                      <dd className="min-w-0 break-words text-fg">{value}</dd>
                    </div>
                  ))}
                </dl>
              </TabsContent>
            </div>
          </Tabs>
        </section>
      </div>
    </div>
  );
}
