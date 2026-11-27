# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-11-23

> Status: **not published**. GitHub Actions is blocked by an account billing
> lock, so the `v0.1.0` tag and the GitHub Release do not exist yet. The entries
> below describe the intended release content, not a public release.

### Added

- **domain:** Add errors, fixed messages and identifier helpers
- **domain:** Add core domain models
- **domain:** Add Spanish analyzer
- **domain:** Add role clearance access policy
- **domain:** Add internal leak detector
- **domain:** Add PII and secret redaction
- **domain:** Add hash-chained audit verification
- **domain:** Add chunking strategies
- **domain:** Add RRF fusion and citation validator
- **domain:** Add guardrails and injection scanner
- **domain:** Add retrieval and evaluation metrics
- **data:** Add facts contract, internal protocol and poisoned fixture
- **data:** Add clinic information and service knowledge base
- **data:** Add treatment, payment and FAQ knowledge base documents
- **data:** Add golden dataset v1
- **data:** Add format fixtures generator for pdf, html and docx
- **config:** Add full typed settings model
- **ports:** Add application protocols and storage records
- **storage:** Add engine, SQLAlchemy tables and Alembic 0001
- **storage:** Add FTS5 lexical index
- **storage:** Add sqlite-vec index with brute-force fallback
- **storage:** Add document store, audit and trace repositories
- **secrets:** Add write-only OpenAI key storage
- **llm:** Add structured output schemas for LLM tasks
- **embeddings:** Add deterministic fake hash embeddings
- **embeddings:** Add Ollama embeddings adapter with retries
- **embeddings:** Add OpenAI embeddings adapter
- **llm:** Add JSON extraction and scripted chat model
- **llm:** Add Ollama structured chat adapter
- **llm:** Add OpenAI structured chat adapter
- **config:** Add model adapter factories
- **parsers:** Add markdown and html parsers with canonical text
- **parsers:** Add pdf, docx and parser registry
- **ingest:** Add parser registry port, sidecar metadata and quarantine release
- **ingest:** Add idempotent versioned ingestion with quarantine
- **cli:** Add ingest and docs commands
- **rerank:** Add fake and ONNX cross-encoder rerankers
- **rerank:** Add checksummed Hugging Face model store
- **retrieval:** Add hybrid retrieval service with RRF and access enforcement
- **cli:** Add search, index and models commands
- **graph:** Add typed state and dependency contracts
- **graph:** Add structured prompt contracts
- **graph:** Add context builder and bounded routing
- **graph:** Add agentic RAG node factories
- **graph:** Add compiled graph, runner, streaming and tracing
- **graph:** Quote the best supporting chunk sentence
- **llm:** Add deterministic heuristic chat model
- **sdk:** Add ClinicRag facade, final container and pinned public API
- **cli:** Add structured logging and the seed command
- **cli:** Add ask and chat commands with Rich rendering
- **cli:** Add graph, audit and users commands
- **cli:** Add doctor and generated configuration docs
- **integrations:** Add role-bound LangChain retriever and runnable examples
- **eval:** Add golden dataset schema and YAML repository
- **eval:** Add quote-anchored gold chunk resolution
- **eval:** Add judges and calibration set
- **eval:** Add runner, report aggregation and regression gate
- **cli:** Add eval command, report writers and docs generation
- **experiments:** Add spec, grid expansion and presets
- **experiments:** Add runner, result schema and regression gate
- **reporting:** Add deterministic token-based SVG charts
- **experiments:** Add report assets and markdown writer
- **cli:** Add experiment run, report and list commands
- **mcp:** Add role-bound server with three read-only tools
- **mcp:** Add mountable streamable HTTP endpoints with bearer roles
- **mcp:** Add serve, selftest and client configuration commands
- **auth:** Add operator accounts, sessions and API keys
- **api:** Add auth dependencies, CSRF and security headers
- **api:** Add query, streaming, jobs and API key endpoints
- **api:** Add documents, evaluation, experiments and settings endpoints
- **api:** Add application factory with static UI and MCP mounts
- **cli:** Add serve and OpenAPI commands and real demo users
- **ui:** Add design tokens, theme and Spanish i18n catalog
- **ui:** Add base UI components with token-driven states
- **ui:** Add domain badges, stat card and trace timeline
- **ui:** Add typed API client, SSE stream parser and hooks
- **ui:** Add app shell, router, auth guard and login screen
- **cli:** Add ui build command and bundle the SPA in the wheel
- **ui:** Add document and chunk API bindings
- **ui:** Add Spanish strings for playground and documents
- **ui:** Add agentic query stream state
- **ui:** Add playground query, answer and citation components
- **ui:** Add retrieval debug table, source panel and options
- **ui:** Add playground screen
- **ui:** Add documents table, drawer and upload dialog
- **ui:** Add document viewer with chunk spans and versions
- **ui:** Add documentos screen and routes
- **ui:** Add bindings for experiments, evaluation, audit and traces
- **ui:** Add Spanish strings for operations screens
- **ui:** Add experiment run list, comparison and factor charts
- **ui:** Add experiment run detail, new-run dialog and screen
- **ui:** Add evaluation KPI cards, metrics and scenario table
- **ui:** Add evaluation run controls, history and screen
- **ui:** Add auditoria and trazas screens with deep links
- **api:** Add MCP client snippets endpoint
- **ui:** Add ajustes screen with model, retrieval, access and MCP cards
- **ui:** Add command palette and keyboard navigation
- **eval:** Record portable environment and render real-model docs
- **experiments:** Report dev and test halves for real runs
- **defaults:** Use vector retrieval from real measurement
- **cli:** Report frozen mode in doctor
- **install:** Add install.sh and install.ps1 with checksum verification
- **compose:** Add compose bundle with app, Ollama and model-pull
- **docs:** Add deterministic hero SVG generator


