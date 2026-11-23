#!/usr/bin/env sh
# Ollama helper for the shared development container (T20, D30).
#
# Usage: scripts/ollama-docker.sh {up|pull|status}
#   up      start the shared container (creates it on first use, never deletes it)
#   pull    pull the chat and embedding models named by STANDARDS.md
#   status  print the container state and the available models
#
# The container is shared by the round's repositories: this script never stops
# it and never removes its volume.
set -eu

CONTAINER="${CLINIC_OLLAMA_CONTAINER:-ollama-agentes}"
HOST_PORT="${CLINIC_OLLAMA_PORT:-11500}"
IMAGE="${CLINIC_OLLAMA_IMAGE:-ollama/ollama}"
VOLUME="${CLINIC_OLLAMA_VOLUME:-ollama-agentes}"
CHAT_MODEL="${CLINIC_CHAT_MODEL:-qwen2.5:7b-instruct}"
EMBEDDING_MODEL="${CLINIC_EMBEDDING_MODEL:-bge-m3}"
URL="http://127.0.0.1:${HOST_PORT}"

usage() {
    sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'
    exit 2
}

running() {
    [ "$(docker inspect -f '{{.State.Running}}' "$CONTAINER" 2>/dev/null || true)" = "true" ]
}

up() {
    if docker inspect "$CONTAINER" >/dev/null 2>&1; then
        if ! running; then
            docker start "$CONTAINER" >/dev/null
        fi
    else
        docker run -d --gpus all -p "${HOST_PORT}:11434" \
            -v "${VOLUME}:/root/.ollama" --name "$CONTAINER" "$IMAGE" >/dev/null
    fi
    tries=0
    until curl -fsS --max-time 2 "${URL}/api/version" >/dev/null 2>&1; do
        tries=$((tries + 1))
        if [ "$tries" -ge 60 ]; then
            echo "error: Ollama did not become ready at ${URL}" >&2
            exit 1
        fi
        sleep 1
    done
    echo "ollama ready at ${URL}"
}

pull() {
    up
    docker exec "$CONTAINER" ollama pull "$EMBEDDING_MODEL"
    docker exec "$CONTAINER" ollama pull "$CHAT_MODEL"
}

status() {
    if docker inspect "$CONTAINER" >/dev/null 2>&1; then
        echo "container: ${CONTAINER} ($(docker inspect -f '{{.State.Status}}' "$CONTAINER"))"
    else
        echo "container: ${CONTAINER} (missing)"
    fi
    curl -fsS --max-time 3 "${URL}/api/tags" 2>/dev/null || {
        echo "models: unavailable at ${URL}"
        return 1
    }
    echo
}

case "${1:-}" in
    up) up ;;
    pull) pull ;;
    status) status ;;
    *) usage ;;
esac
