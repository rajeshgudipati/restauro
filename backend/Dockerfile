FROM python:3.11-slim

WORKDIR /app

# Install uv for fast dependency resolution
RUN pip install --no-cache-dir uv

# Install dependencies before copying source so this layer is cached
COPY pyproject.toml .
# Provide an empty src package so the editable install can resolve the package name
RUN mkdir -p src/restauro_api && touch src/restauro_api/__init__.py
RUN uv pip install --system --no-cache -e .

# Copy full source (dev volume mount overrides this at runtime)
COPY src/ src/

ENV PYTHONPATH=/app/src

CMD ["celery", "-A", "restauro_api.celery_app", "worker", "--loglevel=info"]
