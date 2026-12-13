FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
ARG VITE_PUBLIC_DEMO=0
ENV VITE_PUBLIC_DEMO=$VITE_PUBLIC_DEMO
RUN npm run build

FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim
WORKDIR /srv/app
COPY backend/pyproject.toml backend/uv.lock ./
COPY backend/vendor ./vendor
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/app ./app
COPY --from=web /web/dist ./static
ENV STATIC_DIR=/srv/app/static PYTHONDONTWRITEBYTECODE=1
USER 1000:1000
CMD [".venv/bin/uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
