import { useCallback, useRef, useState } from "react";

import { streamQuery } from "../../api/sse";
import type {
  Answer,
  Classification,
  GuardOutcome,
  RetrievedChunk,
  Role,
  RunOptions,
  ScoreBreakdown,
} from "../../api/types";
import type { TraceStep } from "../../components/domain/TraceTimeline";

/** One row of the retrieval debug table; scores arrive with the final answer. */
export interface RetrievalRow {
  chunk_id: string;
  doc_id: string;
  doc_title: string;
  classification: Classification;
  rank: number;
  source_query: string | null;
  scores: ScoreBreakdown | null;
  relevant: boolean | null;
}

export interface ContextRow {
  n: number;
  chunk_id: string;
  doc_title: string;
  heading_path: string[];
  classification: Classification;
}

export interface QueryStreamState {
  status: "idle" | "streaming" | "done" | "error";
  question: string;
  runId: string | null;
  answer: Answer | null;
  guard: GuardOutcome | null;
  rows: RetrievalRow[];
  contextRows: ContextRow[];
  trace: TraceStep[];
  rounds: number;
  error: string | null;
}

const INITIAL_STATE: QueryStreamState = {
  status: "idle",
  question: "",
  runId: null,
  answer: null,
  guard: null,
  rows: [],
  contextRows: [],
  trace: [],
  rounds: 0,
  error: null,
};

function rowFromChunk(chunk: RetrievedChunk, relevant: boolean | null): RetrievalRow {
  return {
    chunk_id: chunk.chunk_id,
    doc_id: chunk.doc_id,
    doc_title: chunk.doc_title,
    classification: chunk.classification,
    rank: chunk.rank,
    source_query: chunk.source_query,
    scores: chunk.scores,
    relevant,
  };
}

function mergeRow(rows: RetrievalRow[], incoming: RetrievalRow): RetrievalRow[] {
  const index = rows.findIndex((row) => row.chunk_id === incoming.chunk_id);
  if (index === -1) {
    return [...rows, incoming];
  }
  const next = [...rows];
  next[index] = { ...next[index], ...incoming } as RetrievalRow;
  return next;
}

