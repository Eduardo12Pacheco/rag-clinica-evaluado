# Empaquetado y distribución

Este repositorio se distribuye de cinco formas sobre un mismo núcleo:
SDK (`clinic_rag`), CLI (`clinic-rag`), API REST + SSE, interfaz web servida por
el mismo proceso y bundles de escritorio generados con PyInstaller. Además se
publica un bundle de Docker Compose y los instaladores. Esta guía cubre los
bundles, los instaladores y el flujo de release (S62–S65, D37–D39).

> Clínica ficticia con datos sintéticos — demostración de portafolio.

## 1. Bundle `onedir` con PyInstaller

El spec vive en `packaging/clinic-rag.spec` y el punto de entrada en
`packaging/entry.py`. El bundle:

- incluye la UI compilada (`src/clinic_rag/web/static/`), los datos de ejemplo
  (`sample_data/`), las migraciones Alembic como archivos y los `data files` de
  `tzdata`, `jsonschema_specifications` y `langchain_core`;
- incluye `vec0.so|dll|dylib` explícitamente en el spec (además de
  `collect_dynamic_libs`, que solo busca `lib*.so`), de modo que la búsqueda
  vectorial real funciona en el ejecutable congelado (no cae al fallback de
  fuerza bruta);
- carga todas las dependencias de `clinic_rag.adapters` con
  `collect_submodules` (los adaptadores se importan de forma perezosa);
- se genera como carpeta (`COLLECT`), sin UPX, con consola.

Construcción local (Linux):

```bash
uv sync --group build
uv run clinic-rag ui build
uv run python scripts/build_bundle.py --version 0.1.0
```

El resultado queda en `dist/`:

```text
dist/clinic-rag/clinic-rag                  # ejecutable del bundle
dist/rag-clinica-evaluado-0.1.0-linux-x64.tar.gz
dist/rag-clinica-evaluado-0.1.0-linux-x64.tar.gz.sha256
dist/SHA256SUMS
```

`scripts/build_bundle.py` empaqueta de forma determinista (orden alfabético,
`mtime=0`, uid/gid 0) y rechaza `--os` distinto del host: Windows y macOS se
compilan únicamente en sus runners de CI (T22). El nombre del archivo sigue el
contrato de releases: `windows-x64.zip`, `linux-x64.tar.gz`,
`macos-arm64.tar.gz`.

## 2. Smoke test del bundle

`scripts/smoke_install.py` crea un `CLINIC_HOME` temporal, ejecuta `seed` y las
cuatro comprobaciones del ejecutable congelado:

```bash
uv run python scripts/smoke_install.py dist/clinic-rag/clinic-rag --expect-version 0.1.0
```

Comprueba `version`, `doctor --offline --json` (incluida la carga de
`sqlite-vec` y el nuevo check `frozen: true`), `chat --script
tests/fixtures/smoke.txt --fake` y `mcp serve --selftest`. Sale con código 1 si
alguna falla y con `--json` imprime un resumen consumible por CI.

Para verificar que el bundle usa de verdad la extensión:

```bash
B=dist/clinic-rag/clinic-rag
H=$(mktemp -d)
"$B" --fake --home "$H" seed
"$B" --fake --home "$H" index status --json   # backend == "sqlite-vec"
```

## 3. Instaladores

`packaging/install.sh` (Linux/macOS) y `packaging/install.ps1` (Windows)
descargan el bundle del release, lo verifican contra `SHA256SUMS`, lo extraen en
`PREFIX/<versión>`, actualizan el enlace `current` y crean un lanzador.

Linux/macOS:

```bash
sh packaging/install.sh --version 0.1.0 --yes
# ~/.local/bin/clinic-rag
```

Windows (PowerShell 5.1+):

```powershell
./packaging/install.ps1 -Version 0.1.0 -Yes
# %LOCALAPPDATA%\rag-clinica-evaluado\bin\clinic-rag.cmd
```

Opciones comunes: `--check`/`-Check` (solo requisitos), `--uninstall`/
`-Uninstall` (elimina versiones y lanzador, conserva los datos),
`--purge`/`-Purge` (elimina también el directorio de instalación) y
`--prefix DIR`/`-Prefix DIR`.

Variables de entorno para pruebas y mirrors:

- `CLINIC_INSTALL_BASE_URL`: URL base de los assets; acepta `file://` en tests.
- `CLINIC_INSTALL_VERSION`, `CLINIC_INSTALL_PREFIX`,
  `CLINIC_INSTALL_LAUNCHER_DIR`.

Las pruebas de integración crean un release falso con un archivo `SHA256SUMS`,
instalan, relanzan (idempotencia), comprueban `--check`, un archivo manipulado,
`--uninstall` y `shellcheck` (`tests/integration/test_installer_sh.py`, marker
`slow`).

## 4. Medición local (Linux x86_64, 2026-11-23)

| Métrica | Valor |
|---|---|
| Tamaño del bundle `dist/clinic-rag/` | 225 MB |
| Archivo `linux-x64.tar.gz` | 100,555,723 B |
| SHA-256 del archivo | `88e28303dae99305c169bfbb2096d75fe2f2dc8cd5883ec068a39015567aa750` |
| Arranque en frío de `version` (3 ejecuciones) | 2.06 s / 2.13 s / 2.07 s |
| Build completo (UI ya construida) | 65.2 s |

La medición se hizo sobre el host de desarrollo con `markdown_600`, 86 chunks y
el perfil de embeddings fake; el backend congelado fue `sqlite-vec` (no
`bruteforce`) y `seed` terminó en 2.5 s.

