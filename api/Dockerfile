FROM python:3.15-slim-trixie

COPY --from=ghcr.io/astral-sh/uv:0.13.14 /uv /uvx /usr/local/bin/

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl tzdata \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 1000 --shell /bin/bash guna \
    && mkdir -p /app /opt/venv \
    && chown -R guna:guna /app /opt/venv

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PATH="/opt/venv/bin:${PATH}" \
    TZ="Asia/Seoul" \
    PYTHONUNBUFFERED="1"

WORKDIR /app
USER guna

COPY --chown=guna:guna pyproject.toml uv.lock* ./
COPY --chown=guna:guna src/ ./src/

RUN if [ -f uv.lock ]; then uv sync --frozen; else uv sync; fi

EXPOSE 8000
CMD ["uvicorn", "guna_api.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
