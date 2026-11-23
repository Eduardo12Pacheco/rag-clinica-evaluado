# syntax=docker/dockerfile:1
# Compose app image for the fictional Clínica Dental Ceibo RAG assistant (D39).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    CLINIC_HOME=/data

WORKDIR /app

# The release pipeline builds the wheel (with the compiled SPA inside) before
# running `docker compose up`; the compose build context is the repo root.
COPY dist/*.whl /wheel/
RUN pip install --no-cache-dir /wheel/*.whl && rm -rf /wheel

RUN useradd --create-home --uid 10001 clinic \
    && mkdir -p /data \
    && chown -R clinic:clinic /data

COPY packaging/compose/entrypoint.sh /usr/local/bin/clinic-rag-entrypoint
RUN chmod 0755 /usr/local/bin/clinic-rag-entrypoint

USER clinic
EXPOSE 24000
VOLUME ["/data"]

ENTRYPOINT ["clinic-rag-entrypoint"]
