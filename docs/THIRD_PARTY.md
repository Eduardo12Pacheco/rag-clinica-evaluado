# Terceros

Inventario de las dependencias de ejecución, recursos y modelos de terceros que
se distribuyen con `rag-clinica-evaluado`. Todas las cifras de versión salen de
`uv.lock` y `ui/pnpm-lock.yaml`; las licencias se leen de los metadatos de cada
distribución instalada (PEP 639 `License-Expression`, campo `License` o
clasificadores). Los paquetes que solo aplican a otro sistema operativo
(`colorama`, `pywin32`, `tzdata`, `httpx2-jsfetch`) tienen la licencia fijada a
mano en `scripts/check_third_party.py`.

Verificación: `uv run python scripts/check_third_party.py` (falla si falta un
paquete de ejecución del lockfile, si la versión no coincide o si aparece una
licencia GPL/AGPL/LGPL; PyInstaller es la única excepción documentada porque es
una herramienta de compilación, no forma parte del runtime distribuido).

## Dependencias de ejecución (Python)

Paquetes del cierre de dependencias de ejecución del proyecto (incluidos los
extras `openai` y `rerank`), desde `uv.lock`, excluyendo los grupos `dev` y
`build`.

| Componente | Versión | Licencia | URL |
|---|---|---|---|
| `aiosqlite` | 0.22.1 | MIT | https://pypi.org/project/aiosqlite/ |
| `alembic` | 1.20.1 | MIT | https://pypi.org/project/alembic/ |
| `annotated-doc` | 0.0.7 | MIT | https://pypi.org/project/annotated-doc/ |
| `annotated-types` | 0.8.0 | MIT | https://pypi.org/project/annotated-types/ |
| `anyio` | 4.16.0 | MIT | https://pypi.org/project/anyio/ |
| `argon2-cffi` | 25.1.0 | MIT | https://pypi.org/project/argon2-cffi/ |
| `argon2-cffi-bindings` | 26.2.0 | MIT | https://pypi.org/project/argon2-cffi-bindings/ |
| `attrs` | 26.1.0 | MIT | https://pypi.org/project/attrs/ |
| `beautifulsoup4` | 4.15.0 | MIT License | https://pypi.org/project/beautifulsoup4/ |
| `certifi` | 2026.11.20 | MPL-2.0 | https://pypi.org/project/certifi/ |
| `cffi` | 2.1.1 | MIT-0 | https://pypi.org/project/cffi/ |
| `charset-normalizer` | 3.5.2 | MIT | https://pypi.org/project/charset-normalizer/ |
| `click` | 8.5.1 | BSD-3-Clause | https://pypi.org/project/click/ |
| `colorama` | 0.4.6 | BSD-3-Clause | https://pypi.org/project/colorama/ |
| `defusedxml` | 0.7.1 | PSFL | https://pypi.org/project/defusedxml/ |
| `distro` | 1.9.0 | Apache License, Version 2.0 | https://pypi.org/project/distro/ |
| `fastapi` | 0.165.0 | MIT | https://pypi.org/project/fastapi/ |
| `filelock` | 4.3.0 | MIT | https://pypi.org/project/filelock/ |
| `flatbuffers` | 25.12.19 | Apache 2.0 | https://pypi.org/project/flatbuffers/ |
| `fsspec` | 2026.9.0 | BSD-3-Clause | https://pypi.org/project/fsspec/ |
| `h11` | 0.16.0 | MIT | https://pypi.org/project/h11/ |
| `hf-xet` | 1.8.0 | Apache-2.0 | https://pypi.org/project/hf-xet/ |
| `httpcore` | 1.0.9 | BSD-3-Clause | https://pypi.org/project/httpcore/ |
| `httpcore2` | 2.16.2 | BSD-3-Clause | https://pypi.org/project/httpcore2/ |
| `httpx` | 0.28.1 | BSD-3-Clause | https://pypi.org/project/httpx/ |
| `httpx2` | 2.16.2 | BSD-3-Clause | https://pypi.org/project/httpx2/ |
| `httpx2-jsfetch` | 1.0 | BSD-3-Clause | https://pypi.org/project/httpx2-jsfetch/ |
| `huggingface-hub` | 2.4.0 | Apache-2.0 | https://pypi.org/project/huggingface-hub/ |
| `idna` | 3.20 | BSD-3-Clause | https://pypi.org/project/idna/ |
| `jiter` | 0.19.0 | MIT | https://pypi.org/project/jiter/ |
| `jsonpatch` | 1.48 | BSD-3-Clause | https://pypi.org/project/jsonpatch/ |
| `jsonpointer` | 3.12 | BSD-3-Clause | https://pypi.org/project/jsonpointer/ |
| `jsonschema` | 4.26.0 | MIT | https://pypi.org/project/jsonschema/ |
| `jsonschema-specifications` | 2025.9.1 | MIT | https://pypi.org/project/jsonschema-specifications/ |
| `langchain-core` | 1.8.4 | MIT | https://pypi.org/project/langchain-core/ |
| `langchain-ollama` | 1.1.0 | MIT | https://pypi.org/project/langchain-ollama/ |
| `langchain-openai` | 1.8.5 | MIT | https://pypi.org/project/langchain-openai/ |
| `langchain-protocol` | 0.0.22 | MIT | https://pypi.org/project/langchain-protocol/ |
| `langgraph` | 1.2.24 | MIT | https://pypi.org/project/langgraph/ |
| `langgraph-checkpoint` | 4.3.2 | MIT | https://pypi.org/project/langgraph-checkpoint/ |
| `langgraph-checkpoint-sqlite` | 3.1.3 | MIT | https://pypi.org/project/langgraph-checkpoint-sqlite/ |
| `langgraph-prebuilt` | 1.1.3 | MIT | https://pypi.org/project/langgraph-prebuilt/ |
| `langgraph-sdk` | 0.4.14 | MIT | https://pypi.org/project/langgraph-sdk/ |
| `langsmith` | 0.16.0 | MIT | https://pypi.org/project/langsmith/ |
| `mako` | 1.4.3 | MIT | https://pypi.org/project/mako/ |
| `markdown-it-py` | 4.3.0 | MIT | https://pypi.org/project/markdown-it-py/ |
| `markupsafe` | 3.0.4 | BSD-3-Clause | https://pypi.org/project/markupsafe/ |
| `mcp` | 2.3.0 | MIT | https://pypi.org/project/mcp/ |
| `mcp-types` | 2.3.0 | MIT | https://pypi.org/project/mcp-types/ |
| `mdurl` | 0.1.2 | MIT | https://pypi.org/project/mdurl/ |
| `numpy` | 2.5.5 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | https://pypi.org/project/numpy/ |
| `ollama` | 0.6.3 | MIT | https://pypi.org/project/ollama/ |
| `onnxruntime` | 1.32.0 | MIT License | https://pypi.org/project/onnxruntime/ |
| `openai` | 3.57.0 | Apache-2.0 | https://pypi.org/project/openai/ |
| `opentelemetry-api` | 1.45.2 | Apache-2.0 | https://pypi.org/project/opentelemetry-api/ |
| `orjson` | 3.13.0 | MPL-2.0 AND (Apache-2.0 OR MIT) | https://pypi.org/project/orjson/ |
| `ormsgpack` | 1.13.1 | Apache-2.0 OR MIT | https://pypi.org/project/ormsgpack/ |
| `packaging` | 26.3 | Apache-2.0 OR BSD-2-Clause | https://pypi.org/project/packaging/ |
| `platformdirs` | 4.14.8 | MIT | https://pypi.org/project/platformdirs/ |
| `protobuf` | 7.36.2 | 3-Clause BSD License | https://pypi.org/project/protobuf/ |
| `pycparser` | 3.12 | BSD-3-Clause | https://pypi.org/project/pycparser/ |
| `pydantic` | 2.14.4 | MIT | https://pypi.org/project/pydantic/ |
| `pydantic-core` | 2.50.5 | MIT | https://pypi.org/project/pydantic-core/ |
| `pydantic-settings` | 2.16.3 | MIT | https://pypi.org/project/pydantic-settings/ |
| `pygments` | 2.21.0 | BSD-2-Clause | https://pypi.org/project/pygments/ |
| `pyjwt` | 2.15.1 | MIT | https://pypi.org/project/pyjwt/ |
| `pypdf` | 7.1.1 | BSD-3-Clause | https://pypi.org/project/pypdf/ |
| `python-dotenv` | 1.2.4 | BSD-3-Clause | https://pypi.org/project/python-dotenv/ |
| `python-multipart` | 0.0.34 | Apache-2.0 | https://pypi.org/project/python-multipart/ |
| `pywin32` | 312 | PSF-2.0 | https://pypi.org/project/pywin32/ |
| `pyyaml` | 6.0.4 | MIT | https://pypi.org/project/pyyaml/ |
| `referencing` | 0.37.0 | MIT | https://pypi.org/project/referencing/ |
| `regex` | 2026.11.19 | Apache-2.0 AND CNRI-Python | https://pypi.org/project/regex/ |
| `requests` | 2.34.2 | Apache-2.0 | https://pypi.org/project/requests/ |
| `requests-toolbelt` | 1.0.0 | Apache 2.0 | https://pypi.org/project/requests-toolbelt/ |
| `rich` | 15.0.0 | MIT | https://pypi.org/project/rich/ |
| `rpds-py` | 2026.9.1 | MIT | https://pypi.org/project/rpds-py/ |
| `shellingham` | 1.5.4 | ISC License | https://pypi.org/project/shellingham/ |
| `sniffio` | 1.3.1 | MIT OR Apache-2.0 | https://pypi.org/project/sniffio/ |
| `snowballstemmer` | 3.1.1 | BSD-3-Clause | https://pypi.org/project/snowballstemmer/ |
| `soupsieve` | 4.1.3 | MIT | https://pypi.org/project/soupsieve/ |
| `sqlalchemy` | 2.1.9 | MIT | https://pypi.org/project/sqlalchemy/ |
| `sqlite-vec` | 0.1.9 | MIT License, Apache License, Version 2.0 | https://pypi.org/project/sqlite-vec/ |
| `sse-starlette` | 3.7.1 | BSD-3-Clause | https://pypi.org/project/sse-starlette/ |
| `starlette` | 1.10.0 | BSD-3-Clause | https://pypi.org/project/starlette/ |
| `structlog` | 26.1.0 | MIT OR Apache-2.0 | https://pypi.org/project/structlog/ |
| `tenacity` | 9.2.1 | Apache-2.0 | https://pypi.org/project/tenacity/ |
| `tiktoken` | 0.14.0 | MIT License | https://pypi.org/project/tiktoken/ |
| `tokenizers` | 0.23.3 | Apache-2.0 | https://pypi.org/project/tokenizers/ |
| `tqdm` | 4.70.1 | MPL-2.0 AND MIT | https://pypi.org/project/tqdm/ |
| `truststore` | 0.10.5 | MIT | https://pypi.org/project/truststore/ |
| `typer` | 0.29.2 | MIT | https://pypi.org/project/typer/ |
| `typing-extensions` | 4.16.0 | PSF-2.0 | https://pypi.org/project/typing-extensions/ |
| `typing-inspection` | 0.4.5 | MIT | https://pypi.org/project/typing-inspection/ |
| `tzdata` | 2026.6 | Apache-2.0 | https://pypi.org/project/tzdata/ |
| `urllib3` | 2.8.0 | MIT | https://pypi.org/project/urllib3/ |
| `uuid-utils` | 0.19.0 | BSD-3-Clause | https://pypi.org/project/uuid-utils/ |
| `uvicorn` | 0.54.0 | BSD-3-Clause | https://pypi.org/project/uvicorn/ |
| `websockets` | 17.4 | BSD-3-Clause | https://pypi.org/project/websockets/ |
| `xxhash` | 4.1.0 | BSD-2-Clause | https://pypi.org/project/xxhash/ |
| `zstandard` | 0.25.0 | BSD-3-Clause | https://pypi.org/project/zstandard/ |

