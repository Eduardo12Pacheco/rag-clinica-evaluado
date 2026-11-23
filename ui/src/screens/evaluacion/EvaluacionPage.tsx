import { Gauge } from "lucide-react";
import { useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";

import {
  useEvalRun,
  useEvalRuns,
  useJob,
  useModelStatus,
  useStartEvalRun,
} from "../../api/hooks";
import type { EvalQuestionResult } from "../../api/types";
import { Card } from "../../components/ui/Card";
import { EmptyState } from "../../components/ui/EmptyState";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { PageHeader } from "../../components/ui/PageHeader";
import { Select } from "../../components/ui/Select";
import { Skeleton } from "../../components/ui/Skeleton";
import { useToast } from "../../components/ui/Toast";
import { t } from "../../i18n/es-EC";
import { HistoryChart } from "./HistoryChart";
import { MetricsGrid } from "./MetricsGrid";
import { RunControls } from "./RunControls";
import { ScenarioDrawer } from "./ScenarioDrawer";
import { ScenarioTable } from "./ScenarioTable";
import { StatCards } from "./StatCards";

/** Evaluacion screen: run controls, KPI cards, metrics, scenarios and history (S51). */
export function EvaluacionPage() {
  const queryClient = useQueryClient();
  const { show } = useToast();
  const runs = useEvalRuns();
  const models = useModelStatus();
  const start = useStartEvalRun();
  const [explicitId, setExplicitId] = useState<string | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const [scenario, setScenario] = useState<EvalQuestionResult | null>(null);
  const job = useJob(jobId);
  const jobDone = jobId != null && job.data?.status === "done";
  const selectedId =
    (jobDone ? jobId : null) ?? explicitId ?? runs.data?.items[0]?.id ?? null;
  const runningJob = jobId != null && !jobDone && job.data?.status !== "failed";
  const progress = job.data?.progress ?? 0;

  useEffect(() => {
    if (jobDone) {
      void queryClient.invalidateQueries({ queryKey: ["eval-runs"] });
      void queryClient.invalidateQueries({ queryKey: ["eval-run", jobId] });
    }
  }, [jobDone, jobId, queryClient]);

  const report = useEvalRun(selectedId ?? "", selectedId != null);

  function startRun(kind: "quick" | "full", fake: boolean) {
    start.mutate(
      { kind, fake, judge: "deterministic", categories: [] },
      {
        onSuccess: (result) => {
          setJobId(result.job_id);
          show(t("evaluacion.run.started"), "success");
        },
        onError: () => show(t("evaluacion.run.error"), "danger"),
      },
    );
  }

  return (
    <div className="flex min-h-full flex-col" data-testid="evaluacion-page">
      <PageHeader
        title={t("evaluacion.title")}
        actions={
          <RunControls isStarting={start.isPending || runningJob} models={models.data} onStart={startRun} />
        }
      />
      <div className="space-y-4 p-6">
        {runningJob ? (
          <div
            className="rounded-[var(--radius-sm)] border border-border bg-surface p-3"
            data-testid="eval-progress"
          >
            <div className="mb-2 flex items-center justify-between text-sm text-fg">
              <span>{t("evaluacion.run.progress")}</span>
              <span className="font-mono tabular-nums text-muted">
                {Math.round(progress * 100)}%
              </span>
            </div>
            <div
              role="progressbar"
              aria-label={t("evaluacion.run.progress")}
              aria-valuenow={Math.round(progress * 100)}
              aria-valuemin={0}
              aria-valuemax={100}
              className="h-1.5 overflow-hidden rounded-full bg-surface-2"
            >
              <div
                className="h-full rounded-full bg-accent transition-[width]"
                style={{ width: `${Math.max(4, Math.round(progress * 100))}%` }}
              />
            </div>
          </div>
        ) : null}

        {runs.isLoading ? (
          <div data-testid="eval-loading">
            <Skeleton className="h-64 w-full" />
          </div>
        ) : runs.isError ? (
          <ErrorBanner message={t("evaluacion.runs.error")} onRetry={() => void runs.refetch()} />
        ) : runs.data != null && runs.data.items.length === 0 && !runningJob ? (
          <div className="flex min-h-[320px] items-center justify-center">
            <EmptyState
              icon={Gauge}
              title={t("empty.title")}
              body={t("evaluacion.run.empty")}
            />
          </div>
        ) : (
          <>
            <div className="flex flex-wrap items-end justify-between gap-3">
              <div className="w-72">
                <label htmlFor="eval-run-select" className="mb-1.5 block text-[13px] font-medium text-muted">
                  {t("evaluacion.run.select")}
                </label>
                <Select
                  id="eval-run-select"
                  value={selectedId ?? ""}
                  onValueChange={setExplicitId}
                  options={(runs.data?.items ?? []).map((run) => ({
                    value: run.id,
                    label: `${run.kind} · ${run.id}`,
                  }))}
                />
              </div>
            </div>

            {report.isLoading ? (
              <Skeleton className="h-64 w-full" />
            ) : report.isError || report.data == null ? (
              <ErrorBanner
                message={t("evaluacion.report.error")}
                onRetry={() => void report.refetch()}
              />
            ) : (
              <>
                <StatCards report={report.data} />
                <MetricsGrid report={report.data} />
                <Card title={t("evaluacion.scenarios.title")} bodyClassName="p-4">
                  <ScenarioTable questions={report.data.questions} onSelect={setScenario} />
                </Card>
                <HistoryChart runs={runs.data?.items ?? []} />
              </>
            )}
          </>
        )}
      </div>
      <ScenarioDrawer scenario={scenario} onClose={() => setScenario(null)} />
    </div>
  );
}
