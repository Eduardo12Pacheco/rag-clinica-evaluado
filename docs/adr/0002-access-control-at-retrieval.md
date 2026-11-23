# ADR 0002 — Access control at retrieval

## Context

The knowledge base mixes public information (P0) with an internal reception
protocol (P4). The assistant is exposed through an SDK, CLI, REST API, web UI
and MCP server, with two retrieval roles: `patient` (public chunks only) and
`operator` (public and internal chunks). Filtering after the LLM has seen the
data is too late, and relying on the prompt to "not reveal" internal content is
not a control. A bug in one adapter must not become a data leak in another.

## Decision

Enforce access control in deterministic code at every layer:

1. `AccessPolicy` maps each role to a maximum clearance (`patient` 0,
   `operator` 1).
2. The lexical (FTS5) and vector (sqlite-vec / brute-force) SQL queries filter
   with `clearance <= :max_clearance` inside the index query itself.
3. After fusion and optional reranking, `AccessPolicy.enforce` re-checks every
   chunk and raises `AccessViolation` (with an `access.denied` audit event) if a
   chunk exceeds the role's clearance.
4. The context builder re-checks clearance, and the output filter blocks
   internal fingerprints for patient answers.
5. The role is bound to the credential or transport (API key, MCP server
   instance, session), never to a request parameter.

Property tests exercise all retrieval modes, rerank on/off, arbitrary `k` and
queries quoting the internal document verbatim; a deliberately broken index
proves the post-fusion check neutralises leaks.

## Consequences

- A single forgotten post-filter does not leak: the SQL layer already filters.
- A broken or compromised index implementation does not leak: `enforce` raises.
- Every retrieval path must carry the caller's role explicitly; adding a new
  adapter requires wiring the role and a test.
- Internal content remains visible to operators, including in citations; the
  audit log records denied access attempts.

## Alternatives considered

- **Filter in the prompt**: rejected; prompts are not enforcement.
- **Filter only after retrieval in Python**: rejected as the sole defence; it
  would send internal text to the LLM before rejection and is easy to forget in
  a second adapter.
- **Separate databases per role**: rejected; duplicated indexes drift and make
  experiments harder, while clearance columns are simpler and auditable.