## Dependencias de ejecución de la UI

Paquetes de `ui/package.json` (dependencies) empaquetados en el bundle de la SPA.

| Componente | Versión | Licencia | URL |
|---|---|---|---|
| `react` | 19.3.1 | MIT | https://www.npmjs.com/package/react |
| `react-dom` | 19.3.1 | MIT | https://www.npmjs.com/package/react-dom |
| `react-is` | 19.3.1 | MIT | https://www.npmjs.com/package/react-is |
| `react-router` | 8.5.2 | MIT | https://www.npmjs.com/package/react-router |
| `@tanstack/react-query` | 5.108.3 | MIT | https://www.npmjs.com/package/@tanstack/react-query |
| `recharts` | 3.11.0 | MIT | https://www.npmjs.com/package/recharts |
| `lucide-react` | 1.77.0 | ISC | https://www.npmjs.com/package/lucide-react |
| `clsx` | 2.1.1 | MIT | https://www.npmjs.com/package/clsx |
| `class-variance-authority` | 0.7.1 | Apache-2.0 | https://www.npmjs.com/package/class-variance-authority |
| `cmdk` | 1.1.1 | MIT | https://www.npmjs.com/package/cmdk |
| `@radix-ui/react-dialog` | 1.3.1 | MIT | https://www.npmjs.com/package/@radix-ui/react-dialog |
| `@radix-ui/react-dropdown-menu` | 2.2.1 | MIT | https://www.npmjs.com/package/@radix-ui/react-dropdown-menu |
| `@radix-ui/react-scroll-area` | 1.4.0 | MIT | https://www.npmjs.com/package/@radix-ui/react-scroll-area |
| `@radix-ui/react-select` | 2.4.1 | MIT | https://www.npmjs.com/package/@radix-ui/react-select |
| `@radix-ui/react-switch` | 1.4.1 | MIT | https://www.npmjs.com/package/@radix-ui/react-switch |
| `@radix-ui/react-tabs` | 1.2.1 | MIT | https://www.npmjs.com/package/@radix-ui/react-tabs |
| `@radix-ui/react-toast` | 1.3.1 | MIT | https://www.npmjs.com/package/@radix-ui/react-toast |
| `@radix-ui/react-tooltip` | 1.4.1 | MIT | https://www.npmjs.com/package/@radix-ui/react-tooltip |
| `@fontsource-variable/inter` | 5.3.0 | OFL-1.1 | https://www.npmjs.com/package/@fontsource-variable/inter |
| `@fontsource/jetbrains-mono` | 5.3.0 | OFL-1.1 | https://www.npmjs.com/package/@fontsource/jetbrains-mono |

