# Compose bundle — Clínica Dental Ceibo RAG

Este paquete levanta el producto completo con Docker Compose: la aplicación
(API REST + SSE, UI y servidores MCP), Ollama y un trabajo opcional que descarga
los modelos locales. Todos los datos son sintéticos.

> Clínica ficticia con datos sintéticos — demostración de portafolio.

## Contenido

```text
docker-compose.yml        app + Ollama + model-pull
docker-compose.gpu.yml    override opcional para NVIDIA
docker-compose.fake.yml   override de CI/demo offline (modelos fake)
Dockerfile                imagen de la app desde el wheel del release
entrypoint.sh             seed idempotente + `clinic-rag serve`
.env.example              variables admitidas
rag_clinica_evaluado-<versión>-py3-none-any.whl
```

## Inicio rápido (modelos fake, sin descargas)

```bash
docker compose -p rag-clinica-evaluado \
  -f docker-compose.yml -f docker-compose.fake.yml up -d --build
curl -fsS http://127.0.0.1:24000/api/v1/ready
# UI y API: http://127.0.0.1:24000
docker compose -p rag-clinica-evaluado \
  -f docker-compose.yml -f docker-compose.fake.yml down -v
```

El primer arranque construye la imagen, instala el wheel e ingiere la base de
conocimiento sintética. El puerto de la app es `24000` y el de Ollama `24010`,
ambos enlazados solo a `127.0.0.1`.

## Modelos locales reales (Ollama)

```bash
docker compose -p rag-clinica-evaluado -f docker-compose.yml --profile init up -d --build
# bge-m3 (~1.16 GB) y qwen2.5:7b-instruct (~4.68 GB) se descargan una sola vez
docker compose -p rag-clinica-evaluado -f docker-compose.yml logs -f model-pull
```

Con GPU NVIDIA:

```bash
docker compose -p rag-clinica-evaluado \
  -f docker-compose.yml -f docker-compose.gpu.yml --profile init up -d --build
```

La app espera a que Ollama esté sano antes de arrancar. Si los modelos aún no
están descargados, ejecute el perfil `init` y vuelva a levantar el servicio
`app`.

## Operación

- Datos: volumen `rag-clinica-evaluado-clinic-data` (SQLite, checkpoints, trazas
  y auditoría). Ollama usa `rag-clinica-evaluado-ollama-models`.
- `down` sin `-v` conserva los volúmenes; `down -v` los borra (solo para una
  prueba limpia).
- La app corre como usuario sin privilegios y escribe únicamente en `/data`.
- El paquete usa el nombre de proyecto `rag-clinica-evaluado` para no chocar con
  otros proyectos locales.
- Los endpoints de salud son `GET /api/v1/health` (proceso vivo) y
  `GET /api/v1/ready` (migraciones, índice, embeddings y modelo listos).
- El override `docker-compose.fake.yml` usa `depends_on: !reset {}` y pone
  Ollama detrás del perfil `real`; `docker compose config --services` no lista
  `ollama`, así que CI nunca descarga sus ~1.7 GB de imagen.

## Limitaciones

- La imagen instala dependencias desde PyPI al construir; no se publica una
  imagen precompilada en v0.1.0.
- Los modelos reales no se incluyen en el paquete; se descargan en el volumen de
  Ollama.
- La UI ya viene compilada dentro del wheel; no hace falta Node en el host.
