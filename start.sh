#!/usr/bin/env bash
set -euo pipefail

export OLLAMA_HOST="${OLLAMA_HOST:-127.0.0.1:11434}"
export OLLAMA_NUM_PARALLEL="${OLLAMA_NUM_PARALLEL:-1}"
export OLLAMA_MAX_LOADED_MODELS="${OLLAMA_MAX_LOADED_MODELS:-1}"

ollama serve >/tmp/ollama.log 2>&1 &
OLLAMA_PID=$!

cleanup() {
  kill "$OLLAMA_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

ready=0
for _ in $(seq 1 90); do
  if curl -fsS "${OLLAMA_BASE_URL:-http://127.0.0.1:11434}/api/tags" >/dev/null; then
    ready=1
    break
  fi
  sleep 2
done

if [ "$ready" -ne 1 ]; then
  echo "Ollama did not become ready. Recent log:"
  tail -n 80 /tmp/ollama.log || true
  exit 1
fi

if ! ollama list | awk 'NR > 1 {print $1}' | grep -Fxq "${OLLAMA_MODEL:-qwen2.5:3b}"; then
  echo "Model is missing; downloading ${OLLAMA_MODEL:-qwen2.5:3b}..."
  ollama pull "${OLLAMA_MODEL:-qwen2.5:3b}"
fi

exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-7860}" --proxy-headers
