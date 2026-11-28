import { describe, expect, it } from "vitest";

import { experimentNameLabel, modelStatusLabel, traceNodeSummary } from "./labels";

describe("traceNodeSummary", () => {
  it("summarises every graph node in Spanish without raw keys", () => {
    expect(traceNodeSummary("intake", { question_length: 34 })).toBe(
      "Pregunta de 34 caracteres",
    );
    expect(traceNodeSummary("guard_input", { action: "pass", rule: null })).toBe(
      "Sin bloqueos",
    );
    expect(traceNodeSummary("guard_input", { action: "injection" })).toBe(
      "Bloqueada por la guarda de inyección de instrucciones",
    );
    expect(traceNodeSummary("classify", { domain: "in_domain", medical_advice: false })).toBe(
      "Dentro del dominio",
    );
    expect(traceNodeSummary("classify", { domain: "out_of_domain" })).toBe("Fuera del dominio");
    expect(traceNodeSummary("respond_policy", { status: "blocked_medical" })).toBe(
      "Respuesta de política: Bloqueada",
    );
    expect(traceNodeSummary("plan_queries", { sub_queries: 2 })).toBe("2 consultas planificadas");
    expect(
      traceNodeSummary("retrieve_one", {
        query: "¿Cuánto cuesta la limpieza dental?",
        returned: 5,
      }),
    ).toBe("5 fragmentos para «¿Cuánto cuesta la limpieza dental?»");
    expect(traceNodeSummary("retrieve_one", { query: "interna", returned: 0, denied: true })).toBe(
      "Acceso denegado para «interna»",
    );
    expect(traceNodeSummary("grade", { graded: 5, relevant: 4, uncovered: 0 })).toBe(
      "5 evaluados · 4 relevantes · 0 sin cubrir",
    );
    expect(traceNodeSummary("requery", { round: 1, queries: 2 })).toBe(
      "Ronda 1 · 2 consultas reescritas",
    );
    expect(traceNodeSummary("build_context", { items: 4, denied: 0 })).toBe(
      "4 fragmentos en el contexto",
    );
    expect(traceNodeSummary("generate", { attempt: 1, length: 167 })).toBe(
      "Intento 1 · 167 caracteres",
    );
    expect(traceNodeSummary("validate_citations", { valid: true, unsupported: 0 })).toBe(
      "Citas válidas",
    );
    expect(traceNodeSummary("validate_citations", { valid: false, unsupported: 2 })).toBe(
      "2 oraciones sin respaldo",
    );
    expect(traceNodeSummary("judge_groundedness", { judged: 2, unsupported: 0 })).toBe(
      "2 oraciones evaluadas · 0 sin respaldo",
    );
    expect(
      traceNodeSummary("finalize", { status: "answered", supported: 2, total: 2, partial: false }),
    ).toBe("Respondida · 2 de 2 oraciones respaldadas");
    expect(traceNodeSummary("abstain", { reason: "insufficient_evidence" })).toBe(
      "Sin respuesta: evidencia insuficiente",
    );
    expect(traceNodeSummary("classify", { budget: true })).toBe(
      "Presupuesto de llamadas agotado",
    );
    expect(traceNodeSummary("generate", { error: "protocol" })).toBe(
      "Respuesta del modelo inválida",
    );
    expect(traceNodeSummary("unknown_node", { some_key: 1 })).toBe("1 dato registrado");
    expect(traceNodeSummary("intake", {})).toBe("Sin detalle");
  });
});

describe("experiment and model labels", () => {
  it("shows preset names in Spanish and keeps custom names", () => {
    expect(experimentNameLabel("quick")).toBe("Rápida");
    expect(experimentNameLabel("default")).toBe("Estándar");
    expect(experimentNameLabel("analyzer")).toBe("Analizadores");
    expect(experimentNameLabel("mi-corrida")).toBe("mi-corrida");
  });

  it("labels the deterministic fake model without a raw id", () => {
    expect(modelStatusLabel("fake", "heuristic")).toBe("Modelo demo · determinista");
    expect(modelStatusLabel("ollama", "qwen2.5:7b-instruct")).toBe(
      "Ollama · qwen2.5:7b-instruct",
    );
  });
});
