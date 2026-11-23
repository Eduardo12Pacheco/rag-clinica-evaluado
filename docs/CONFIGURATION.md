# Configuración

Documento generado por `clinic-rag config docs --write docs/CONFIGURATION.md`.
No lo edite a mano: el test de deriva falla si el modelo y el documento difieren.

Todas las variables usan el prefijo `CLINIC_` y se leen del entorno. Nunca se lee
un archivo `.env`. La precedencia es **entorno > override guardado en la base de
datos (solo las claves marcadas) > valor por defecto**.

| Variable | Tipo | Por defecto | Descripción | Precedencia |
|---|---|---|---|---|
| `CLINIC_HOME` | `Path \| None` | — | Data directory (CLINIC_HOME); defaults to the platform user data dir. | entorno > defecto |
| `CLINIC_FAKE` | `bool` | false | Force deterministic fake chat, embedding, judge and reranker models. | entorno > defecto |
| `CLINIC_LOG_LEVEL` | `str` | `INFO` | Structured logging level. | entorno > defecto |
| `CLINIC_LOG_FORMAT` | `Literal['auto', 'json', 'pretty']` | `auto` | Log format: auto (JSON off-TTY), json or pretty. | entorno > defecto |
| `CLINIC_CHAT_PROVIDER` | `Literal['ollama', 'openai', 'fake']` | `ollama` | Chat model provider. | entorno > base de datos > defecto |
| `CLINIC_CHAT_MODEL` | `str` | `qwen2.5:7b-instruct` | Chat model tag. | entorno > base de datos > defecto |
| `CLINIC_EMBEDDING_PROVIDER` | `Literal['ollama', 'openai', 'fake']` | `ollama` | Embedding model provider. | entorno > base de datos > defecto |
| `CLINIC_EMBEDDING_MODEL` | `str` | `bge-m3` | Embedding model tag. | entorno > base de datos > defecto |
| `CLINIC_OLLAMA_URL` | `str` | `http://127.0.0.1:11434` | Base URL of the local Ollama server. | entorno > defecto |
| `CLINIC_OPENAI_CHAT_MODEL` | `str` | `gpt-4.1-mini` | OpenAI chat model used when selected. | entorno > defecto |
| `CLINIC_OPENAI_EMBEDDING_MODEL` | `str` | `text-embedding-3-small` | OpenAI embedding model used when selected. | entorno > defecto |
| `CLINIC_OPENAI_BASE_URL` | `str` | `https://api.openai.com/v1` | OpenAI-compatible API base URL. | entorno > defecto |
| `CLINIC_JUDGE` | `Literal['off', 'deterministic', 'llm']` | `deterministic` | Groundedness judge: off, deterministic or llm. | entorno > base de datos > defecto |
| `CLINIC_RERANK_PROVIDER` | `Literal['none', 'fake', 'onnx']` | `none` | Reranker: none, fake or onnx cross-encoder. | entorno > base de datos > defecto |
| `CLINIC_RERANK_TOP_N` | `int` | 20 | Candidates sent to rerank. | entorno > defecto |
| `CLINIC_RERANK_ONNX_VARIANT` | `Literal['auto', 'avx2', 'arm64']` | `auto` | ONNX reranker variant: auto, avx2 or arm64. | entorno > defecto |
| `CLINIC_CHUNKER` | `str` | `markdown_600` | Active chunker config id. | entorno > base de datos > defecto |
| `CLINIC_ANALYZER` | `Literal['fold', 'fold_stem']` | `fold_stem` | Lexical analyzer: folding with or without stemming. | entorno > base de datos > defecto |
| `CLINIC_RETRIEVAL_MODE` | `Literal['bm25', 'vector', 'hybrid']` | `vector` | Default retrieval mode. | entorno > base de datos > defecto |
| `CLINIC_K` | `int` | 5 | Default number of results. | entorno > base de datos > defecto |
| `CLINIC_FETCH_K` | `int` | 30 | Candidates fetched per index. | entorno > base de datos > defecto |
| `CLINIC_RRF_K` | `int` | 60 | Reciprocal rank fusion constant. | entorno > base de datos > defecto |
| `CLINIC_CONTEXT_K` | `int` | 5 | Chunks kept in the generation context. | entorno > base de datos > defecto |
| `CLINIC_MAX_RETRIEVAL_ROUNDS` | `int` | 2 | Bounded re-retrieval rounds. | entorno > defecto |
| `CLINIC_MAX_GENERATION_ATTEMPTS` | `int` | 2 | Bounded generation attempts. | entorno > defecto |
| `CLINIC_MAX_LLM_CALLS` | `int` | 14 | Hard cap of LLM calls per agent run. | entorno > defecto |
| `CLINIC_INCLUDE_FLAGGED` | `bool` | false | Include injection-flagged chunks in generation context. | entorno > defecto |
| `CLINIC_QUARANTINE_INJECTIONS` | `bool` | true | Quarantine documents whose chunks match injection patterns. | entorno > defecto |
| `CLINIC_HOST` | `str` | `127.0.0.1` | API bind host. | entorno > defecto |
| `CLINIC_PORT` | `int` | 24000 | API + UI port. | entorno > defecto |
| `CLINIC_MCP_PORT` | `int` | 24001 | Standalone MCP HTTP port. | entorno > defecto |
| `CLINIC_ALLOWED_HOSTS` | `str` | `` | Comma-separated Host allowlist for MCP over HTTP. | entorno > defecto |
| `CLINIC_SYNTHETIC_DATA` | `bool` | true | Accept the reserved synthetic cédula province (28). | entorno > defecto |
| `CLINIC_REQUEST_TIMEOUT_S` | `int` | 120 | Timeout for model HTTP requests, in seconds. | entorno > defecto |
| `CLINIC_UI_DIR` | `Path \| None` | — | Override directory for the built web UI. | entorno > defecto |

## Notas

- `CLINIC_FAKE=true` fuerza modelos fake deterministas (chat, embeddings, juez y
  reranker); es el perfil usado por CI y por la demo sin GPU.
- `CLINIC_HOME` define el directorio de datos (base SQLite, checkpoints, modelos
  descargados, trazas y reportes).
- Las claves de OpenAI nunca se documentan aquí: se leen de `OPENAI_API_KEY` o de
  `CLINIC_HOME/secrets/openai_api_key` (permisos 0600) y la API solo reporta
  `{configured, source}`.
