import type { ExperimentResult, ExperimentRunCell } from "../../api/types";

export interface FactorPoint {
  level: string;
  value: number;
  ciLow: number;
  ciHigh: number;
  n: number;
}

export type FactorName = "chunking" | "analyzer" | "retrieval" | "rerank" | "k";

const CI_Z = 1.96;

function levelOf(run: ExperimentRunCell, factor: FactorName): string {
  switch (factor) {
    case "chunking":
      return run.chunking;
    case "analyzer":
      return run.analyzer;
    case "retrieval":
      return run.retrieval;
    case "rerank":
      return run.rerank ? "1" : "0";
    case "k":
      return String(run.k);
  }
}

function mean(values: number[]): number {
  return values.reduce((total, value) => total + value, 0) / values.length;
}

/**
 * Mean metric per factor level with a 95% normal-approximation interval.
 *
 * Non-`k` factors only use runs at the spec reference depth so depth does not
 * confound the marginal effects; `k` groups each run by its own depth. The
 * published `factor_effects` map is not used because it is a mean-only summary
 * (the review saw it plotted as if it were an absolute delta).
 */
export function factorChartData(
  result: ExperimentResult,
  factor: FactorName,
): FactorPoint[] {
  const referenceK = result.spec.reference_k;
  const buckets = new Map<string, number[]>();
  for (const run of result.runs) {
    if (factor !== "k" && run.k !== referenceK) {
      continue;
    }
    const metricName = factor === "k" ? `ndcg@${run.k}` : `ndcg@${referenceK}`;
    const value = run.metrics[metricName]?.mean;
    if (value == null || Number.isNaN(value)) {
      continue;
    }
    const level = levelOf(run, factor);
    const values = buckets.get(level) ?? [];
    values.push(value);
    buckets.set(level, values);
  }
  return [...buckets.entries()]
    .sort(([left], [right]) => {
      if (factor !== "k") {
        return 0;
      }
      return Number(left) - Number(right);
    })
    .map(([level, values]) => {
      const value = mean(values);
      const n = values.length;
      if (n < 2) {
        return { level, value, ciLow: value, ciHigh: value, n };
      }
      const variance =
        values.reduce((total, item) => total + (item - value) ** 2, 0) / n;
      const margin = CI_Z * Math.sqrt(variance / n);
      return { level, value, ciLow: value - margin, ciHigh: value + margin, n };
    });
}

/** Metric factors use [0, 1]; delta factors get a zero-centered diverging axis. */
export function factorAxisDomain(points: FactorPoint[]): [number, number] {
  const extremes = points.flatMap((point) => [point.ciLow, point.ciHigh]);
  if (!extremes.some((value) => value < 0)) {
    return [0, 1];
  }
  const maxAbs = Math.max(...extremes.map((value) => Math.abs(value)));
  const bound = Math.ceil((maxAbs + 0.05) * 100) / 100;
  return [-bound, bound];
}

export interface FactorComparison extends FactorPoint {
  /** Difference of the level mean against the reference level mean. */
  delta: number;
  /** True when the 95 % intervals of the level and the reference overlap. */
  overlapsBaseline: boolean;
  isBaseline: boolean;
}

export interface FactorComparisonSet {
  baseline: FactorComparison;
  comparisons: FactorComparison[];
}

const DEFAULT_LEVELS: Record<FactorName, string> = {
  chunking: "markdown_600",
  analyzer: "fold_stem",
  retrieval: "hybrid",
  rerank: "0",
  k: "5",
};

function referenceLevel(result: ExperimentResult, factor: FactorName): string {
  if (factor === "k") {
    return String(result.spec.reference_k);
  }
  return DEFAULT_LEVELS[factor];
}

/**
 * Compare every factor level with the reference level of the default config.
 *
 * The dot plot needs a delta and an overlap verdict per level so a reader can
 * see at a glance whether a better mean is backed by non-overlapping intervals
 * (e.g. "markdown_600 vs fixed_400, +0.16, CIs do not overlap").
 */
export function factorComparisons(
  result: ExperimentResult,
  factor: FactorName,
): FactorComparisonSet | null {
  const points = factorChartData(result, factor);
  if (points.length === 0) {
    return null;
  }
  const wanted = referenceLevel(result, factor);
  const baselinePoint =
    points.find((point) => point.level === wanted) ??
    points.reduce((best, point) => (point.value > best.value ? point : best), points[0]!);
  const baseline: FactorComparison = {
    ...baselinePoint,
    delta: 0,
    overlapsBaseline: true,
    isBaseline: true,
  };
  const comparisons = points
    .map((point): FactorComparison => {
      const overlaps =
        point.ciHigh >= baseline.ciLow && point.ciLow <= baseline.ciHigh;
      return {
        ...point,
        delta: point.value - baseline.value,
        overlapsBaseline: overlaps,
        isBaseline: point.level === baseline.level,
      };
    })
    .sort((left, right) => right.value - left.value || left.level.localeCompare(right.level));
  return { baseline, comparisons };
}
