# SDK de `clinic_rag`

El SDK es la interfaz estable del asistente RAG de Clínica Dental Ceibo. Todo el
código de ejemplo usa únicamente el paquete público; los adaptadores y el grafo
interno son detalles de implementación.

## Instalación local

```bash
uv sync --all-extras --group dev
uv run clinic-rag --fake seed        # carga la base de conocimiento en CLINIC_HOME
```

## API pública

El paquete exporta exactamente estos nombres (un test fija `__all__` y las firmas):

`ClinicRag`, `Settings`, `Role`, `Classification`, `AnswerStatus`, `Answer`,
`Citation`, `RetrievedChunk`, `DocumentSummary`, `IngestReport`, `RagEvent` y
`__version__`.

### Construcción

```python
from clinic_rag import ClinicRag, Settings

with ClinicRag.from_settings(Settings(fake=True)) as rag:
    ...
```

`ClinicRag.from_settings(settings=None)` construye SQLite, migraciones, índices
FTS5 y vectoriales, los modelos configurados y el grafo compilado. El objeto es
un context manager: `close()` libera el motor y el checkpointer.

`Settings` usa el prefijo de entorno `CLINIC_` (ver `docs/CONFIGURATION.md`).
`CLINIC_FAKE=true` fuerza modelos deterministas y no requiere red ni GPU.

### Preguntar

```python
answer = rag.ask("¿Cuánto cuesta la limpieza dental?")
print(answer.status.value)  # answered
print(answer.text)  # incluye citas [1]
for citation in answer.citations:
    print(citation.n, citation.doc_id, citation.chunk_id)
```

`ask(question, *, role=Role.PATIENT, conversation_id=None, options=None)`
devuelve un `Answer` validado con `status`, `text`, `citations`, `context`,
`groundedness`, `usage` y `trace_id`. El rol está ligado a la llamada y nunca a
la pregunta: `Role.PATIENT` solo ve documentos públicos y `Role.OPERATOR` ve
también el protocolo interno.

### Streaming

```python
for event in rag.stream("¿Cuál es el horario de atención?"):
    print(event.type, event.data)
```

Los eventos son `run_started`, `guard`, `node_finished`, `retrieval`, `grades`,
`context`, `answer` y `done`.

### Búsqueda

```python
chunks = rag.search("limpieza dental", role=Role.PATIENT, k=5, mode="hybrid")
```

Devuelve `RetrievedChunk` con `scores` (BM25, vector, RRF y rerank opcional),
clasificación y procedencia.

### Ingesta y documentos

```python
report = rag.ingest_path("mi-documento.md", classification="public")
documents = rag.list_documents(Role.PATIENT)
```

La ingesta es idempotente por hash de contenido: repetir el mismo archivo no crea
versiones ni vuelve a embeber. Los documentos con inyección detectada quedan en
cuarentena salvo `allow_flagged=True`.

## Integración con LangChain

```python
from clinic_rag.integrations.langchain import ClinicRetriever

retriever = ClinicRetriever(rag=rag, role=Role.PATIENT, k=5)
documents = retriever.invoke("¿Cuánto cuesta la limpieza dental?")
```

Cada `Document` lleva `chunk_id`, `doc_id`, `title`, `heading_path`,
`classification` y `score`. El rol se fija al construir el retriever; ninguna
consulta puede elevarlo.

## Ejemplos ejecutables

`examples/01_sdk_ask.py`, `examples/02_langchain_retriever.py` y
`examples/03_mcp_client.py` (marcador hasta la tarea del servidor MCP). Los dos
primeros crean un directorio temporal propio y no tocan `CLINIC_HOME`.

## Límites conocidos

- Modelos fake deterministas para CI; las métricas de calidad reales llegan con
  la medición con Ollama (tarea T20).
- Sin datos clínicos P3: la ingesta rechaza `classification: clinical`.
- La API REST, la UI y el servidor MCP se apoyan en este mismo núcleo en tareas
  posteriores.
