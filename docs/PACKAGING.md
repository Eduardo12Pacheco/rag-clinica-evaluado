# Empaquetado y distribución

Este repositorio se distribuye de cinco formas sobre un mismo núcleo:
SDK (`clinic_rag`), CLI (`clinic-rag`), API REST + SSE, interfaz web servida por
el mismo proceso y bundles de escritorio generados con PyInstaller. Esta guía
cubre los bundles y los instaladores (S62, S63, D37, D38).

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

## 5. Límites conocidos

- Los bundles de Windows y macOS **no** se pueden construir en el host Linux;
  los valida la matriz `binary-smoke` de CI (T22). Este repositorio no afirma
  haberlos probado localmente.
- El bundle es grande porque incluye `onnxruntime` para el reranker opcional;
  el tamaño exacto y el tiempo de arranque en frío medidos se registran en el
  Log del plan, no se estiman.
- La UI debe construirse antes del bundle; el script la construye si falta el
  `index.html`.
