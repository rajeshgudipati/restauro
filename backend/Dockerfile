# ── Stage 1: dependency resolution ───────────────────────────────────────────
FROM python:3.12-slim AS builder

WORKDIR /build

RUN pip install --no-cache-dir uv

COPY pyproject.toml uv.lock* ./
# Stub package so uv can resolve the editable install
RUN mkdir -p src/restauro_api && touch src/restauro_api/__init__.py
RUN uv pip install --system --no-cache -e .

# ── Stage 2: production image ─────────────────────────────────────────────────
FROM python:3.12-slim AS runtime

# System deps for psycopg2 and PDF processing
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    poppler-utils \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /usr/local/lib/python3.12 /usr/local/lib/python3.12
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy application source
COPY src/ ./src/

# Non-root user
RUN groupadd -r restauro && useradd -r -g restauro restauro
USER restauro

ENV PYTHONPATH=/app/src \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

EXPOSE 8000

# API server by default; override CMD for Celery:
#   celery -A restauro_api.celery_app worker --loglevel=info -Q default,ai_agents
CMD ["uvicorn", "restauro_api.main:app", \
     "--host", "0.0.0.0", "--port", "8000", \
     "--workers", "2", "--no-access-log"]
