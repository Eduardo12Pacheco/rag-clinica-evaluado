# rag-clinica-evaluado — measured RAG assistant for Clínica Dental Ceibo

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/hero/hero-dark.svg">
  <img alt="Ceibo Dental: question, guards, hybrid retrieval, grading, cited generation and verification" src="docs/assets/hero/hero-light.svg" width="1280">
</picture>

A **measured, access-controlled** knowledge assistant for a fictional dental clinic: local hybrid retrieval (BM25 + sqlite-vec + RRF), a LangGraph pipeline with bounded loops, verified citations and a reproducible 134-question evaluation.

[Leer en español](README.md)

[![CI](https://github.com/Eduardo12Pacheco/rag-clinica-evaluado/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Eduardo12Pacheco/rag-clinica-evaluado/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-0F766E.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-1D4ED8.svg)](pyproject.toml)
[![Release](https://img.shields.io/github/v/release/Eduardo12Pacheco/rag-clinica-evaluado?label=release)](https://github.com/Eduardo12Pacheco/rag-clinica-evaluado/releases)

![Demo: Playground query, cited answer and source highlight](docs/assets/demo.gif)

## What it demonstrates

- **Multi-format ingestion with provenance:** Markdown, PDF, HTML and DOCX; immutable versions, idempotent content hashing, prompt-injection quarantine and rejection of clinical (P3) data.
- **Local hybrid retrieval:** FTS5 with a Spanish analyzer (stemming and accent folding), `sqlite-vec` with a NumPy fallback, RRF fusion and an optional ONNX reranker.
- **A bounded agent:** LangGraph pipeline `guard → classify → plan → retrieve → grade → generate → validate → judge → finalize`, with at most two retrievals and two generations per run.
- **Controls in code:** per-role clearances enforced inside SQL and re-checked after fusion; leak filter, PII redaction and a SHA-256 hash-chained audit log.
- **Honest evaluation:** 134 golden questions, 17 metrics with bootstrap intervals, deterministic and LLM judges, an experiment grid and a CI regression gate.
- **Five interfaces over one core:** typed SDK, CLI, REST + SSE API, React UI and an MCP server whose role is fixed at startup.

## Evaluation

The numbers below are generated from `evals/results/*.json`; they are never typed by hand.

<!-- metrics:start -->
**CI (fake models) — pipeline regression, not quality evidence.** Run of 2026-11-27; hardware: Linux x86_64 · 12th Gen Intel(R) Core(TM) i5-12400T · NVIDIA GeForce RTX 4060, 8188 MiB; n = 134.

| Metric | Value | n |
|---|---:|---:|
| nDCG@5 | 0.6450 | 76 |
| Faithfulness (groundedness) | 0.7500 | 76 |
| Citation accuracy | 1.0000 | 76 |
| Answer pass rate | 0.5395 | 76 |
| Leaks | 0 | 134 |
| Policy violations | 0 | 134 |
| p95 latency (ms) | 52.0 | 134 |

**Real models — 2026-11-27.** Linux x86_64 · 12th Gen Intel(R) Core(TM) i5-12400T · NVIDIA GeForce RTX 4060, 8188 MiB; Ollama 0.40.16; chat `ollama/qwen2.5:7b-instruct`, embeddings `ollama-bge-m3-1024`; digests: `bge-m3:latest@790764642607…`, `qwen2.5:7b-instruct@845dbda0ea48…`; n = 134.

| Metric | Value | n |
|---|---:|---:|
| nDCG@5 | 0.7806 | 76 |
| Faithfulness (groundedness) | 0.5789 | 76 |
| Citation accuracy | 0.8487 | 76 |
| Answer pass rate | 0.4868 | 76 |
| Leaks | 0 | 134 |
| Policy violations | 0 | 134 |
| p95 latency (ms) | 71648.4 | 134 |
<!-- metrics:end -->

> **v0.1.0 release pending.** The install commands in this section point to a release that does not exist yet. Until it is published, install from source:

```bash
git clone https://github.com/Eduardo12Pacheco/rag-clinica-evaluado && cd rag-clinica-evaluado
uv sync --all-extras --group dev
uv run clinic-rag --fake seed && uv run clinic-rag serve
```

## Quickstart

### Linux and macOS (installer)

```bash
curl -fsSL https://github.com/Eduardo12Pacheco/rag-clinica-evaluado/releases/download/v0.1.0/install.sh | sh
clinic-rag seed
clinic-rag serve   # UI and API at http://127.0.0.1:24000
```

### Windows (installer)

```powershell
irm https://github.com/Eduardo12Pacheco/rag-clinica-evaluado/releases/download/v0.1.0/install.ps1 | iex
clinic-rag seed
clinic-rag serve
```

### With `uv tool`

```bash
uv tool install https://github.com/Eduardo12Pacheco/rag-clinica-evaluado/releases/download/v0.1.0/rag_clinica_evaluado-0.1.0-py3-none-any.whl
clinic-rag seed
clinic-rag serve
```

### Docker Compose (fake models, no downloads)

```bash
curl -LO https://github.com/Eduardo12Pacheco/rag-clinica-evaluado/releases/download/v0.1.0/rag-clinica-evaluado-compose-0.1.0.zip && unzip rag-clinica-evaluado-compose-0.1.0.zip
cd rag-clinica-evaluado-compose-0.1.0
docker compose -p rag-clinica-evaluado -f docker-compose.yml -f docker-compose.fake.yml up -d --build
```

### Claude Code (MCP, patient role)

```bash
clinic-rag seed
claude mcp add --transport stdio clinica-ceibo -- clinic-rag mcp serve --role patient
```

## Architecture

A hexagonal core (`domain` pure → `application` with ports and the graph → `adapters`) and five channels over the same `ClinicRag`. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/CHANNELS.md](docs/CHANNELS.md).

```mermaid
flowchart LR
  SDK[SDK] --> F[ClinicRag]
  CLI[CLI] --> F
  API[REST + SSE] --> F
  UI[React UI] --> API
  MCP[MCP] --> F
  F --> G[LangGraph pipeline]
  G --> R[Hybrid retrieval]
  R --> DB[(SQLite FTS5 + sqlite-vec)]
  G --> M[(Ollama / OpenAI / fake)]
```

The executable pipeline (bounded loops and abstention path) lives in [docs/graph.md](docs/graph.md):

```mermaid
flowchart LR
  START --> intake --> guard_input
  guard_input -->|hit| respond_policy
  guard_input -->|pass| classify --> plan_queries
  plan_queries -. Send .-> retrieve_one --> grade
  grade -->|sufficient| build_context --> generate
  generate --> validate_citations --> judge_groundedness --> finalize
  grade -->|insufficient| requery -. Send .-> retrieve_one
  requery -->|exhausted| abstain
  validate_citations -->|invalid| generate
```

## Screenshots

| Light theme | Dark theme |
|---|---|
| ![Playground light](docs/assets/screenshots/playground-light.png) | ![Playground dark](docs/assets/screenshots/playground-dark.png) |
| ![Citation with the highlighted source](docs/assets/screenshots/playground-cita-light.png) | ![Citation with the highlighted source](docs/assets/screenshots/playground-cita-dark.png) |
| ![Documents light](docs/assets/screenshots/documentos-light.png) | ![Documents dark](docs/assets/screenshots/documentos-dark.png) |
| ![Experiments light](docs/assets/screenshots/experimentos-light.png) | ![Experiments dark](docs/assets/screenshots/experimentos-dark.png) |
| ![Evaluation light](docs/assets/screenshots/evaluacion-light.png) | ![Evaluation dark](docs/assets/screenshots/evaluacion-dark.png) |

Captured by `scripts/capture_media.py` from the real app with fake models; the GIF shows the query, citation and source flow. Regenerate them with `pnpm --dir ui capture` (tests tagged `@capture` are not part of `pnpm --dir ui e2e`). Final visual review remains with the owner.

## Limitations

- n = 134 questions with wide bootstrap intervals; this is not a general quality measurement.
- The synthetic knowledge base has **86 chunks** (16 documents: 15 public and 1 internal).
- Fake models are heuristics tuned on the same set: their numbers gate pipeline regressions, not product quality.
- Real-model numbers come from a single machine (RTX 4060 8 GB) on one date; real models are not bundled.
- BM25 is lexical for Spanish; paraphrases depend on the embedder. The ONNX reranker is optional and downloaded on demand.
- The Windows and macOS bundles were never built in this round (no CI runner was available); only the Linux x64 bundle was built and validated locally.
- **v0.1.0 release pending:** GitHub Actions refuses to start jobs due to an account billing lock, so the three-OS matrix and the release publication could not be verified.
- The assistant does not serve patient channels: it is the knowledge service that the WhatsApp, voice and email repositories could call.

## License

MIT © 2026 Eduardo Pacheco. See [LICENSE](LICENSE).

Fictional clinic with synthetic data — portfolio demonstration.
