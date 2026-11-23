# Arquitectura

`clinic_rag` es un asistente RAG local-first con cinco interfaces sobre un único
núcleo. La arquitectura es hexagonal y la dirección de dependencias está
verificada por contrato, no por convención: `adapters → application → domain`.

## Capas y contratos

| Capa | Responsabilidad | Puede importar | No puede importar |
|---|---|---|---|
| `domain` | Modelos, analizador, chunkers, RRF, citas, guardas, métricas, auditoría | stdlib, `pydantic`, `snowballstemmer` | I/O, LangGraph, SQLAlchemy, FastAPI, adapters |
| `application` | Puertos, casos de uso, grafo LangGraph, evaluación y experimentos | `domain`, `langgraph` | `langchain_core`, SQLAlchemy, httpx, FastAPI, Typer, MCP, adapters |
| `adapters` | LLM, embeddings, reranker, parsers, SQLite, API, CLI, MCP, UI | todo | — |

`.importlinter` declara los contratos `layers` y `forbidden`;
`tests/architecture/test_import_contracts.py` ejecuta `lint-imports` en cada
suite. El grafo de `application/graph/` recibe un `GraphDeps` con puertos y
nunca construye adaptadores, por lo que puede probarse con modelos guionizados.

## Puertos

| Puerto | Contrato | Adaptadores |
|---|---|---|
| `ChatModelPort` | `complete_json` tipado para `classify`, `rewrite`, `grade`, `requery`, `generate`, `judge_*` | Ollama (`langchain-ollama`), OpenAI opcional, fake heurístico |
| `EmbeddingsPort` | `profile`, `embed_documents`, `embed_query`; vectores normalizados | Ollama `bge-m3`, OpenAI opcional, fake hash de 256 dimensiones |
| `RerankerPort` | `rerank(query, passages)` | `fake` léxico, ONNX `mmarco-mMiniLMv2` descargado bajo demanda |
| `JudgePort` | `judge_groundedness`, `judge_answer` | juez determinista (CI), juez LLM |
| `ParserPort` / `ParserRegistryPort` / `SidecarReaderPort` | Parseo canónico y metadatos laterales | Markdown propio, `pypdf`, BeautifulSoup, DOCX con `defusedxml` |
| `DocumentStore` | Documentos, versiones, chunks, embeddings e ítems internos | SQLAlchemy 2.x sobre SQLite |
| `LexicalIndexPort` | BM25 con filtro de clearance | FTS5 `unicode61 remove_diacritics 2` |
| `VectorIndexPort` | KNN con filtro de clearance y reconstrucción | `sqlite-vec` `vec0`, fallback NumPy |
| `ConversationStorePort` | Turnos redactados para seguimiento | SQLite |
| `AuditLogPort` | Append-only con cadena de hashes | SQLite `audit_events` |
| `TraceStorePort` | Trazas por corrida | SQLite `traces` |
| `DatasetRepository` / `ReportStore` | Datos dorados, calibración y reportes | `sample_data/`, `FileReportStore` |
| `ModelStore` | Descarga verificada del reranker | HTTP + SHA-256 fijado |
| `ClockPort` / `IdGenerator` | Reloj e identificadores inyectables | sistema, reloj congelado, IDs fake |

## Grafo del agente

Diagrama conceptual: el render exacto del grafo compilado (incluidas las aristas
dinámicas de `Send`) está en [graph.md](graph.md).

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
  validate_citations -->|valid| judge_groundedness
  judge_groundedness --> finalize
  validate_citations -->|invalid, attempt < max| generate
  validate_citations -->|invalid| finalize
  finalize --> END([END])
  respond_policy --> END
  abstain --> END
