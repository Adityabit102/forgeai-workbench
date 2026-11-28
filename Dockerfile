FROM node:22-bookworm-slim AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/index.html frontend/tsconfig.json frontend/vite.config.ts ./
COPY frontend/public ./public
COPY frontend/src ./src
RUN npm run build

FROM python:3.12-slim-bookworm
COPY --from=ghcr.io/astral-sh/uv:0.11.19 /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_NO_CACHE=1 UV_PYTHON_DOWNLOADS=never PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY pyproject.toml uv.lock ./
COPY forge ./forge
RUN uv sync --locked --no-dev --no-editable \
    && groupadd -g 10001 forge \
    && useradd --no-create-home -u 10001 -g forge forge \
    && install -d -o forge -g forge /app/forge-runs
COPY demos ./demos
COPY --from=frontend /build/dist ./frontend/dist
USER forge
EXPOSE 8000
CMD ["/app/.venv/bin/uvicorn", "forge.server:app", "--host", "0.0.0.0", "--port", "8000"]
