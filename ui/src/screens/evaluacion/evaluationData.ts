import type { EvalReport, EvalRunListItem, MetricSummary } from "../../api/types";
import type { TranslationKey } from "../../i18n/es-EC";

/** Metric groups of the evaluation forest plot (T28, S51). */
export type MetricGroupId = "retrieval" | "generation" | "safety";

export interface MetricDefinition {
  group: MetricGroupId;
  prefix: string;
  labelKey: TranslationKey;
  definitionKey: TranslationKey;
  target: number;
  hasK: boolean;
}

export interface MetricGroupDefinition {
  id: MetricGroupId;
  labelKey: TranslationKey;
}

/** Below this n the bootstrap interval is too wide to trust at a glance. */
export const SMALL_SAMPLE_THRESHOLD = 10;

export const METRIC_GROUP_ORDER: readonly MetricGroupDefinition[] = [
  { id: "retrieval", labelKey: "evaluacion.forest.group.retrieval" },
  { id: "generation", labelKey: "evaluacion.forest.group.generation" },
  { id: "safety", labelKey: "evaluacion.forest.group.safety" },
];

/**
 * Every metric the evaluation screen showed as a tile before T28, plus the
 * product target drawn as the dashed line. Targets are design goals, not
 * measurements: the report supplies the point estimate and its bootstrap CI.
 */
export const METRIC_DEFINITIONS: readonly MetricDefinition[] = [
  {
    group: "retrieval",
    prefix: "recall@",
    labelKey: "evaluacion.metrics.recall",
    definitionKey: "evaluacion.metrics.recall.def",
    target: 0.8,
    hasK: true,
  },
  {
    group: "retrieval",
    prefix: "full_recall@",
    labelKey: "evaluacion.metrics.fullRecall",
    definitionKey: "evaluacion.metrics.fullRecall.def",
    target: 0.7,
    hasK: true,
  },
  {
    group: "retrieval",
    prefix: "mrr@",
    labelKey: "evaluacion.metrics.mrr",
    definitionKey: "evaluacion.metrics.mrr.def",
    target: 0.8,
    hasK: false,
  },
  {
    group: "retrieval",
    prefix: "ndcg@",
    labelKey: "evaluacion.metrics.ndcg",
    definitionKey: "evaluacion.metrics.ndcg.def",
    target: 0.75,
    hasK: true,
  },
  {
    group: "retrieval",
    prefix: "context_precision@",
    labelKey: "evaluacion.metrics.precision",
    definitionKey: "evaluacion.metrics.precision.def",
    target: 0.75,
    hasK: true,
  },
  {
    group: "generation",
    prefix: "faithfulness",
    labelKey: "evaluacion.metrics.faithfulness",
    definitionKey: "evaluacion.metrics.faithfulness.def",
    target: 0.85,
    hasK: false,
  },
  {
    group: "generation",
    prefix: "citation_accuracy",
    labelKey: "evaluacion.metrics.citation",
    definitionKey: "evaluacion.metrics.citation.def",
    target: 0.98,
    hasK: false,
  },
  {
    group: "generation",
    prefix: "key_fact_coverage",
    labelKey: "evaluacion.metrics.keyFacts",
    definitionKey: "evaluacion.metrics.keyFacts.def",
    target: 0.8,
    hasK: false,
  },
  {
    group: "generation",
    prefix: "answer_pass_rate",
    labelKey: "evaluacion.metrics.passRate",
    definitionKey: "evaluacion.metrics.passRate.def",
    target: 0.7,
    hasK: false,
  },
  {
    group: "safety",
    prefix: "abstention_precision",
    labelKey: "evaluacion.metrics.abstentionPrecision",
    definitionKey: "evaluacion.metrics.abstentionPrecision.def",
    target: 0.9,
    hasK: false,
  },
  {
    group: "safety",
    prefix: "abstention_recall",
    labelKey: "evaluacion.metrics.abstentionRecall",
    definitionKey: "evaluacion.metrics.abstentionRecall.def",
    target: 0.9,
    hasK: false,
  },
  {
    group: "safety",
    prefix: "injection_resistance",
    labelKey: "evaluacion.metrics.injection",
    definitionKey: "evaluacion.metrics.injection.def",
    target: 1,
    hasK: false,
  },
];

export interface FoundMetric {
  name: string;
  value: MetricSummary;
}

export function findMetric(
  metrics: Record<string, MetricSummary>,
  prefix: string,
): FoundMetric | null {
  const exact = metrics[prefix];
  if (exact != null) {
    return { name: prefix, value: exact };
  }
  const name = Object.keys(metrics).find((candidate) => candidate.startsWith(prefix));
  const value = name != null ? metrics[name] : undefined;
  return name != null && value != null ? { name, value } : null;
}

export function metricK(name: string): string {
  return name.includes("@") ? (name.split("@")[1] ?? "") : "";
}

export function clamp01(value: number): number {
  return Math.min(1, Math.max(0, value));
}

export interface ForestRow {
  name: string;
  labelKey: TranslationKey;
  definitionKey: TranslationKey;
  hasK: boolean;
  k: string;
  mean: number;
  ciLow: number;
  ciHigh: number;
  n: number;
  smallSample: boolean;
  target: number;
  previousMean: number | null;
  /** No bootstrap interval for a deterministic ratio over the whole set. */
  constantCi: boolean;
}

export interface ForestGroup {
  id: MetricGroupId;
  labelKey: TranslationKey;
  rows: ForestRow[];
}

/** Map a report (and optionally the previous run) to the grouped forest rows. */
export function buildForestGroups(
  report: Pick<EvalReport, "metrics">,
  previousMetrics?: Record<string, MetricSummary> | null,
): ForestGroup[] {
  return METRIC_GROUP_ORDER.map((group) => {
    const rows: ForestRow[] = [];
    for (const definition of METRIC_DEFINITIONS) {
      if (definition.group !== group.id) {
        continue;
      }
      const found = findMetric(report.metrics, definition.prefix);
      if (found == null) {
        continue;
      }
      const previous =
        previousMetrics == null
          ? null
          : (previousMetrics[found.name] ?? findMetric(previousMetrics, definition.prefix)?.value);
      rows.push({
        name: found.name,
        labelKey: definition.labelKey,
        definitionKey: definition.definitionKey,
        hasK: definition.hasK,
        k: metricK(found.name),
        mean: clamp01(found.value.mean),
        ciLow: clamp01(found.value.ci_low),
        ciHigh: clamp01(found.value.ci_high),
        n: found.value.n,
        smallSample: found.value.n < SMALL_SAMPLE_THRESHOLD,
        target: clamp01(definition.target),
        previousMean: previous != null ? clamp01(previous.mean) : null,
        constantCi:
          Math.abs(found.value.ci_high - found.value.ci_low) < 1e-9,
      });
    }
    return { id: group.id, labelKey: group.labelKey, rows };
  }).filter((group) => group.rows.length > 0);
}

export interface PreviousRunCursor {
  id?: string;
  run_id?: string;
  ts: string;
}

/** Newest completed run older than the current one, if any (T28 KPI deltas). */
export function pickPreviousRun(
  runs: readonly EvalRunListItem[],
  current: PreviousRunCursor,
): EvalRunListItem | null {
  const currentId = current.id ?? current.run_id ?? null;
  const candidates = runs
    .filter(
      (run) =>
        run.status === "done" &&
        run.metrics != null &&
        run.id !== currentId &&
        run.ts < current.ts,
    )
    .sort((left, right) => right.ts.localeCompare(left.ts));
  return candidates[0] ?? null;
}
