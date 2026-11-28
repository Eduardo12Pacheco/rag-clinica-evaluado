# Canales: SDK, CLI, REST, MCP y UI

Los cinco canales usan el mismo núcleo `ClinicRag`, la misma política de acceso,
la misma auditoría y las mismas trazas. Elija el que necesite; no hay lógica de
negocio duplicada fuera de `application/`.

Requisitos comunes:

```bash
uv sync --all-extras --group dev
uv run clinic-rag --fake seed
```

`--fake` fuerza chat, embeddings, juez y reranker deterministas: no requiere red
ni GPU. Para modelos reales, arranque Ollama y use `CLINIC_OLLAMA_URL` (por
ejemplo `http://127.0.0.1:11500` en el contenedor compartido de desarrollo).

## SDK

```python
from clinic_rag import ClinicRag, Role, Settings

settings = Settings(fake=True)
with ClinicRag.from_settings(settings) as rag:
    answer = rag.ask("¿Cuánto cuesta la limpieza dental?", role=Role.PATIENT)
    print(answer.status.value, answer.text)
    for citation in answer.citations:
        print(citation.n, citation.chunk_id, citation.quote)

    chunks = rag.search("limpieza dental", role=Role.PATIENT, k=5, mode="hybrid")
    print([(chunk.rank, chunk.doc_id, chunk.scores.rrf) for chunk in chunks])
```

El rol se fija en la llamada; no se puede elevar desde la pregunta. La API
completa y los eventos de `stream()` están en [SDK.md](SDK.md).

## CLI

```bash
uv run clinic-rag --fake seed
uv run clinic-rag --fake ask "¿Cuál es el horario de atención?"
uv run clinic-rag --fake search "limpieza dental" --json
uv run clinic-rag --fake chat --role patient
uv run clinic-rag --fake eval --quick
uv run clinic-rag --fake serve
```

`doctor` comprueba Python, SQLite/FTS5/`sqlite-vec`, modelos, puertos, migraciones
y cobertura de embeddings; `--offline` omite la sonda a Ollama. `--json` imprime
un único documento JSON en stdout y deja los logs en stderr.

## REST + SSE

```bash
uv run clinic-rag --fake serve --port 24000
curl -fsS http://127.0.0.1:24000/api/v1/health
curl -fsS http://127.0.0.1:24000/api/v1/ready
```

Para consultar hace falta una credencial. Con una clave de API ligada al rol:

```bash
KEY=$(uv run clinic-rag users apikey create --name demo --role patient | grep -o 'ckr_[A-Za-z0-9_-]*' | head -1)
curl -fsS -X POST http://127.0.0.1:24000/api/v1/query \
  -H "Authorization: Bearer $KEY" \
  -H "Content-Type: application/json" \
  -d '{"question": "¿Cuánto cuesta la limpieza dental?"}'
```

Streaming SSE con `curl -N`:

```bash
curl -NsS -X POST http://127.0.0.1:24000/api/v1/query/stream \
  -H "Authorization: Bearer $KEY" \
  -H "Content-Type: application/json" \
  -d '{"question": "¿Cuál es el horario?"}'
```

Endpoints principales: `/api/v1/query`, `/query/stream`, `/search`,
`/documents`, `/chunks/{id}`, `/auth/*`, `/audit`, `/traces`, `/eval`,
`/experiments`, `/settings`, `/models`, `/graph/mermaid`, `/health` y `/ready`.
La documentación OpenAPI está en `/api/v1/openapi.json`. El servidor escucha en
`127.0.0.1` por defecto y exige CSRF en mutaciones autenticadas por cookie.

## MCP

Por stdio (rol paciente por defecto):

```bash
uv run clinic-rag --fake mcp serve --role patient
```

Por HTTP en el puerto 24001:

```bash
uv run clinic-rag --fake mcp serve --transport http --port 24001 --role patient
```

Herramientas: `search_clinic_knowledge`, `answer_clinic_question` y
`list_documents`, con salida estructurada y anotaciones de solo lectura. El rol
se fija al arrancar; ninguna herramienta acepta un rol como argumento. Los
fragmentos listos para Claude Desktop, Claude Code, Cursor y VS Code se generan
con `clinic-rag mcp config --client <nombre>` y se documentan en [MCP.md](MCP.md).

Dentro de `clinic-rag serve`, los mounts `/mcp/patient/` y `/mcp/operator/`
exigen una clave de API con el rol correspondiente.

## UI

```bash
uv run clinic-rag --fake seed --demo-users   # imprime las contraseñas una vez
uv run clinic-rag --fake serve               # http://127.0.0.1:24000
```

La SPA incluye Login, Playground, Documentos, Experimentos, Evaluación,
Auditoría, Trazas y Ajustes. Si el checkout no tiene la UI compilada,
`clinic-rag ui build` la construye con pnpm y la deja en
`src/clinic_rag/web/static/`. En desarrollo, Vite escucha en el puerto 24020 y
proxya `/api` al 24000.

Las capturas y el GIF de `docs/assets/` se regeneran con
`pnpm --dir ui capture` o `uv run python scripts/capture_media.py`; el GIF graba
el flujo de consulta, respuesta citada y resaltado de la fuente. La suite e2e
por defecto (`pnpm --dir ui e2e`) excluye las pruebas marcadas `@capture`, de
modo que una corrida normal no reescribe archivos versionados.

## Pruebas de humo por canal

```bash
uv run clinic-rag --fake version
uv run clinic-rag --fake doctor --offline
uv run clinic-rag --fake chat --script tests/fixtures/smoke.txt
uv run clinic-rag --fake mcp serve --selftest
uv run pytest tests/integration/test_examples.py tests/integration/mcp -q
```

La suite `tests/integration/test_examples.py` ejecuta los tres ejemplos públicos
del SDK y `tests/integration/mcp/` cubre el cliente en memoria, stdio real y
HTTP real en un puerto loopback efímero.
