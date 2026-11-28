import { t, type TranslationKey } from "../i18n/es-EC";

const RETRIEVAL_LABELS: Record<string, TranslationKey> = {
  bm25: "playground.options.mode.bm25",
  hybrid: "playground.options.mode.hybrid",
  vector: "playground.options.mode.vector",
};

/** Human label for a retrieval mode; unknown values stay visible as-is. */
export function retrievalLabel(value: string): string {
  const key = RETRIEVAL_LABELS[value];
  return key != null ? t(key) : value;
}

/** First 8 characters of an identifier for compact select labels (DESIGN §9). */
export function shortIdentifier(value: string, length = 8): string {
  return value.length > length ? `${value.slice(0, length)}…` : value;
}

/** Human metric name used in the run list, e.g. ndcg@5 -> nDCG@5. */
export function metricLabel(value: string): string {
  const match = /^([a-z_]+)@(\d+)$/.exec(value);
  if (match == null) {
    return value;
  }
  const names: Record<string, string> = {
    ndcg: "nDCG",
    recall: "Recall",
    mrr: "MRR",
    context_precision: "Precisión de contexto",
  };
  return `${names[match[1] ?? ""] ?? match[1]}@${match[2]}`;
}

const PROVIDER_KEYS: Record<string, TranslationKey> = {
  ollama: "common.provider.ollama",
  openai: "common.provider.openai",
  fake: "common.provider.fake",
};

const CHUNKING_KEYS: Record<string, TranslationKey> = {
  fixed: "common.chunking.fixed",
  recursive: "common.chunking.recursive",
  markdown: "common.chunking.markdown",
};

/** Human label for a chunker config id, e.g. markdown_600 -> "Markdown · 600". */
export function chunkingLabel(value: string): string {
  const [strategy, size, overlap] = value.split("_");
  const key = strategy != null ? CHUNKING_KEYS[strategy] : undefined;
  if (key == null || size == null) {
    return value;
  }
  return overlap != null ? t(key, { size, overlap }) : t(key, { size });
}

const SOURCE_TYPE_KEYS: Record<string, TranslationKey> = {
  markdown: "common.sourceType.markdown",
  pdf: "common.sourceType.pdf",
  html: "common.sourceType.html",
  docx: "common.sourceType.docx",
};

export function sourceTypeLabel(value: string): string {
  const key = SOURCE_TYPE_KEYS[value];
  return key != null ? t(key) : value;
}

export function providerLabel(value: string): string {
  const key = PROVIDER_KEYS[value];
  return key != null ? t(key) : value;
}

const PRESET_KEYS: Record<string, TranslationKey> = {
  quick: "experimentos.preset.quick",
  default: "experimentos.preset.default",
  analyzer: "experimentos.preset.analyzer",
};

/** Human label for a bundled experiment preset; custom names stay as authored. */
export function experimentNameLabel(value: string): string {
  const key = PRESET_KEYS[value];
  return key != null ? t(key) : value;
}

/** Model status label; the fake provider never exposes its adapter id (DESIGN §10). */
export function modelStatusLabel(provider: string, model: string): string {
  if (provider === "fake") {
    return t("common.provider.demoModel");
  }
  return `${providerLabel(provider)} · ${model}`;
}

const CHANNEL_KEYS: Record<string, TranslationKey> = {
  api: "traza.channel.api",
  cli: "traza.channel.cli",
  ui: "traza.channel.ui",
  mcp: "traza.channel.mcp",
  evaluation: "traza.channel.evaluation",
  seed: "traza.channel.seed",
};

export function channelLabel(value: string): string {
  const key = CHANNEL_KEYS[value];
  return key != null ? t(key) : value;
}

const LLM_TASK_KEYS: Record<string, TranslationKey> = {
  classify: "traza.task.classify",
  rewrite: "traza.task.rewrite",
  grade: "traza.task.grade",
  requery: "traza.task.requery",
  generate: "traza.task.generate",
  judge_groundedness: "traza.task.judge_groundedness",
  judge_answer: "traza.task.judge_answer",
};

export function llmTaskLabel(value: string): string {
  const key = LLM_TASK_KEYS[value];
  return key != null ? t(key) : value;
}

const TRACE_NODE_KEYS: Record<string, TranslationKey> = {
  intake: "traza.node.intake",
  guard_input: "traza.node.guard_input",
  classify: "traza.node.classify",
  respond_policy: "traza.node.respond_policy",
  plan_queries: "traza.node.plan_queries",
  retrieve_one: "traza.node.retrieve_one",
  grade: "traza.node.grade",
  requery: "traza.node.requery",
  build_context: "traza.node.build_context",
  generate: "traza.node.generate",
  validate_citations: "traza.node.validate_citations",
  judge_groundedness: "traza.node.judge_groundedness",
  finalize: "traza.node.finalize",
  abstain: "traza.node.abstain",
};

