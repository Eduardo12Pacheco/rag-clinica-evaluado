import type { RunOptions } from "../../api/types";
import { Field } from "../../components/ui/Field";
import { Select } from "../../components/ui/Select";
import { Switch } from "../../components/ui/Switch";
import { Tooltip } from "../../components/ui/Tooltip";
import { t, type TranslationKey } from "../../i18n/es-EC";

export const PLAYGROUND_OPTIONS_KEY = "clinic.playground.options";

export interface PlaygroundOptions {
  mode: "hybrid" | "bm25" | "vector";
  k: number;
  rerank: boolean;
  judge: "off" | "deterministic" | "llm";
}

export const DEFAULT_OPTIONS: PlaygroundOptions = {
  mode: "hybrid",
  k: 5,
  rerank: false,
  judge: "deterministic",
};

const MODE_LABELS: Record<PlaygroundOptions["mode"], TranslationKey> = {
  hybrid: "playground.options.mode.hybrid",
  bm25: "playground.options.mode.bm25",
  vector: "playground.options.mode.vector",
};

const JUDGE_LABELS: Record<PlaygroundOptions["judge"], TranslationKey> = {
  off: "playground.options.judge.off",
  deterministic: "playground.options.judge.deterministic",
  llm: "playground.options.judge.llm",
};

/** Load persisted Playground options, falling back to defaults on bad storage. */
export function loadOptions(): PlaygroundOptions {
  try {
    const raw = window.localStorage.getItem(PLAYGROUND_OPTIONS_KEY);
    if (!raw) {
      return DEFAULT_OPTIONS;
    }
    const parsed = JSON.parse(raw) as Partial<PlaygroundOptions>;
    const mode = parsed.mode;
    const judge = parsed.judge;
    const parsedK = typeof parsed.k === "number" ? parsed.k : DEFAULT_OPTIONS.k;
    const validK = parsedK < 1 || parsedK > 10 ? DEFAULT_OPTIONS.k : parsedK;
    return {
      mode: mode === "bm25" || mode === "vector" || mode === "hybrid" ? mode : DEFAULT_OPTIONS.mode,
      k: validK,
      rerank: parsed.rerank === true,
      judge: judge === "off" || judge === "llm" || judge === "deterministic" ? judge : DEFAULT_OPTIONS.judge,
    };
  } catch {
    return DEFAULT_OPTIONS;
  }
}

/** Persist options; storage failures never break the screen. */
export function saveOptions(options: PlaygroundOptions): void {
  try {
    window.localStorage.setItem(PLAYGROUND_OPTIONS_KEY, JSON.stringify(options));
  } catch {
    // ignore quota/private-mode failures
  }
}

export function toRunOptions(options: PlaygroundOptions): RunOptions {
  return { mode: options.mode, k: options.k, rerank: options.rerank, judge: options.judge };
}

interface OptionsPanelProps {
  options: PlaygroundOptions;
  onChange: (options: PlaygroundOptions) => void;
  rerankerReady: boolean;
}

/** Options tab: retrieval mode, k, reranker and judge (S48). */
export function OptionsPanel({ options, onChange, rerankerReady }: OptionsPanelProps) {
  const rerankerDisabled = !rerankerReady;

  return (
    <div className="space-y-4" data-testid="options-panel">
      <Field label={t("playground.options.mode")} htmlFor="playground-mode">
        <Select
          id="playground-mode"
          value={options.mode}
          onValueChange={(value) =>
            onChange({ ...options, mode: value as PlaygroundOptions["mode"] })
          }
          options={(["hybrid", "bm25", "vector"] as const).map((value) => ({
            value,
            label: t(MODE_LABELS[value]),
          }))}
        />
      </Field>

      <Field label={t("playground.options.k")} htmlFor="playground-k">
        <Select
          id="playground-k"
          value={String(options.k)}
          onValueChange={(value) => onChange({ ...options, k: Number.parseInt(value, 10) })}
          options={[1, 3, 5, 8, 10].map((value) => ({ value: String(value), label: String(value) }))}
        />
      </Field>

      <div className="flex items-center justify-between gap-3">
        <div className="space-y-0.5">
          <p className="text-[13px] font-medium text-muted">{t("playground.options.rerank")}</p>
          {rerankerDisabled ? (
            <p className="text-xs text-subtle">{t("playground.options.rerankUnavailable")}</p>
          ) : null}
        </div>
        <Tooltip label={t("playground.options.rerankUnavailable")}>
          <span>
            <Switch
              checked={options.rerank}
              onCheckedChange={(checked) => onChange({ ...options, rerank: checked })}
              disabled={rerankerDisabled}
              ariaLabel={t("playground.options.rerank")}
            />
          </span>
        </Tooltip>
      </div>

      <Field label={t("playground.options.judge")} htmlFor="playground-judge">
        <Select
          id="playground-judge"
          value={options.judge}
          onValueChange={(value) =>
            onChange({ ...options, judge: value as PlaygroundOptions["judge"] })
          }
          options={(["off", "deterministic", "llm"] as const).map((value) => ({
            value,
            label: t(JUDGE_LABELS[value]),
          }))}
        />
      </Field>
    </div>
  );
}