## Tipografías

| Componente | Versión | Licencia | Origen |
|---|---|---|---|
| Inter Variable | 5.3.0 | OFL-1.1 | https://github.com/rsms/inter |
| JetBrains Mono | 5.3.0 | OFL-1.1 | https://github.com/JetBrains/JetBrainsMono |

Las tipografías se sirven desde los paquetes `@fontsource` incluidos en el
build de la UI; no se descargan desde una CDN en tiempo de ejecución.

## Modelos y archivos descargados

Ninguno de estos archivos se versiona en el repositorio ni se incluye en el
wheel o en los bundles: se descargan bajo demanda y se verifican con SHA-256.

| Componente | Versión / revisión | Licencia | URL | SHA-256 |
|---|---|---|---|---|
| Ollama `bge-m3` | `latest` (1.16 GB) | MIT | https://registry.ollama.ai/v2/library/bge-m3/manifests/latest | `7907646426070047a77226ac3e684fbbe8410524f7b4a74d02837e43f2146bab` |
| Ollama `qwen2.5:7b-instruct` | `7b-instruct` (4.68 GB) | Apache-2.0 | https://registry.ollama.ai/v2/library/qwen2.5/manifests/7b-instruct | `845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e` |
| Reranker `tokenizer.json` | revisión `1427fd652930e4ba29e8149678df786c240d8825` | Apache-2.0 | https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1 | `62c24cdc13d4c9952d63718d6c9fa4c287974249e16b7ade6d5a85e7bbb75626` |
| Reranker `onnx/model_quint8_avx2.onnx` | misma revisión (118,620,016 B) | Apache-2.0 | https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1 | `6c2513767fb63d008a4377bef7a7a3555433d9436342bb53e35a3a72ffc52d4b` |
| Reranker `onnx/model_qint8_arm64.onnx` | misma revisión (118,620,017 B) | Apache-2.0 | https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1 | `1825907d6c1a9001ff78124780bbde20a614a8c3df3b63409cf3c72c6fe5c8b4` |

## Herramientas de compilación (no distribuidas)

| Componente | Versión | Licencia | Uso |
|---|---|---|---|
| PyInstaller | 6.22.3 | GPL-2.0-or-later con bootloader exception | Generación de bundles onedir; no se distribuye |
| pyinstaller-hooks-contrib | 2026.10 | Apache-2.0 | Hooks de empaquetado |
| setuptools | 84.2.1 | MIT | Build tooling |

## Notas

- `sqlite-vec` 0.1.9 se distribuye con licencia dual MIT/Apache-2.0; el wheel
  incluye `vec0.so`, `vec0.dll` o `vec0.dylib` según la plataforma.
- La lista de paquetes de UI es la de `dependencies`; las herramientas `dev`
  (`typescript`, `vitest`, `@playwright/test`, ESLint, `msw`, `@axe-core/playwright`
  con MPL-2.0, etc.) no se incluyen en el bundle.
- `hypothesis` (MPL-2.0) y `@axe-core/playwright` (MPL-2.0) son dependencias de
  desarrollo/pruebas y no se distribuyen.
