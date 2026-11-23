# Arquitectura

> Documento fundacional. Se completará con el modelo de datos, las tablas de
> puertos y las decisiones de evaluación a medida que avancen las tareas.

El proyecto sigue arquitectura hexagonal con tres capas y una regla de
dependencia estricta: `adapters → application → domain`. La capa `domain` es
pura (sin I/O); `application` define puertos y casos de uso; `adapters`
implementa LLM, embeddings, almacenamiento, API, CLI y MCP.

## Vista de componentes

```mermaid
flowchart LR
  subgraph Interfaces
    SDK[SDK ClinicRag]
    CLI[CLI clinic-rag]
    API[REST + SSE]
    UI[Web UI]
    MCP[MCP server]
  end
  subgraph Application
    F[Facade] --> G[LangGraph agentic RAG]
    F --> ING[Ingest service]
    F --> EV[Evaluation / Experiments]
    G --> RS[Retrieval service]
    ING --> RS
  end
  subgraph Domain
    AP[AccessPolicy]
    CH[Chunkers]
    RRF[RRF]
    GU[Guardrails]
    CV[Citation validator]
    MT[Metrics]
  end
  subgraph Adapters
    LLM[(Chat: Ollama / OpenAI / fake)]
    EMB[(Embeddings)]
    RR[(Reranker ONNX / fake)]
    DB[(SQLite: SQLAlchemy + FTS5 + sqlite-vec)]
    PARSE[(Parsers md/pdf/html/docx)]
  end
  SDK & CLI & API & UI & MCP --> F
  G --> GU & CV & AP
  RS --> AP & RRF
  ING --> CH
  G -.-> LLM
  RS -.-> EMB & RR & DB
  ING -.-> PARSE & DB
  EV --> MT
```

## Grafo del agente

```mermaid
flowchart LR
  START([START]) --> intake
  intake --> guard_input
  guard_input -->|hit| respond_policy
  guard_input -->|pass| classify
  classify -->|out_of_domain / medical / emergency| respond_policy
  classify -->|in domain| plan_queries
  plan_queries -. Send .-> retrieve_one
  retrieve_one --> grade
  grade -->|sufficient| build_context
  grade -->|not sufficient, round < max| requery
  requery -. Send .-> retrieve_one
  grade -->|exhausted| abstain
  build_context -->|context| generate
  build_context -->|empty| abstain
  generate --> validate_citations
  validate_citations -->|valid| finalize
  validate_citations -->|invalid, attempt < max| generate
  validate_citations -->|invalid| finalize
  finalize --> END([END])
  respond_policy --> END
  abstain --> END
```

## Capas y contratos

| Capa | Puede importar | No puede importar |
|---|---|---|
| `domain` | stdlib, pydantic, snowballstemmer | I/O, LangChain, LangGraph, SQLAlchemy, adapters |
| `application` | `domain`, LangGraph | LangChain, SQLAlchemy, httpx, FastAPI, Typer, adapters |
| `adapters` | todo | — |

Los contratos se verifican con `import-linter` (`.importlinter`) y con
`tests/architecture/test_import_contracts.py`.
