FROM python:3.15-slim-trixie AS builder

COPY --from=ghcr.io/astral-sh/uv:0.13.14 /uv /uvx /usr/local/bin/

WORKDIR /app

ENV UV_PROJECT_ENVIRONMENT=/app/.venv \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

COPY pyproject.toml uv.lock README.md ./
COPY src/ ./src/

RUN uv sync --frozen --no-dev --no-editable


FROM python:3.15-slim-trixie AS runtime

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl tzdata \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 1000 --shell /bin/bash guna \
    && mkdir -p /app /data \
    && chown -R guna:guna /app /data

WORKDIR /app

COPY --from=builder --chown=guna:guna /app/.venv /app/.venv
COPY --chown=guna:guna alembic.ini ./
COPY --chown=guna:guna alembic/ ./alembic/
COPY --chown=guna:guna predictions/ ./predictions/
COPY --chown=guna:guna data/processed/draws.csv ./seed-data/processed/draws.csv
COPY --chown=guna:guna data/raw/baseline_mirror_1-1253.json ./seed-data/raw/baseline_mirror_1-1253.json
COPY --chown=guna:guna deploy/api/entrypoint.sh /app/entrypoint.sh
COPY --chown=guna:guna deploy/scripts/*.sh /app/scripts/

RUN chmod +x /app/entrypoint.sh /app/scripts/*.sh

ENV PORT="8080" \
    PATH="/app/.venv/bin:${PATH}" \
    TZ="Asia/Seoul" \
    PYTHONUNBUFFERED="1"

USER guna

EXPOSE 8080

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["sh", "-c", "exec uvicorn lotto.api.app:create_app --factory --host 0.0.0.0 --port ${PORT:-8080} --proxy-headers --forwarded-allow-ips '*'"]
