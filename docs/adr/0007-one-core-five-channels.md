# ADR 0007 — One core, five channels, MCP role binding

## Context

The same assistant must be usable from Python, a terminal, HTTP clients, a React
UI and an MCP client such as Claude Code. Duplicating orchestration per channel
would drift in policy enforcement, traces and evaluation. MCP clients also need
a clear answer to "which role am I?" without trusting request content.

## Decision

Keep one application core (`ClinicRag` plus the graph, retrieval, ingestion and
evaluation services) and expose it through adapters:

| Channel | Adapter | Role binding |
|---|---|---|
| SDK | `ClinicRag` facade | `role` argument of the call |
| CLI | Typer commands | command/session role |
| REST + SSE | FastAPI `/api/v1` | operator session cookie or API key with fixed role |
| UI | React SPA calling the API | operator session; patient preview |
| MCP | `MCPServer` per role, stdio and streamable HTTP | fixed at server construction (`--role`, default `patient`) |

No tool or endpoint accepts a role parameter. API keys store their role; an MCP
server is built per role, and inside `serve` the mounts `/mcp/patient/` and
`/mcp/operator/` authenticate a bearer key whose role must match the mount. A
request may narrow what the credential allows (for example an operator previewing
as patient) but never widen it. The shared core guarantees identical guardrails,
audit events and traces across channels.

## Consequences

- A policy fix lands once and applies to every interface; tests exercise the same
  access property through SDK, REST and MCP.
- MCP operators need an explicit `--role operator` (a warning goes to stderr);
  exposing operator data is a deliberate, auditable act.
- The UI cannot bypass the API: it is another client, not a privileged backdoor.
- The MCP SDK requires its own lifespan when mounted; the FastAPI lifespan enters
  every session manager through one `AsyncExitStack`.
- Channel-specific concerns (SSE framing, CSRF, stdio log redirection) stay in
  adapters and never leak into `application/`.

## Alternatives considered

- **A separate MCP service with its own retrieval code**: rejected; policy drift
  and duplicated tests.
- **Role as an MCP tool argument**: rejected; a model could ask for a higher role.
- **Trusting the UI to hide internal documents**: rejected; hiding is not access
  control.
- **One MCP server that switches role per call**: rejected; the credential/transport
  must bind the role.
