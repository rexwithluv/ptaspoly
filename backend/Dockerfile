# syntax=docker/dockerfile:1
# Build context: repository root (needs ./backend and ./config)
FROM python:3.13-slim AS build
WORKDIR /app
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
COPY backend/pyproject.toml ./
COPY backend/src ./src
RUN python -m venv /venv && /venv/bin/pip install ".[api]"

FROM python:3.13-slim
# version shown in the app and in /healthz (v1.2.3 for releases, sha-xxxxxxx otherwise)
ARG VERSION=dev
ENV PTASPOLY_VERSION=${VERSION}
ENV PATH=/venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    PTASPOLY_CONFIG_DIR=/app/config
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin ptaspoly
WORKDIR /app
COPY --from=build /venv /venv
COPY backend/alembic.ini ./
COPY backend/alembic ./alembic
COPY config ./config
# the "what's new" page reads the released versions from it
COPY CHANGELOG.md ./
USER 10001
EXPOSE 8000
# The same image runs the API (default), the worker (python -m ptaspoly_api.worker) and migrations.
CMD ["uvicorn", "ptaspoly_api.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*", "--no-server-header", "--no-access-log"]
