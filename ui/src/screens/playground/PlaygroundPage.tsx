import { SlidersHorizontal } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router";

import { useModelStatus, useReady } from "../../api/hooks";
import type { Citation, Role } from "../../api/types";
import { Button } from "../../components/ui/Button";
import { Drawer } from "../../components/ui/Drawer";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { OfflineBanner } from "../../components/ui/OfflineBanner";
import { PageHeader } from "../../components/ui/PageHeader";
import { Select } from "../../components/ui/Select";
import { Tooltip } from "../../components/ui/Tooltip";
import { t } from "../../i18n/es-EC";
import { AnswerCard } from "./AnswerCard";
import {
  loadOptions,
  OptionsPanel,
  saveOptions,
  toRunOptions,
  type PlaygroundOptions,
} from "./OptionsPanel";
import { QueryCard } from "./QueryCard";
import { RetrievalTable } from "./RetrievalTable";
import { SourcePanel } from "./SourcePanel";
import { useQueryStream } from "./useQueryStream";

/** Playground screen: query, answer with citations, retrieval debug and source drawer (S48). */
export function PlaygroundPage() {
  const { state, ask } = useQueryStream();
  const [searchParams, setSearchParams] = useSearchParams();
  const ready = useReady();
  const models = useModelStatus();
  const initialQuery = searchParams.get("q") ?? "";
  const [question, setQuestion] = useState(initialQuery);
  const [role, setRole] = useState<Role>("patient");
  const [options, setOptions] = useState<PlaygroundOptions>(() => loadOptions());
  const [optionsOpen, setOptionsOpen] = useState(false);
  const [selectedChunkId, setSelectedChunkId] = useState<string | null>(null);
  const [selectedQuote, setSelectedQuote] = useState<string | null>(null);

  useEffect(() => {
    saveOptions(options);
  }, [options]);

  useEffect(() => {
    if (initialQuery !== "") {
      setSearchParams({}, { replace: true });
    }
  }, [initialQuery, setSearchParams]);

  const isStreaming = state.status === "streaming";
  const offline = ready.data != null && !ready.data.chat.ok;
  const rerankerReady =
    models.data != null && models.data.reranker.provider !== "none" && models.data.reranker.downloaded;

  const chunks = useMemo(
    () => [...(state.answer?.context ?? []), ...(state.answer?.retrieved ?? [])],
    [state.answer],
  );
  const selectedChunk = useMemo(
    () => chunks.find((chunk) => chunk.chunk_id === selectedChunkId) ?? null,
    [chunks, selectedChunkId],
  );

  const submit = useCallback(() => {
    const trimmed = question.trim();
    if (trimmed === "" || isStreaming) {
      return;
    }
    setSelectedChunkId(null);
    setSelectedQuote(null);
    setOptionsOpen(false);
    void ask(trimmed, role, toRunOptions(options));
  }, [ask, isStreaming, options, question, role]);

  const selectCitation = useCallback((citation: Citation) => {
    setSelectedChunkId(citation.chunk_id);
    setSelectedQuote(citation.quote);
    setOptionsOpen(false);
  }, []);

  const selectRow = useCallback(
    (chunkId: string) => {
      const citation = state.answer?.citations.find((item) => item.chunk_id === chunkId);
      setSelectedChunkId(chunkId);
      setSelectedQuote(citation?.quote ?? null);
      setOptionsOpen(false);
    },
    [state.answer],
  );

  const clearSource = useCallback(() => {
    setSelectedChunkId(null);
    setSelectedQuote(null);
  }, []);

  return (
    <div className="flex min-h-full flex-col" data-testid="playground-page">
      <PageHeader
        title={t("playground.title")}
        actions={
          <div className="flex items-center gap-2">
            <div className="w-40">
              <Select
                ariaLabel={t("playground.viewAs")}
                value={role}
                onValueChange={(value) => setRole(value as Role)}
                options={[
                  { value: "patient", label: t("playground.role.patient") },
                  { value: "operator", label: t("playground.role.operator") },
                ]}
              />
            </div>
            <Tooltip label={t("playground.optionsButton")}>
              <Button
                variant="ghost"
                iconOnly
                icon={<SlidersHorizontal size={18} aria-hidden="true" />}
                aria-label={t("playground.optionsButton")}
                aria-expanded={optionsOpen}
                onClick={() => setOptionsOpen(true)}
              />
            </Tooltip>
          </div>
        }
      />

      <div className="min-h-0 flex-1 overflow-y-auto p-6">
        <div className="mx-auto w-full max-w-[1000px] space-y-6">
          {offline ? <OfflineBanner /> : null}
          {state.status === "error" ? (
            <ErrorBanner message={state.error ?? t("playground.error")} onRetry={submit} />
          ) : null}
          <QueryCard
            question={question}
            onQuestionChange={setQuestion}
            onSubmit={submit}
            isStreaming={isStreaming}
          />
          <AnswerCard
            answer={state.answer}
            isStreaming={isStreaming}
            trace={state.trace}
            rounds={state.rounds}
            onSelectCitation={selectCitation}
          />
          <RetrievalTable
            rows={state.rows}
            contextRows={state.contextRows}
            subQueries={state.answer?.sub_queries ?? []}
            selectedChunkId={selectedChunkId}
            onSelect={selectRow}
            isStreaming={isStreaming}
          />
        </div>
      </div>

      <Drawer
        open={selectedChunk != null}
        onOpenChange={(open) => {
          if (!open) {
            clearSource();
          }
        }}
        title={t("playground.source.title")}
      >
        <SourcePanel chunk={selectedChunk} quote={selectedQuote} />
      </Drawer>

      <Drawer open={optionsOpen} onOpenChange={setOptionsOpen} title={t("playground.options.title")}>
        <OptionsPanel options={options} onChange={setOptions} rerankerReady={rerankerReady} />
      </Drawer>
    </div>
  );
}