## 5. Bundle de Docker Compose

`packaging/compose/` contiene el bundle que levanta el producto completo:

| Archivo | Contenido |
|---|---|
| `docker-compose.yml` | `app` (API + UI + MCP) y `ollama` (modelos locales); `model-pull` con perfil `init` descarga `bge-m3` y `qwen2.5:7b-instruct`. |
| `docker-compose.gpu.yml` | Override opcional que reserva los dispositivos NVIDIA para Ollama. |
| `docker-compose.fake.yml` | Override de CI/demo: `CLINIC_FAKE=1`, `depends_on: !reset {}` en `app` y Ollama detrás del perfil `real`. |
| `Dockerfile` | `python:3.12-slim`, instala el wheel del release, usuario sin privilegios y `CLINIC_HOME=/data`. |
| `entrypoint.sh` | Ejecuta `clinic-rag seed` (idempotente) y luego `clinic-rag serve --host 0.0.0.0`. |

Puertos fijados por D1: `127.0.0.1:24000` para la app y `127.0.0.1:24010` para
Ollama. Los volúmenes se llaman `rag-clinica-evaluado-clinic-data` y
`rag-clinica-evaluado-ollama-models`.

```bash
# Demo/CI con modelos fake (sin descargas de modelos)
docker compose -p rag-clinica-evaluado \
  -f packaging/compose/docker-compose.yml \
  -f packaging/compose/docker-compose.fake.yml up -d --build
curl -fsS http://127.0.0.1:24000/api/v1/ready
docker compose -p rag-clinica-evaluado \
  -f packaging/compose/docker-compose.yml \
  -f packaging/compose/docker-compose.fake.yml down -v

# Modelos locales reales
docker compose -p rag-clinica-evaluado \
  -f packaging/compose/docker-compose.yml --profile init up -d --build
```

El *entrypoint* siembra antes de servir porque `/api/v1/ready` exige un índice
con fragmentos y embeddings completos. `seed` es idempotente, así que los
reinicios no duplican documentos.

El bundle `.zip` se genera desde el wheel ya construido:

```bash
uv build
uv run python scripts/make_compose_bundle.py --version 0.1.0
# dist/rag-clinica-evaluado-compose-0.1.0.zip
```

Incluye los tres compose, el `Dockerfile`, `entrypoint.sh`, `.env.example`,
`README.md` y el wheel. El zip es determinista (entradas ordenadas, fecha fija,
modo fijo) e imprime su SHA-256.

Verificación local (Linux x86_64, 2026-11-23): el stack fake arrancó en 6 s
después de crear el contenedor, `/api/v1/ready` devolvió `ready=true` con
`vector_backend=sqlite-vec`, 16 documentos y 86 fragmentos; `/` sirvió la SPA.
El zip del bundle midió 975,445 B. Los contenedores se detuvieron y eliminaron
con `down -v`; el contenedor compartido `ollama-agentes` no se tocó.

## 6. CI y flujo de release

`ci.yml` ejecuta:

| Job | Qué valida |
|---|---|
| `lint` | ruff, formato, mypy estricto, contratos de importación, lockfile y todas las comprobaciones de *drift* de documentación (grafo, configuración, OpenAPI, evaluación, experimentos, fixtures, métricas del README, hero y terceros). |
| `test` | Suite completa en Ubuntu 3.12/3.13, Windows y macOS; cobertura ≥ 85 % en Ubuntu 3.12. |
| `eval-gate` | `eval --full --gate evals/baseline.fake.json` y `experiment run --preset default --compare evals/results/experiments.fake.json`. |
| `ui` | Instalación congelada, lint, typecheck, vitest, build y `pnpm audit --prod`. |
| `e2e` | Playwright con Chromium (incluye `--with-deps` en el runner) y subida del reporte si falla. |
| `docker` | Construye UI + wheel, levanta el override fake, espera `/api/v1/ready` y hace `down -v`. |
| `security` | gitleaks, `pip-audit` y `pnpm audit --prod`. |
| `binary-smoke` | En los tres sistemas: construye el bundle, ejecuta `smoke_install.py` y sube el artefacto. |

`release.yml` se dispara con tags `v*`. `verify` comprueba que el tag coincide
con `pyproject`, `clinic_rag.__version__` y la entrada superior de
`CHANGELOG.md`. Después se construyen en paralelo el wheel/sdist, los tres
bundles y el zip de Compose; `installer-smoke` instala cada bundle con el
instalador nativo usando `CLINIC_INSTALL_BASE_URL=file://…`, ejecuta `version`,
`--check` y `--uninstall`. El job `release` (el único con `contents: write`)
reúne los artefactos, regenera `SHA256SUMS`, genera las notas con git-cliff y
publica el release con `gh release create`.

## 7. Límites conocidos

- Los bundles de Windows y macOS **no** se pueden construir en el host Linux;
  los valida la matriz `binary-smoke` de CI (T22). Este repositorio no afirma
  haberlos probado localmente.
- El bundle es grande porque incluye `onnxruntime` para el reranker opcional;
  el tamaño exacto y el tiempo de arranque en frío medidos se registran en el
  Log del plan, no se estiman.
- La UI debe construirse antes del bundle; el script la construye si falta el
  `index.html`.
- **Release v0.1.0 pendiente de verificación externa:** al cierre de esta ronda
  GitHub Actions no inició ningún job por un bloqueo de facturación de la
  cuenta; los bundles de Windows/macOS y la publicación del release no se
  pudieron verificar. Los artefactos Linux sí se construyeron y probaron
  localmente.
