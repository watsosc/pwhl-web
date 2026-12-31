# Small image that works on Cloud Run or a plain VM.
FROM python:3.13-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /bin/uv
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY README.md ./
COPY src ./src
RUN uv sync --frozen --no-dev

FROM python:3.13-slim
WORKDIR /app
COPY --from=build /app /app
ENV PATH="/app/.venv/bin:$PATH" PORT=8080 PWHL_DATABASE_PATH=/data/pwhl.db
VOLUME /data
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn pwhl_tracker.api.main:app --host 0.0.0.0 --port ${PORT}"]
