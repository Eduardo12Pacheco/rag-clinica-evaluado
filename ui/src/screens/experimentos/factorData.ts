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
