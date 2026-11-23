# ADR 0001 — LangGraph over plain chains

## Context

The assistant must answer only from retrieved evidence, support multi-hop
questions, retry retrieval when grading says the context is insufficient, and
abstain instead of hallucinating. It also needs deterministic termination,
traceable node execution and a Mermaid view of the pipeline. A plain LCEL chain
expresses a fixed pipeline poorly when it contains bounded loops, fan-out and
per-run state.

## Decision

Implement the agentic RAG pipeline as a LangGraph `StateGraph` with explicit
nodes, conditional edges, bounded loops (`max_retrieval_rounds = 2`,
`max_generation_attempts = 2`, `max_llm_calls = 14`), parallel sub-query
fan-out through `Send`, JSON-compatible typed state, and an optional
`SqliteSaver` checkpointer keyed by `thread_id = run_id`. The graph lives in
`application/graph/` and depends on ports only, so it is testable with scripted
models without touching I/O.

## Consequences

- Every transition is explicit and unit-testable; termination is a property
  test, not a hope.
- The graph can be exported with `draw_mermaid()` and a drift test keeps
  `docs/graph.md` honest.
- More boilerplate than a chain: state, reducers and routing need care.
- LangGraph is an application-layer dependency; the domain remains pure.

## Alternatives considered

- **Plain Python state machine**: full control but reimplements checkpointing,
  streaming and graph export; rejected as unnecessary.
- **LangChain `AgentExecutor`**: opaque loop control, weak bounded-loop
  guarantees and implicit prompts; rejected.
- **Single LCEL chain**: cannot express bounded re-retrieval or conditional
  abstention without becoming a state machine in disguise; rejected.
