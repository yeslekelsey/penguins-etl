# Palmer Penguins ETL pipeline: extract CSV -> transform -> load CSV outputs.
FROM python:3.13-slim

LABEL org.opencontainers.image.title="penguins-etl"
LABEL org.opencontainers.image.description="Containerized ETL pipeline for the Palmer Penguins dataset"
LABEL org.opencontainers.image.source="https://github.com/yeslekelsey/penguins-etl"
LABEL org.opencontainers.image.licenses="MIT"

COPY --from=ghcr.io/astral-sh/uv:0.12.18 /uv /bin/uv

RUN useradd --create-home app

WORKDIR /app

# Install dependencies first (cached layer). pytest is included so the
# tests can run inside the container.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project --no-cache

COPY src/ ./src/
COPY tests/ ./tests/

ENV PATH=/app/.venv/bin:${PATH}
ENV PYTHONPATH=/app/src
ENV PYTHONDONTWRITEBYTECODE=1

# /app/data (input) and /app/output (results) are mounted from the host at run time.
RUN mkdir -p /app/data /app/output && chown app:app /app/output

USER app

ENTRYPOINT ["python", "-m", "penguins_etl.pipeline"]
CMD ["--input", "/app/data/penguins.csv", "--output-dir", "/app/output"]