```

| Nodo | Responsabilidad | Límite |
|---|---|---|
| `intake` | Valida la pregunta (≤ 1 000 caracteres), fija rol y opciones | — |
| `guard_input` | Guardas deterministas de inyección, emergencia y consejo médico antes de cualquier LLM | primer acierto gana |
| `respond_policy` | Respuesta con la frase fija exacta del riesgo detectado | — |
| `classify` | Dominio y señales de política con una llamada estructurada | 1 llamada |
| `plan_queries` | Condensa el seguimiento y planifica hasta 3 subconsultas | ≤ 3 |
| `retrieve_one` | Recupera una subconsulta con el rol ligado; se ejecuta en paralelo con `Send` | — |
| `grade` | Califica en lote los chunks no calificados y detecta huecos | ≤ 1 llamada por ronda |
| `requery` | Reescribe las consultas sin cobertura y avanza la ronda | ≤ 2 rondas |
| `build_context` | Excluye chunks marcados y arma el contexto numerado y saneado | ≤ `context_k` |
| `generate` | Genera español (usted) con citas `[n]` | ≤ 2 intentos |
| `validate_citations` | Valida citas, cobertura léxica y números de forma determinista | — |
| `judge_groundedness` | Juez opcional; solo puede retirar respaldo | ≤ 1 llamada |
| `finalize` | Poda oraciones no soportadas, aplica el filtro de fugas y sella la respuesta | — |
| `abstain` | Devuelve la frase estándar de abstención | — |

Tope duro de 14 llamadas al modelo por corrida; al excederlo se abstiene con
`reason="budget"`. El estado es un `RagState(TypedDict)` JSON-compatible y cada
corrida usa `thread_id = run_id` en un `SqliteSaver` para reconstruir la traza.

## Modelo de datos

SQLite en modo WAL, con Alembic programático al arrancar. La migración
`0001_core` crea:

| Grupo | Tablas |
|---|---|
| Documentos | `documents`, `document_versions`, `chunks`, `chunk_embeddings`, `embedding_profiles` |
| Ingesta | `ingest_runs` |
| Operación | `audit_events`, `traces`, `conversations`, `conversation_turns` |
| Evaluación | `eval_runs`, `experiment_runs` |
| Auth y ajustes | `users`, `sessions`, `api_keys`, `settings_overrides` |
| Índices derivados | `chunks_fts` (FTS5) y `vec_<perfil>` (vec0), nunca en `Base.metadata` |

Cada chunk guarda `start_char`, `end_char`, `heading_path`, `page`,
`classification`, `clearance`, `risk_flags`, `chunker` y `content_hash`, y su ID
es `"{doc_id}:v{version}:{ordinal:04d}:{sha1(text)[:8]}"`. Las versiones son
inmutables; la reingesta idéntica es un no-op y la eliminación conserva el
historial. El texto canónico permite resaltar spans exactos en la UI.

## Recuperación

1. `AccessPolicy.max_clearance(role)` fija el máximo legible (paciente 0,
   operador 1).
2. Se piden `fetch_k = max(30, 4·k)` candidatos (×3 si hay filtros de documento
   o tipo) a BM25, a vectores o a ambos.
3. RRF con `k_rrf = 60`; empates por `chunk_id` ascendente.
4. Rerank opcional de los 20 primeros; nunca añade chunks, solo reordena.
5. Corte a `k` y re-verificación de acceso tras la fusión.

El analizador compartido por índice y consulta hace NFKC → minúsculas → tokens
`[^\W_]+` → stopwords españolas → stemming Snowball → plegado de acentos; por
eso “Limpiéza” y “limpieza” producen los mismos tokens. La búsqueda vectorial
usa `sqlite-vec` cuando la extensión carga y un fallback NumPy equivalente
cuando no; un test de paridad compara el top-5 de ambos backends.

## Control de acceso

- `Classification.PUBLIC` tiene clearance 0 y `INTERNAL` clearance 1; la ingesta
  rechaza `clinical` (P3), por lo que el corpus no contiene datos clínicos.
- El clearance se aplica **dentro** de FTS5 y vec0 (`clearance <= :max`) y se
  vuelve a comprobar después de fusión y rerank con `AccessPolicy.enforce`, que
  lanza `AccessViolation` y audita `access.denied` si algo se coló.
- `tests/property/test_access_control_retrieval.py` ejecuta ≥ 500 ejemplos
  Hypothesis sobre todas las combinaciones de modo, rerank y `k`: ninguna
  consulta de paciente —incluida una que cita el documento interno palabra por
  palabra— devuelve un chunk interno. Un índice deliberadamente roto que
  devuelve rowids internos queda neutralizado por la comprobación posterior.
- El rol se liga a la credencial o al transporte: claves de API con rol fijo,
  servidores MCP con `--role` fijo y sesiones de operador. Ningún parámetro de
  consulta puede elevar el rol.

## Evaluación

| Pieza | Ubicación | Función |
|---|---|---|
| Conjunto dorado | `sample_data/golden/golden.v1.yaml` | 134 preguntas con evidencia anclada por cita |
| Métricas | `domain/metrics.py` | recall, full recall, MRR, nDCG, precisión de contexto, fidelidad, citas, cobertura, aprobación, abstención, fugas, latencia |
| Intervalos | `application/evaluation/bootstrap.py` | bootstrap percentil 95 % con semilla fija y 1 000 remuestreos |
| Jueces | `domain/judges.py`, `adapters/llm` | determinista en CI y LLM opcional, con calibración y κ |
| Runner | `application/evaluation/runner.py` | índice efímero por corrida y el mismo grafo de producción |
| Gate | `application/evaluation/gate.py` | falla si una métrica cae > 0.005 o se rompe una invariante de seguridad |
| Experimentos | `application/experiments/` | grid chunking × analizador × recuperación × rerank × k, CIs y reporte |

Los números fake viven en `evals/results/eval.fake.json` y los reales en
`evals/results/eval.real.json`; ambos se renderizan en `docs/EVAL.md` y en el
README mediante comandos comprometidos. El *gate* de CI compara contra
`evals/baseline.fake.json`; un test con un pipeline saboteado demuestra que el
gate falla.

## Canales

| Canal | Entrada | Rol |
|---|---|---|
| SDK | `ClinicRag.ask/stream/search/ingest_path` | parámetro `role` de la llamada |
| CLI | `clinic-rag ask/search/chat/ingest/eval/...` | paciente u operador según el comando y la sesión |
| REST + SSE | `/api/v1/query`, `/query/stream`, `/search`, `/documents`, `/eval`, `/experiments` | cookie de operador o clave de API con rol fijo |
| MCP | `search_clinic_knowledge`, `answer_clinic_question`, `list_documents` | fijo al arrancar (`--role`, por defecto `patient`) |
| UI | Playground, Documentos, Experimentos, Evaluación, Auditoría, Trazas, Ajustes | sesión de operador; vista previa como paciente |

La UI se compila a `src/clinic_rag/web/static/` y la sirve el mismo proceso
FastAPI; el servidor escucha en `127.0.0.1` por defecto. La API y los servidores
MCP comparten el núcleo, la auditoría y las trazas.

## Observabilidad y determinismo

Cada corrida escribe una traza con nodos, duraciones, llamadas al modelo,
recuperación y decisiones de guarda; preguntas y respuestas se guardan
redactadas. La auditoría es append-only y encadenada
(`sha256(prev_hash + canonical_json(row))`), con verificación por CLI, API y UI.
Con modelos fake el pipeline es determinista: la misma entrada produce el mismo
`Answer` salvo `run_id`, `trace_id` y tiempos.

## Pruebas de arquitectura

- `tests/architecture/test_import_contracts.py`: `lint-imports` con 3 contratos.
- `tests/property/test_graph_termination.py`: terminación y ≤ 14 llamadas con un
  modelo guionizado arbitrario.
- `tests/property/test_access_control_retrieval.py`: la propiedad de acceso.
- `tests/property/test_determinism.py`: respuestas byte-idénticas con fake.
- `tests/unit/domain/test_audit.py`: detección de manipulación de la cadena.