### Changed

- **storage:** Remove stray blank lines in FTS deletes
- **domain:** Move pure document helpers out of adapters


### Fixed

- **ui:** Keep document timestamp width stable in visual tests
- **arch:** Decode subprocess output as UTF-8 on Windows
- **storage:** Handle null sqlite-vec distance for zero vectors
- **api:** Report the built SPA in readiness
- **api:** Allow Radix inline styles in the CSP
- **ui:** Keep hover contrast and table scroll regions accessible
- **graph:** Run the configured groundedness judge
- **domain:** Keep trailing citation groups with their sentence
- **graph:** Request inline citations in the generation prompt
- **experiments:** Select the dev-split winner
- **docs:** Pin platform-only licenses for cross-OS stability
- **install:** Extract the Windows zip and normalize file URLs in CI


### Documentation

- Add the Spanish and English README with generated metrics, hero SVGs and captured media
- Add ARCHITECTURE, POLICY, CHANNELS, SDK and ADR 0003/0004/0006/0007/0008 guides
- Refresh captured screenshots and demo GIF from the final UI build
- Add license, contributing, security and first ADRs
- Add ADR-0005 and ADR-0009
- Add SDK guide and raise the coverage gate to 85
- **eval:** Add fake baseline, calibration results and EVAL report
- **experiments:** Add fake-model baseline and generated report
- **experiments:** Derive limitation counts from the run
- **mcp:** Add MCP guide and runnable client example
- **ui:** Add captured screenshots and demo GIF
- **eval:** Add measured real-model retrieval results
- **eval:** Add measured real-model evaluation results
- **eval:** Compare the ablation on the same quick set
- Add PACKAGING.md and complete the third-party inventory
- Pin measured Ollama model digests
- Document the compose bundle and release flow
- Complete the architecture and policy guides
- Document the five channels and finalize the SDK guide
- **adr:** Add ADRs 0003, 0004, 0006, 0007 and 0008
- Add Spanish and English README with generated metrics and media
- Quote the final 86-chunk knowledge base in generated reports


### Tests

- **domain:** Cover chunking invariants and boundaries
- **domain:** Cover RRF fusion and citation validation
- **domain:** Cover guard families and injection scanning
- **domain:** Extend chunking boundary coverage
- **data:** Add golden schema and guard-on-golden contract tests
- **data:** Add KB, scanner and format fixture contract tests
- **data:** Tighten KB and golden contract assertions
- **storage:** Add index clearance property tests
- **adapters:** Add embeddings and chat port contract suites
- **adapters:** Use synthetic keys that do not trip secret scanners
- **ingest:** Cover idempotency, versions, quarantine and audit
- **ingest:** Add size, zip and XML hardening tests
- **ingest:** Assert vec index cleanup after update and delete
- **retrieval:** Cover fusion, filters, rerank and enforcement
- **access:** Add retrieval access-control property tests
- **cli:** Cover search, index and models commands
- **graph:** Cover node factories, budget and finalisation
- **graph:** Add scripted graph harness
- **graph:** Add scripted scenarios and termination property
- **graph:** Assert follow-up history is passed redacted
- **llm:** Cover heuristic tasks and factory selection
- **security:** Add obedient-model injection layer tests
- **leak:** Add heuristic pipeline, access and determinism tests
- **cli:** Cover the terminal milestone commands and generated docs
- **eval:** Assert every retrieval aggregate on the hand-built run
- **experiments:** Guard the committed report against drift
- **api:** Add REST, auth, security and MCP mount suites
- **api:** Assert the ingestion audit event
- **ui:** Add Playwright login harness with theme and axe checks
- **ui:** Add document fixtures and MSW handlers
- **ui:** Cover playground streaming, citations and states
- **ui:** Cover documents list, upload, drawer and viewer
- **ui:** Add playground and documentos end-to-end specs
- **ui:** Cover documentos at 1280 and 1440 viewports
- **ui:** Add fixtures and handlers for operations screens
- **ui:** Cover experimentos and evaluacion states
- **ui:** Add e2e specs for operations screens and API-created run
- **ui:** Add shared e2e fixture, projects and a11y/keyboard specs
- **ui:** Add state, error and ajustes end-to-end specs
- **ui:** Add visual regression and screenshot/GIF capture
- **model:** Add real-model smoke tests
- **graph:** Pin scripted scenarios to hybrid retrieval
- **ui:** Refresh visual baselines after the default change
- **docs:** Verify the third-party inventory against uv.lock
- **install:** Add installer tests and frozen smoke script
- **install:** Run POSIX installer tests on Linux only
- **ci:** Add workflow and compose validation tests


### CI

- Add lint, test matrix and security workflow
- Complete CI with eval gate, ui, e2e, docker and binary smoke
- Add release workflow with installer smoke and gh release


### Build

- **pyinstaller:** Add onedir spec, entry point and bundle script


### Maintenance

- Scaffold project with uv, ruff, mypy and pytest
- **arch:** Add import-linter contracts and architecture test
- **rerank:** Split pinned checksums to satisfy secret scanners
- **eval:** Add tau_rel tuning script
- **ui:** Scaffold Vite React TypeScript project with pinned dependencies
- **eval:** Add Ollama docker helper scripts
- **eval:** Refresh the fake baseline after judge wiring
- **eval:** Refresh fake baselines after the default change

[0.1.0]: https://github.com/Eduardo12Pacheco/rag-clinica-evaluado/releases
