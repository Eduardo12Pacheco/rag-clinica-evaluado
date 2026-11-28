import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";

import { useModelStatus, usePullReranker, useUpdateSettings } from "../../api/hooks";
import { api } from "../../api/client";
import type { SettingsPayload } from "../../api/types";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { Field } from "../../components/ui/Field";
import { Input } from "../../components/ui/Input";
import { Select } from "../../components/ui/Select";
import { Switch } from "../../components/ui/Switch";
import { useToast } from "../../components/ui/Toast";
import { t } from "../../i18n/es-EC";
import { formatPercent } from "../../lib/format";
import { chunkingLabel } from "../../lib/labels";

interface RetrievalCardProps {
  settings: SettingsPayload;
  isAdmin: boolean;
}

const MODES = [
  { value: "hybrid", label: t("playground.options.mode.hybrid") },
  { value: "bm25", label: t("playground.options.mode.bm25") },
  { value: "vector", label: t("playground.options.mode.vector") },
];

const ANALYZERS = [
  { value: "fold_stem", label: t("ajustes.retrieval.analyzer.fold_stem") },
  { value: "fold", label: t("ajustes.retrieval.analyzer.fold") },
];

const CHUNKERS = ["markdown_600", "fixed_400_80", "recursive_400_80", "markdown_300"].map(
  (value) => ({ value, label: chunkingLabel(value) }),
);

const JUDGES = [
  { value: "off", label: t("playground.options.judge.off") },
  { value: "deterministic", label: t("playground.options.judge.deterministic") },
  { value: "llm", label: t("playground.options.judge.llm") },
];

/** Retrieval card: mode, k, chunker, analyzer, reranker and judge (S52). */
export function RetrievalCard({ settings, isAdmin }: RetrievalCardProps) {
  const { show } = useToast();
  const queryClient = useQueryClient();
  const update = useUpdateSettings();
  const models = useModelStatus();
  const pull = usePullReranker();
  const [jobId, setJobId] = useState<string | null>(null);
  const [progress, setProgress] = useState(0);
  const [mode, setMode] = useState(String(settings.values.retrieval_mode));
  const [k, setK] = useState(String(settings.values.k));
  const [chunker, setChunker] = useState(settings.values.chunker);
  const [analyzer, setAnalyzer] = useState(String(settings.values.analyzer));
  const [judge, setJudge] = useState(String(settings.values.judge));
  const [rerank, setRerank] = useState(settings.values.rerank_provider !== "none");

  const reranker = models.data?.reranker;
  const isDownloaded = reranker?.downloaded ?? false;

  async function waitForJob(id: string) {
    for (;;) {
      await new Promise((resolve) => setTimeout(resolve, 250));
      const status = await api.getJob(id);
      setProgress(status.progress);
      if (status.status === "done") {
        setJobId(null);
        setProgress(0);
        show(t("ajustes.retrieval.downloaded"), "success");
        void queryClient.invalidateQueries({ queryKey: ["models"] });
        void queryClient.invalidateQueries({ queryKey: ["settings"] });
        return;
      }
      if (status.status === "failed") {
        setJobId(null);
        show(status.error ?? t("ajustes.retrieval.downloadError"), "danger");
        return;
      }
    }
  }

  function save() {
    const parsedK = Number.parseInt(k, 10);
    update.mutate(
      {
        retrieval_mode: mode,
        k: Number.isFinite(parsedK) ? parsedK : settings.values.k,
        chunker,
        analyzer,
        judge,
        rerank_provider: rerank ? "onnx" : "none",
      },
      {
        onSuccess: () => show(t("ajustes.retrieval.saved"), "success"),
        onError: () => show(t("ajustes.model.saveError"), "danger"),
      },
    );
  }

  function download() {
    pull.mutate(undefined, {
      onSuccess: (result) => {
        setJobId(result.job_id);
        setProgress(0);
        show(t("ajustes.retrieval.downloadStarted"), "info");
        void waitForJob(result.job_id).catch(() =>
          show(t("ajustes.retrieval.downloadError"), "danger"),
        );
      },
      onError: () => show(t("ajustes.retrieval.downloadError"), "danger"),
    });
  }

  const percent = Math.round(progress * 100);

  return (
    <Card title={t("ajustes.retrieval.title")}>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t("ajustes.retrieval.mode")} htmlFor="retrieval-mode">
          <Select
            id="retrieval-mode"
            ariaLabel={t("ajustes.retrieval.mode")}
            value={mode}
            onValueChange={setMode}
            options={MODES}
            disabled={!isAdmin}
          />
        </Field>
        <Field label={t("ajustes.retrieval.k")} htmlFor="retrieval-k">
          <Input
            id="retrieval-k"
            type="number"
            min={1}
            max={20}
            value={k}
            disabled={!isAdmin}
            onChange={(event) => setK(event.target.value)}
          />
        </Field>
        <Field label={t("ajustes.retrieval.chunker")} htmlFor="retrieval-chunker">
          <Select
            id="retrieval-chunker"
            ariaLabel={t("ajustes.retrieval.chunker")}
            value={chunker}
            onValueChange={setChunker}
            options={CHUNKERS}
            disabled={!isAdmin}
          />
        </Field>
        <Field label={t("ajustes.retrieval.analyzer")} htmlFor="retrieval-analyzer">
          <Select
            id="retrieval-analyzer"
            ariaLabel={t("ajustes.retrieval.analyzer")}
            value={analyzer}
            onValueChange={setAnalyzer}
            options={ANALYZERS}
            disabled={!isAdmin}
          />
        </Field>
        <Field label={t("ajustes.retrieval.judge")} htmlFor="retrieval-judge">
          <Select
            id="retrieval-judge"
            ariaLabel={t("ajustes.retrieval.judge")}
            value={judge}
            onValueChange={setJudge}
            options={JUDGES}
            disabled={!isAdmin}
          />
        </Field>
        <div className="space-y-1.5">
          <span className="block text-[13px] font-medium text-muted">
            {t("ajustes.retrieval.rerank")}
          </span>
          <div className="flex h-9 items-center gap-2">
            <Switch
              ariaLabel={t("ajustes.retrieval.rerank")}
              checked={rerank}
              onCheckedChange={setRerank}
              disabled={!isAdmin}
            />
            <span className="text-xs text-subtle">{t("ajustes.retrieval.rerankHint")}</span>
          </div>
        </div>
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-border pt-4">
        {isDownloaded ? (
          <Badge tone="success">{t("ajustes.retrieval.downloaded")}</Badge>
        ) : (
          <Badge tone="neutral">{t("ajustes.retrieval.notDownloaded")}</Badge>
        )}
        <Button
          variant="secondary"
          onClick={download}
          disabled={!isAdmin || isDownloaded || pull.isPending || jobId != null}
          isLoading={pull.isPending}
        >
          {jobId != null
            ? t("ajustes.retrieval.downloading", { percent: formatPercent(progress) })
            : t("ajustes.retrieval.download")}
        </Button>
        {jobId != null ? (
          <span
            role="progressbar"
            aria-label={t("ajustes.retrieval.download")}
            aria-valuenow={percent}
            aria-valuemin={0}
            aria-valuemax={100}
            className="h-1.5 w-32 overflow-hidden rounded-full bg-surface-2"
          >
            <span className="block h-full rounded-full bg-accent" style={{ width: `${percent}%` }} />
          </span>
        ) : null}
        <Button variant="primary" className="ml-auto" onClick={save} isLoading={update.isPending} disabled={!isAdmin}>
          {t("ajustes.retrieval.save")}
        </Button>
      </div>
    </Card>
  );
}
