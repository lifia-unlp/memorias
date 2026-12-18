# ── Stage 1: dependency installation ────────────────────────────────────────
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS builder

WORKDIR /app

COPY pyproject.toml uv.lock ./
COPY src ./src

RUN uv sync --frozen --no-dev

# ── Stage 2: runtime image ───────────────────────────────────────────────────
FROM python:3.12-slim-bookworm AS runtime

WORKDIR /app

COPY --from=builder /app/.venv /app/.venv
COPY src ./src
COPY ontology ./ontology

ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONPATH="/app/src"
ENV ONTOLOGY_DIR="/app/ontology"

EXPOSE 8001

CMD ["uvicorn", "memorias_sparql.server.app:app", "--host", "0.0.0.0", "--port", "8001"]