export function traceNodeLabel(value: string): string {
  const key = TRACE_NODE_KEYS[value];
  return key != null ? t(key) : value;
}

const AUDIT_EVENT_KEYS: Record<string, TranslationKey> = {
  "auth.login": "audit.event.auth.login",
  "auth.logout": "audit.event.auth.logout",
  "auth.failed": "audit.event.auth.failed",
  "ingest.document": "audit.event.ingest.document",
  "ingest.quarantined": "audit.event.ingest.quarantined",
  "doc.delete": "audit.event.doc.delete",
  "index.embed": "audit.event.index.embed",
  "query.answered": "audit.event.query.answered",
  "guard.blocked": "audit.event.guard.blocked",
  "access.denied": "audit.event.access.denied",
  "policy.blocked_output": "audit.event.policy.blocked_output",
  "settings.changed": "audit.event.settings.changed",
  "apikey.created": "audit.event.apikey.created",
  "apikey.revoked": "audit.event.apikey.revoked",
  "experiment.run": "audit.event.experiment.run",
  "eval.run": "audit.event.eval.run",
  "model.pull": "audit.event.model.pull",
};

export function auditEventLabel(value: string): string {
  const key = AUDIT_EVENT_KEYS[value];
  return key != null ? t(key) : value;
}

const ACTOR_KEYS: Record<string, TranslationKey> = {
  api: "audit.actor.api",
  cli: "audit.actor.cli",
  ingest: "audit.actor.ingest",
  seed: "audit.actor.seed",
  system: "audit.actor.system",
  graph: "audit.actor.graph",
};

export function actorLabel(value: string): string {
  const key = ACTOR_KEYS[value];
  return key != null ? t(key) : value;
}

