#!/bin/sh
# Container entrypoint: load the bundled synthetic knowledge base (idempotent)
# and serve the API, the SPA and the role-bound MCP mounts (D39).
set -eu

clinic-rag seed
exec clinic-rag serve --host 0.0.0.0 --port 24000
