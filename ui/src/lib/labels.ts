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