function asNumber(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function asText(value: unknown): string | null {
  return typeof value === "string" && value.length > 0 ? value : null;
}

function plural(count: number, one: TranslationKey, many: TranslationKey, params: Record<string, string | number> = {}): string {
  return t(count === 1 ? one : many, { ...params, count });
}

const GUARD_ACTION_KEYS: Record<string, TranslationKey> = {
  injection: "traza.guard.injection",
  emergency: "traza.guard.emergency",
  medical: "traza.guard.medical",
};

const STATUS_KEYS: Record<string, TranslationKey> = {
  answered: "traza.status.answered",
  abstained: "traza.status.abstained",
  out_of_domain: "traza.status.out_of_domain",
  blocked_medical: "traza.status.blocked",
  blocked_emergency: "traza.status.blocked",
  blocked_injection: "traza.status.blocked",
  error: "traza.status.error",
};

const REASON_KEYS: Record<string, TranslationKey> = {
  insufficient_evidence: "traza.reason.insufficient_evidence",
  budget: "traza.reason.budget",
  llm_protocol: "traza.reason.llm_protocol",
};

/** Human label for an answer status (DESIGN §10 plain language). */
export function answerStatusLabel(value: string): string {
  const key = STATUS_KEYS[value];
  return key != null ? t(key) : t("traza.status.unknown");
}

/** Human label for an input-guard action. */
export function guardActionLabel(value: string): string {
  const key = GUARD_ACTION_KEYS[value];
  return key != null ? t(key) : t("traza.guard.other");
}

function weakFlags(summary: Record<string, unknown>): string {
  const flags = summary.weak_flags;
  const count = Array.isArray(flags) ? flags.length : 0;
  return count > 0 ? plural(count, "traza.summary.weak.one", "traza.summary.weak.many") : "";
}

/**
 * Spanish one-line summary of a graph node for the trace timeline (T31).
 *
 * Machine keys never reach the screen: every known node has an explicit
 * template and the fallback only reports how many fields were recorded.
 */
export function traceNodeSummary(node: string, summary: Record<string, unknown> | undefined): string {
  const data = summary ?? {};
  if (data.budget === true) {
    return t("traza.summary.budget");
  }
  if (typeof data.error === "string") {
    return t("traza.summary.protocol");
  }
  switch (node) {
    case "intake": {
      const count = asNumber(data.question_length);
      if (count == null || count <= 0) {
        return t("traza.summary.empty");
      }
      return plural(count, "traza.summary.intake.one", "traza.summary.intake.many");
    }
    case "guard_input": {
      const action = asText(data.action) ?? "pass";
      const blocked =
        action === "pass"
          ? t("traza.summary.guard.pass")
          : t("traza.summary.guard.blocked", { action: guardActionLabel(action) });
      return `${blocked}${weakFlags(data)}`;
    }
    case "classify": {
      const domain = data.domain === "out_of_domain" ? "out" : "in";
      const base = t(domain === "out" ? "traza.summary.classify.out" : "traza.summary.classify.in");
      return data.medical_advice === true
        ? `${base}${t("traza.summary.classify.medical")}`
        : base;
    }
    case "respond_policy": {
      const status = asText(data.status);
      return t("traza.summary.policy", {
        status: status != null ? answerStatusLabel(status) : t("traza.status.unknown"),
      });
    }
    case "plan_queries": {
      const count = asNumber(data.sub_queries) ?? 0;
      return plural(count, "traza.summary.plan.one", "traza.summary.plan.many");
    }
    case "retrieve_one": {
      const query = asText(data.query) ?? "";
      if (data.denied === true) {
        return t("traza.summary.retrieve.denied", { query });
      }
      const count = asNumber(data.returned) ?? 0;
      return t(count === 1 ? "traza.summary.retrieve.one" : "traza.summary.retrieve.many", {
        count,
        query,
      });
    }
    case "grade": {
      const relevant = asNumber(data.relevant) ?? 0;
      const graded = asNumber(data.graded) ?? relevant;
      const uncovered = asNumber(data.uncovered) ?? 0;
      return t(graded === 1 ? "traza.summary.grade.one" : "traza.summary.grade.many", {
        graded,
        relevant,
        uncovered,
      });
    }
    case "requery": {
      const count = asNumber(data.queries) ?? 0;
      return t(count === 1 ? "traza.summary.requery.one" : "traza.summary.requery.many", {
        round: asNumber(data.round) ?? 1,
        count,
      });
    }
    case "build_context": {
      const count = asNumber(data.items) ?? 0;
      const base = plural(count, "traza.summary.context.one", "traza.summary.context.many");
      const denied = asNumber(data.denied) ?? 0;
      return denied > 0 ? `${base}${t("traza.summary.context.denied", { denied })}` : base;
    }
    case "generate": {
      const attempt = asNumber(data.attempt) ?? 1;
      const length = asNumber(data.length);
      if (length != null) {
        return t("traza.summary.generate", { attempt, count: length });
      }
      return t("traza.summary.generate.cited", { attempt, count: asNumber(data.cited) ?? 0 });
    }
    case "validate_citations": {
      const valid = data.valid === true || data.ok === true;
      if (valid) {
        return t("traza.summary.citations.ok");
      }
      const count = asNumber(data.unsupported) ?? 0;
      return plural(
        count,
        "traza.summary.citations.unsupported.one",
        "traza.summary.citations.unsupported.many",
      );
    }
    case "judge_groundedness": {
      const judged = asNumber(data.judged) ?? asNumber(data.supported) ?? 0;
      const unsupported = asNumber(data.unsupported) ?? 0;
      return t(judged === 1 ? "traza.summary.judge.one" : "traza.summary.judge.many", {
        count: judged,
        unsupported,
      });
    }
    case "finalize": {
      const status = asText(data.status);
      const supported = asNumber(data.supported) ?? 0;
      const total = asNumber(data.total) ?? 0;
      const base = t(total === 1 ? "traza.summary.finalize.one" : "traza.summary.finalize.many", {
        status: status != null ? answerStatusLabel(status) : t("traza.status.unknown"),
        supported,
        total,
      });
      return data.partial === true
        ? t("traza.summary.finalize.partial", { summary: base })
        : base;
    }
    case "abstain": {
      const reason = asText(data.reason) ?? "";
      const key = REASON_KEYS[reason];
      return t("traza.summary.abstain", {
        reason: key != null ? t(key) : t("traza.reason.unknown"),
      });
    }
    default: {
      const count = Object.keys(data).length;
      if (count === 0) {
        return t("traza.summary.empty");
      }
      return plural(count, "traza.summary.generic.one", "traza.summary.generic.many");
    }
  }
}

/** Spanish summary of one retrieval call recorded in the trace. */
export function traceRetrievalSummary(call: Record<string, unknown>): string {
  const query = asText(call.query) ?? "";
  const count = asNumber(call.returned) ?? 0;
  return t(count === 1 ? "traza.retrievalCall.one" : "traza.retrievalCall.many", {
    query,
    count,
  });
}
