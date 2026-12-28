FROM ghcr.io/astral-sh/uv:0.13.15 AS uv
FROM python:3.12.16-slim-bookworm AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
WORKDIR /opt/service
RUN groupadd --gid 10001 appgroup && useradd --uid 10001 --create-home --gid appgroup appuser

FROM base AS builder
COPY --from=uv /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock ./
ENV UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy
RUN uv sync --locked --no-dev --no-install-project

FROM builder AS dev
RUN uv sync --locked --no-install-project

FROM base AS sources
ENV PATH="/opt/service/.venv/bin:$PATH"
COPY app ./app
COPY scripts ./scripts
COPY artifacts ./artifacts
COPY examples ./examples
COPY migrations ./migrations
COPY alembic.ini pyproject.toml ./

FROM sources AS tests
COPY --from=dev /opt/service/.venv ./.venv
COPY .env.example ./
COPY tests ./tests
ENV COVERAGE_FILE=/tmp/credit-risk-coverage
USER 10001:10001
CMD ["python","-m","pytest","-q","-p","no:cacheprovider","--cov=app","--cov-report=term-missing"]

FROM sources AS runtime
COPY --from=builder /opt/service/.venv ./.venv
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000","--no-access-log"]
