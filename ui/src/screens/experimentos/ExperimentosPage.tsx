import { FlaskConical, Plus } from "lucide-react";
import { useState } from "react";

import { useExperiment, useExperiments, useReady } from "../../api/hooks";
import { Button } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import { OfflineBanner } from "../../components/ui/OfflineBanner";
import { PageHeader } from "../../components/ui/PageHeader";
import { t } from "../../i18n/es-EC";
import { NewRunDialog } from "./NewRunDialog";
import { RunDetail } from "./RunDetail";
import { RunList } from "./RunList";

/** Experimentos screen: run list, detail, comparison, charts and new-run dialog (S50). */
export function ExperimentosPage() {
  const runs = useExperiments();
  const ready = useReady();
  const [explicitId, setExplicitId] = useState<string | null>(null);
  const [dialogOpen, setDialogOpen] = useState(false);
  const selectedId = explicitId ?? runs.data?.items[0]?.id ?? null;
  const selected = runs.data?.items.find((run) => run.id === selectedId) ?? null;
  const running = selected?.status === "running";
  const experiment = useExperiment(selectedId ?? "", selectedId != null && !running);
  const offline = ready.data != null && !ready.data.chat.ok;

  return (
    <div className="flex h-full min-h-0 flex-col" data-testid="experimentos-page">
      <PageHeader
        title={t("experimentos.title")}
        actions={
          <Button
            variant="primary"
            icon={<Plus size={16} aria-hidden="true" />}
            onClick={() => setDialogOpen(true)}
          >
            {t("experimentos.newRun")}
          </Button>
        }
      />
      <div className="flex min-h-0 flex-1">
        <RunList
          runs={runs.data?.items ?? []}
          selectedId={selectedId}
          isLoading={runs.isLoading}
          error={runs.isError ? t("experimentos.list.error") : null}
          onSelect={setExplicitId}
          onRetry={() => void runs.refetch()}
        />
        <main className="min-w-0 flex-1 overflow-y-auto bg-bg">
          {offline ? (
            <div className="px-6 pt-6">
              <OfflineBanner />
            </div>
          ) : null}
          {runs.isLoading ? null : selected == null ? (
            <div className="flex h-full items-center justify-center p-6">
              <EmptyState
                icon={FlaskConical}
                title={t("empty.title")}
                body={
                  runs.data != null && runs.data.items.length === 0
                    ? t("experimentos.run.empty")
                    : t("experimentos.detail.select")
                }
              />
            </div>
          ) : (
            <RunDetail
              result={experiment.data}
              isLoading={experiment.isLoading && !running}
              error={
                experiment.isError && !running ? t("experimentos.detail.error") : null
              }
              running={running}
              onRetry={() => void experiment.refetch()}
            />
          )}
        </main>
      </div>
      <NewRunDialog open={dialogOpen} onOpenChange={setDialogOpen} />
    </div>
  );
}
