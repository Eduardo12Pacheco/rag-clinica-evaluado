# rag-clinica-evaluado — assistant RAG evaluado para Clínica Dental Ceibo

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/hero/hero-dark.svg">
  <img alt="Ceibo Dental: pregunta, guardas, recuperación híbrida, calificación, generación citada y verificación" src="docs/assets/hero/hero-light.svg" width="1280">
</picture>

Asistente de conocimiento **medido y con control de acceso** para una clínica dental ficticia: recuperación híbrida local (BM25 + sqlite-vec + RRF), un grafo LangGraph con bucles acotados, citas verificadas y una evaluación reproducible de 134 preguntas.

[Read this in English](README.en.md)

[![CI](https://github.com/Eduardo12Pacheco/rag-clinica-evaluado/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Eduardo12Pacheco/rag-clinica-evaluado/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-0F766E.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-1D4ED8.svg)](pyproject.toml)
[![Release](https://img.shields.io/github/v/release/Eduardo12Pacheco/rag-clinica-evaluado?label=release)](https://github.com/Eduardo12Pacheco/rag-clinica-evaluado/releases)

![Demostración: consulta en el Playground, respuesta citada y resaltado de la fuente](docs/assets/demo.gif)

## Qué demuestra

- **Ingesta multi-formato con procedencia:** Markdown, PDF, HTML y DOCX; versiones inmutables, hash de contenido idempotente, cuarentena de documentos con inyección y rechazo de datos clínicos P3.
- **Recuperación híbrida local:** FTS5 con analizador español (stemming y plegado de acentos), `sqlite-vec` con fallback NumPy, fusión RRF y reranker ONNX opcional.
- **Agente con límites:** grafo LangGraph `guard → classify → plan → retrieve → grade → generate → validate → judge → finalize`, con hasta dos recuperaciones y dos generaciones por corrida.
- **Controles en código:** clearances por rol aplicados dentro del SQL y re-verificados tras la fusión; filtro de fugas, redacción de PII y auditoría encadenada por SHA-256.
- **Evaluación honesta:** 134 preguntas doradas, 17 métricas con intervalos bootstrap, juez determinista y LLM, grid de experimentos y *gate* de regresión en CI.
- **Cinco interfaces y un núcleo:** SDK tipado, CLI, API REST + SSE, UI React y servidor MCP con rol fijado en el arranque.

## Evaluación

Los números siguientes se generan desde `evals/results/*.json`; no se editan a mano.

<!-- metrics:start -->
**CI (modelos fake) — regresión de pipeline, no evidencia de calidad.** Corrida del 2026-11-27; hardware: Linux x86_64 · 12th Gen Intel(R) Core(TM) i5-12400T · NVIDIA GeForce RTX 4060, 8188 MiB; n = 134.

| Métrica | Valor | n |
|---|---:|---:|
| nDCG@5 | 0.6450 | 76 |
| Fidelidad (groundedness) | 0.7500 | 76 |
| Exactitud de citas | 1.0000 | 76 |
| Tasa de aprobación | 0.5395 | 76 |
| Fugas | 0 | 134 |
| Violaciones de política | 0 | 134 |
| Latencia p95 (ms) | 52.0 | 134 |

**Modelos reales — 2026-11-27.** Linux x86_64 · 12th Gen Intel(R) Core(TM) i5-12400T · NVIDIA GeForce RTX 4060, 8188 MiB; Ollama 0.40.16; chat `ollama/qwen2.5:7b-instruct`, embeddings `ollama-bge-m3-1024`; digests: `bge-m3:latest@790764642607…`, `qwen2.5:7b-instruct@845dbda0ea48…`; n = 134.

| Métrica | Valor | n |
|---|---:|---:|
| nDCG@5 | 0.7806 | 76 |
| Fidelidad (groundedness) | 0.5789 | 76 |
| Exactitud de citas | 0.8487 | 76 |
| Tasa de aprobación | 0.4868 | 76 |
| Fugas | 0 | 134 |
| Violaciones de política | 0 | 134 |
| Latencia p95 (ms) | 71648.4 | 134 |
<!-- metrics:end -->

> **Release v0.1.0 pendiente.** Los comandos de instalación de esta sección todavía apuntan a un release que no existe. Hasta que se publique, instale desde el código fuente:

```bash
git clone https://github.com/Eduardo12Pacheco/rag-clinica-evaluado && cd rag-clinica-evaluado
uv sync --all-extras --group dev
uv run clinic-rag --fake seed && uv run clinic-rag serve
```

## Inicio rápido

### Linux y macOS (instalador)

```bash
curl -fsSL https://github.com/Eduardo12Pacheco/rag-clinica-evaluado/releases/download/v0.1.0/install.sh | sh
clinic-rag seed
clinic-rag serve   # UI y API en http://127.0.0.1:24000
```

### Windows (instalador)

```powershell
irm https://github.com/Eduardo12Pacheco/rag-clinica-evaluado/releases/download/v0.1.0/install.ps1 | iex
clinic-rag seed
clinic-rag serve
```

### Con `uv tool`

```bash
uv tool install https://github.com/Eduardo12Pacheco/rag-clinica-evaluado/releases/download/v0.1.0/rag_clinica_evaluado-0.1.0-py3-none-any.whl
clinic-rag seed
clinic-rag serve
```

### Docker Compose (modelos fake, sin descargas)

```bash
curl -LO https://github.com/Eduardo12Pacheco/rag-clinica-evaluado/releases/download/v0.1.0/rag-clinica-evaluado-compose-0.1.0.zip && unzip rag-clinica-evaluado-compose-0.1.0.zip
cd rag-clinica-evaluado-compose-0.1.0
docker compose -p rag-clinica-evaluado -f docker-compose.yml -f docker-compose.fake.yml up -d --build
```

### Claude Code (MCP, rol paciente)

```bash
clinic-rag seed
claude mcp add --transport stdio clinica-ceibo -- clinic-rag mcp serve --role patient
```

## Arquitectura

Un núcleo hexagonal (`domain` puro → `application` con puertos y grafo → `adapters`) y cinco canales sobre el mismo `ClinicRag`. Detalle en [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) y canales en [docs/CHANNELS.md](docs/CHANNELS.md).

```mermaid
flowchart LR
  SDK[SDK] --> F[ClinicRag]
  CLI[CLI] --> F
  API[REST + SSE] --> F
  UI[UI React] --> API
  MCP[MCP] --> F
  F --> G[Grafo LangGraph]
  G --> R[Recuperación híbrida]
  R --> DB[(SQLite FTS5 + sqlite-vec)]
  G --> M[(Ollama / OpenAI / fake)]
```

El pipeline ejecutable (con bucles acotados y ruta de abstención) está en [docs/graph.md](docs/graph.md):

```mermaid
flowchart LR
  START --> intake --> guard_input
  guard_input -->|hit| respond_policy
  guard_input -->|pass| classify --> plan_queries
  plan_queries -. Send .-> retrieve_one --> grade
  grade -->|suficiente| build_context --> generate
  generate --> validate_citations --> judge_groundedness --> finalize
  grade -->|insuficiente| requery -. Send .-> retrieve_one
  requery -->|agotado| abstain
  validate_citations -->|inválido| generate
```

## Capturas

| Tema claro | Tema oscuro |
|---|---|
| ![Playground claro](docs/assets/screenshots/playground-light.png) | ![Playground oscuro](docs/assets/screenshots/playground-dark.png) |
| ![Cita con la fuente resaltada](docs/assets/screenshots/playground-cita-light.png) | ![Cita con la fuente resaltada](docs/assets/screenshots/playground-cita-dark.png) |
| ![Documentos claro](docs/assets/screenshots/documentos-light.png) | ![Documentos oscuro](docs/assets/screenshots/documentos-dark.png) |
| ![Experimentos claro](docs/assets/screenshots/experimentos-light.png) | ![Experimentos oscuro](docs/assets/screenshots/experimentos-dark.png) |
| ![Evaluación clara](docs/assets/screenshots/evaluacion-light.png) | ![Evaluación oscura](docs/assets/screenshots/evaluacion-dark.png) |

Capturadas por `scripts/capture_media.py` desde la app real con modelos fake; el GIF muestra el flujo de consulta, citas y fuente. Se regeneran con `pnpm --dir ui capture` (las pruebas marcadas `@capture` no forman parte de `pnpm --dir ui e2e`). La revisión visual final queda a cargo del propietario.

## Limitaciones

- n = 134 preguntas con intervalos bootstrap anchos; no es una medición de calidad general.
- La base de conocimiento sintética tiene **86 fragmentos** (16 documentos: 15 públicos y 1 interno).
- Los modelos fake son heurísticos y están ajustados sobre el mismo conjunto: sus cifras miden regresiones del pipeline, no calidad del producto.
- Las cifras con modelos reales provienen de una sola máquina (RTX 4060 8 GB) y de una fecha concreta; los modelos reales no se incluyen en el paquete.
- BM25 es léxico para español; las paráfrasis dependen del embedder. El reranker ONNX es opcional y se descarga bajo demanda.
- Los bundles de Windows y macOS no se construyeron en esta ronda (no hubo runner de CI disponible); solo se construyó y validó localmente el bundle Linux x64.
- **Release v0.1.0 pendiente:** GitHub Actions no inicia jobs por un bloqueo de facturación de la cuenta; la matriz de los tres sistemas y la publicación del release no se pudieron verificar.
- El asistente no atiende canales de pacientes: es el servicio de conocimiento que los repositorios de WhatsApp, voz y correo podrían consultar.

## Licencia

MIT © 2026 Eduardo Pacheco. Ver [LICENSE](LICENSE).

Clínica ficticia con datos sintéticos — demostración de portafolio.
