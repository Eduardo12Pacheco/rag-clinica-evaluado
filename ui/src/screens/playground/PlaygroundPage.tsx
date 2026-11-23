import { SlidersHorizontal } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router";

import { useModelStatus, useReady } from "../../api/hooks";
import type { Citation, Role } from "../../api/types";
import { Button } from "../../components/ui/Button";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { OfflineBanner } from "../../components/ui/OfflineBanner";
import { PageHeader } from "../../components/ui/PageHeader";
import { Select } from "../../components/ui/Select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "../../components/ui/Tabs";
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

type RightTab = "source" | "options";

/** Playground screen: query, answer with citations, retrieval debug and source panel (S48). */
export function PlaygroundPage() {
  const { state, ask } = useQueryStream();
  const [searchParams, setSearchParams] = useSearchParams();
  const ready = useReady();
  const models = useModelStatus();
  const initialQuery = searchParams.get("q") ?? "";
  const [question, setQuestion] = useState(initialQuery);
  const [role, setRole] = useState<Role>("patient");
  const [options, setOptions] = useState<PlaygroundOptions>(() => loadOptions());
  const [rightTab, setRightTab] = useState<RightTab>("source");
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
    void ask(trimmed, role, toRunOptions(options));
  }, [ask, isStreaming, options, question, role]);

  const selectCitation = useCallback((citation: Citation) => {
    setSelectedChunkId(citation.chunk_id);
    setSelectedQuote(citation.quote);
    setRightTab("source");
  }, []);

  const selectRow = useCallback(
    (chunkId: string) => {
      const citation = state.answer?.citations.find((item) => item.chunk_id === chunkId);
      setSelectedChunkId(chunkId);
      setSelectedQuote(citation?.quote ?? null);
      setRightTab("source");
    },
    [state.answer],
  );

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
            <Button
              variant="ghost"
              iconOnly
              icon={<SlidersHorizontal size={16} aria-hidden="true" />}
              aria-label={t("playground.optionsButton")}
              onClick={() => setRightTab((current) => (current === "options" ? "source" : "options"))}
            />
          </div>
        }
      />

      <div className="grid min-h-0 flex-1 grid-cols-1 xl:grid-cols-[minmax(0,1fr)_340px]">
        <div className="min-w-0 overflow-y-auto p-6">
          <div className="mx-auto w-full max-w-[880px] space-y-6">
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

        <aside className="hidden min-h-0 border-l border-border bg-surface xl:flex xl:flex-col">
          <Tabs
            value={rightTab}
            onValueChange={(value) => setRightTab(value as RightTab)}
            className="flex min-h-0 flex-1 flex-col"
          >
            <div className="flex h-14 shrink-0 items-center border-b border-border px-4">
              <TabsList ariaLabel={t("playground.title")}>
                <TabsTrigger value="source">{t("playground.source.title")}</TabsTrigger>
                <TabsTrigger value="options">{t("playground.options.title")}</TabsTrigger>
              </TabsList>
            </div>
            <div className="min-h-0 flex-1 overflow-y-auto p-4">
              <TabsContent value="source">
                <SourcePanel chunk={selectedChunk} quote={selectedQuote} />
              </TabsContent>
              <TabsContent value="options">
                <OptionsPanel
                  options={options}
                  onChange={setOptions}
                  rerankerReady={rerankerReady}
                />
              </TabsContent>
            </div>
          </Tabs>
        </aside>
      </div>
    </div>
  );
}
