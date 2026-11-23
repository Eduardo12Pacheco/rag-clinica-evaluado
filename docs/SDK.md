# SDK de `clinic_rag`

El SDK es la interfaz estable del asistente RAG de Clínica Dental Ceibo. Los
ejemplos usan únicamente el paquete público; los adaptadores y el grafo interno
son detalles de implementación.

## Instalación local

```bash
uv sync --all-extras --group dev
uv run clinic-rag --fake seed
```

## Superficie pública

`clinic_rag.__all__` está fijado por
`tests/contract/test_public_api_snapshot.py` (nombres y firmas):

| Símbolo | Firma / contenido |
|---|---|
| `ClinicRag` | `from_settings(settings: Settings \| None = None) -> ClinicRag`; `ask`, `stream`, `search`, `ingest_path`, `list_documents`, `close`, context manager |
| `Settings` | Modelo `pydantic-settings` con prefijo `CLINIC_`; ver [CONFIGURATION.md](CONFIGURATION.md) |
| `Role` | `StrEnum`: `patient`, `operator` |
| `Classification` | `StrEnum`: `public`, `internal` |
| `AnswerStatus` | `answered`, `abstained`, `out_of_domain`, `blocked_medical`, `blocked_emergency`, `blocked_injection`, `error` |
| `Answer` | `run_id`, `question`, `role`, `status`, `text`, `citations`, `partial`, `leak_blocked`, `sub_queries`, `context`, `retrieved`, `grades`, `guard`, `groundedness`, `usage`, `latency_ms`, `trace_id`, `prompt_version`, `model` |
| `Citation` | `n`, `chunk_id`, `doc_id`, `doc_title`, `heading_path`, `quote` |
| `RetrievedChunk` | `chunk_id`, `doc_id`, `doc_title`, `version`, `ordinal`, `heading_path`, `text`, `index_text`, `start`, `end`, `page`, `classification`, `risk_flags`, `scores`, `rank`, `source_query` |
| `DocumentSummary` | `id`, `title`, `classification`, `status`, `source_type`, `version`, `n_chunks`, `content_hash`, `updated_at` |
| `IngestReport` | `added`, `updated`, `unchanged`, `deleted`, `quarantined`, `failed`, `warnings` |
| `RagEvent` | `type`, `data` |
| `__version__` | `"0.1.0"` |

## Construcción

```python
from clinic_rag import ClinicRag, Settings

with ClinicRag.from_settings(Settings(fake=True)) as rag:
    ...
```

`from_settings` construye el motor SQLite, ejecuta migraciones, crea los
índices FTS5/vectoriales y compila el grafo. Es un context manager: `close()`
libera el motor y el checkpointer. `Settings` admite todos los campos del
producto (`home`, `fake`, modelos, recuperación, límites, puerto, etc.) y el
prefijo de entorno `CLINIC_`. `CLINIC_FAKE=true` fuerza modelos deterministas y
no requiere red ni GPU.

## Preguntar

```python
answer = rag.ask("¿Cuánto cuesta la limpieza dental?")
print(answer.status.value)  # answered
print(answer.text)  # incluye citas [n]
for citation in answer.citations:
    print(citation.n, citation.doc_id, citation.chunk_id)
```

```python
ask(
    question: str,
    *,
    role: Role = Role.PATIENT,
    conversation_id: str | None = None,
    options: RunOptions | None = None,
) -> Answer
```

`RunOptions(k=5, mode=RetrievalMode.HYBRID, rerank=None, judge=JudgeKind.DETERMINISTIC, context_k=5, include_flagged=False)`
ajusta una corrida. El rol está ligado a la llamada y nunca a la pregunta:
`Role.PATIENT` solo ve documentos públicos y `Role.OPERATOR` ve también el
protocolo interno. Las respuestas bloqueadas por política usan `status` y las
frases fijas descritas en [POLICY.md](POLICY.md).

## Streaming

```python
for event in rag.stream("¿Cuál es el horario de atención?"):
    print(event.type, event.data)
```

Tipos de evento: `run_started`, `guard`, `node_finished`,
`retrieval`, `grades`, `context`, `answer` y `done`. El último evento `answer`
lleva el mismo `Answer` que devuelve `ask()`.

## Búsqueda

```python
chunks = rag.search("limpieza dental", role=Role.PATIENT, k=5, mode="hybrid")
```

```python
search(
    query: str,
    *,
    role: Role = Role.PATIENT,
    k: int = 5,
    mode: RetrievalMode | str = RetrievalMode.HYBRID,
    rerank: bool | None = None,
) -> list[RetrievedChunk]
```

Cada resultado lleva `scores` (`bm25_rank/score`, `vector_rank/distance`, `rrf`,
`rerank`) y su clasificación. La búsqueda aplica el clearance del rol dentro de
los índices y lo re-verifica después de la fusión.

## Ingesta y documentos

```python
report = rag.ingest_path("mi-documento.md", classification="public")
documents = rag.list_documents(Role.PATIENT)
```

```python
ingest_path(
    path: str | Path,
    *,
    classification: str | Classification | None = None,
    allow_flagged: bool = False,
) -> IngestReport
list_documents(role: Role = Role.PATIENT) -> list[DocumentSummary]
```

La ingesta es idempotente por hash de contenido: repetir el mismo archivo no
crea versiones ni vuelve a embeber. `classification` se puede omitir en Markdown
(se lee del front matter) y es obligatoria para los demás formatos o su sidecar
`<nombre>.meta.yaml`. Los documentos con inyección detectada quedan en cuarentena
salvo `allow_flagged=True`; la ingesta rechaza `classification: clinical`.

## Integración con LangChain

```python
from clinic_rag.integrations.langchain import ClinicRetriever

retriever = ClinicRetriever(rag=rag, role=Role.PATIENT, k=5)
documents = retriever.invoke("¿Cuánto cuesta la limpieza dental?")
```

`ClinicRetriever` es un `BaseRetriever` que devuelve `Document`s con metadatos
`chunk_id`, `doc_id`, `title`, `heading_path`, `classification` y `score`. El rol
se fija al construir el retriever; ninguna consulta puede elevarlo.

## Eventos, trazas y auditoría

Cada corrida escribe una traza local con nodos, duraciones, llamadas al modelo y
decisiones de guarda, y añade eventos a la cadena de auditoría. El SDK no expone
adaptadores de almacenamiento: para consultar trazas o auditoría use la CLI
(`clinic-rag audit`), la API (`/api/v1/traces`, `/api/v1/audit`) o la UI.

## Ejemplos ejecutables

`examples/01_sdk_ask.py`, `examples/02_langchain_retriever.py` y
`examples/03_mcp_client.py` corren con `uv run python examples/<archivo>` contra
el perfil fake (cada uno crea su propio directorio temporal). La suite
`tests/integration/test_examples.py` verifica que usan solo la API pública y
salen con código 0.

## Límites conocidos

- El perfil fake es determinista y sirve para CI; las cifras de calidad reales
  se miden con Ollama y se documentan en [EVAL.md](EVAL.md).
- Sin datos clínicos P3: la ingesta rechaza `classification: clinical` y no
  existe una herramienta que los exponga.
- El SDK es local-first: SQLite, FTS5 y `sqlite-vec` en `${CLINIC_HOME}`; no hay
  servicio remoto ni multi-tenant.
- La primera ejecución sin `seed` deja el índice vacío; el asistente abstiene
  hasta que haya documentos.