/** Apply one typed SSE event to the Playground state (S48, D34). */
export function reduceEvent(state: QueryStreamState, event: string, data: Record<string, unknown>): QueryStreamState {
  switch (event) {
    case "run_started":
      return { ...state, runId: typeof data.run_id === "string" ? data.run_id : state.runId };
    case "guard": {
      const action = data.action;
      if (action === "pass" || action === "injection" || action === "emergency" || action === "medical") {
        return {
          ...state,
          guard: {
            action,
            rule: typeof data.rule === "string" ? data.rule : null,
            weak_flags: Array.isArray(data.weak_flags) ? (data.weak_flags as string[]) : [],
          },
        };
      }
      return state;
    }
    case "node_finished": {
      const node = typeof data.node === "string" ? data.node : "";
      if (node === "") {
        return state;
      }
      const step: TraceStep = {
        node,
        duration_ms: typeof data.duration_ms === "number" ? data.duration_ms : 0,
        summary: typeof data.summary === "string" ? data.summary : undefined,
        data: data as Record<string, unknown>,
      };
      const rounds = state.rounds + (node === "retrieve_one" || node === "requery" ? 1 : 0);
      return { ...state, trace: [...state.trace, step], rounds };
    }
    case "retrieval": {
      const items = Array.isArray(data.items) ? data.items : [];
      let rows = state.rows;
      for (const raw of items) {
        if (typeof raw !== "object" || raw === null) {
          continue;
        }
        const item = raw as Record<string, unknown>;
        const chunkId = item.chunk_id;
        const classification = item.classification;
        if (typeof chunkId !== "string" || (classification !== "public" && classification !== "internal")) {
          continue;
        }
        rows = mergeRow(rows, {
          chunk_id: chunkId,
          doc_id: typeof item.doc_id === "string" ? item.doc_id : "",
          doc_title: typeof item.doc_title === "string" ? item.doc_title : "",
          classification,
          rank: typeof item.rank === "number" ? item.rank : rows.length + 1,
          source_query: typeof item.source_query === "string" ? item.source_query : null,
          scores: null,
          relevant: null,
        });
      }
      return { ...state, rows };
    }
    case "grades": {
      const items = Array.isArray(data.items) ? data.items : [];
      let rows = state.rows;
      for (const raw of items) {
        if (typeof raw !== "object" || raw === null) {
          continue;
        }
        const item = raw as Record<string, unknown>;
        if (typeof item.chunk_id !== "string" || typeof item.relevant !== "boolean") {
          continue;
        }
        rows = rows.map((row) =>
          row.chunk_id === item.chunk_id ? { ...row, relevant: item.relevant as boolean } : row,
        );
      }
      return { ...state, rows };
    }
    case "context": {
      const items = Array.isArray(data.items) ? data.items : [];
      const contextRows: ContextRow[] = [];
      for (const raw of items) {
        if (typeof raw !== "object" || raw === null) {
          continue;
        }
        const item = raw as Record<string, unknown>;
        if (typeof item.chunk_id !== "string") {
          continue;
        }
        const classification = item.classification === "internal" ? "internal" : "public";
        contextRows.push({
          n: typeof item.n === "number" ? item.n : contextRows.length + 1,
          chunk_id: item.chunk_id,
          doc_title: typeof item.doc_title === "string" ? item.doc_title : "",
          heading_path: Array.isArray(item.heading_path) ? (item.heading_path as string[]) : [],
          classification,
        });
      }
      return { ...state, contextRows };
    }
    case "answer": {
      const answer = data as unknown as Answer;
      if (typeof answer.status !== "string" || typeof answer.text !== "string") {
        return state;
      }
      const grades = answer.grades ?? {};
      const rows = (answer.retrieved ?? []).map((chunk) =>
        rowFromChunk(chunk, grades[chunk.chunk_id] ?? null),
      );
      return {
        ...state,
        status: "done",
        answer,
        rows: rows.length > 0 ? rows : state.rows,
        contextRows:
          (answer.context ?? []).map((chunk, index) => ({
            n: index + 1,
            chunk_id: chunk.chunk_id,
            doc_title: chunk.doc_title,
            heading_path: chunk.heading_path,
            classification: chunk.classification,
          })) || state.contextRows,
        guard: answer.guard ?? state.guard,
      };
    }
    case "done":
      return { ...state, status: "done" };
    case "error": {
      const message = typeof data.message === "string" ? data.message : null;
      return { ...state, status: "error", error: message };
    }
    default:
      return state;
  }
}

/** Consume `POST /query/stream` and expose incremental state to the Playground. */
export function useQueryStream() {
  const [state, setState] = useState<QueryStreamState>(INITIAL_STATE);
  const controllerRef = useRef<AbortController | null>(null);

  const ask = useCallback(async (question: string, role: Role, options: RunOptions) => {
    controllerRef.current?.abort();
    const controller = new AbortController();
    controllerRef.current = controller;
    setState({ ...INITIAL_STATE, status: "streaming", question });

    try {
      await streamQuery(
        { question, role, options },
        (event) => {
          setState((previous) => reduceEvent(previous, event.event, event.data));
        },
        controller.signal,
      );
      setState((previous) => (previous.status === "streaming" ? { ...previous, status: "done" } : previous));
    } catch (error) {
      if (controller.signal.aborted) {
        setState((previous) => ({ ...previous, status: "idle" }));
        return;
      }
      setState((previous) => ({
        ...previous,
        status: "error",
        error: error instanceof Error ? error.message : null,
      }));
    }
  }, []);

  const reset = useCallback(() => {
    controllerRef.current?.abort();
    controllerRef.current = null;
    setState(INITIAL_STATE);
  }, []);

  return { state, ask, reset };
}
