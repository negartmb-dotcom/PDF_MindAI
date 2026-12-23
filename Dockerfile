# Docker image for a Linux host with enough RAM for Ollama + Qwen2.5:3b.
# Render's free 512 MB instance is NOT sufficient for this bundled model.
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    OLLAMA_HOST=127.0.0.1:11434 \
    OLLAMA_BASE_URL=http://127.0.0.1:11434 \
    OLLAMA_MODEL=qwen2.5:3b \
    OLLAMA_NUM_CTX=4096 \
    OLLAMA_NUM_PARALLEL=1 \
    OLLAMA_MAX_LOADED_MODELS=1 \
    DATABASE_PATH=/data/app.db \
    SESSION_HTTPS_ONLY=true

RUN apt-get update && apt-get install -y --no-install-recommends \
    bash curl ca-certificates zstd && \
    rm -rf /var/lib/apt/lists/*

RUN curl -fsSL https://ollama.com/install.sh | sh

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN mkdir -p /data && chmod +x /app/start.sh

EXPOSE 7860
CMD ["/app/start.sh"]
