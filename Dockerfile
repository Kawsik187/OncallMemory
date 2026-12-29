# ==========================================
# Stage 1: Build Frontend (React 19 + Vite + Tailwind)
# ==========================================
FROM node:20.19-alpine AS frontend-builder
WORKDIR /app/frontend

COPY frontend/package*.json ./
RUN npm ci

COPY frontend/ ./
RUN npm run build

# ==========================================
# Stage 2: Python Backend (FastAPI + Uvicorn, read-only runtime)
# ==========================================
FROM python:3.11.11-slim AS runner

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8000 \
    HOST=0.0.0.0 \
    SUBMISSION_MODE=true \
    ALLOW_REMOTE_LLM=false \
    HINDSIGHT_ENABLED=false \
    DATABASE_PATH=/app/data/oncall_app.db \
    ARTIFACT_DIR=/app/data/artifacts \
    REPLAY_ROOT=/data/replay

RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system appgroup \
    && useradd --system --gid appgroup --home /app --shell /usr/sbin/nologin appuser \
    && mkdir -p /app/data/artifacts /data/replay \
    && chown -R appuser:appgroup /app/data

WORKDIR /app

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r ./backend/requirements.txt

# Copy backend source (eval/, secrets, tests excluded by .dockerignore)
COPY --chown=appuser:appgroup backend/ ./backend/
COPY --from=frontend-builder --chown=appuser:appgroup /app/frontend/dist ./frontend/dist

# Note: replay fixtures are mounted read-only at /data/replay via docker-compose.yml
# (physically separate from writable /app/data SQLite storage).

WORKDIR /app/backend
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
  CMD curl -sf http://localhost:8000/api/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
