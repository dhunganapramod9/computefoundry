FROM node:24-bookworm-slim AS frontend
WORKDIR /web
COPY web/package*.json ./
RUN --mount=type=secret,id=ca_bundle,target=/etc/ssl/certs/ca-certificates.crt NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt npm ci
COPY web/ ./
RUN npm run build

FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock LICENSE ./
COPY --chmod=755 foundry foundry
COPY --chmod=755 examples examples
COPY --from=frontend /web/dist web/dist
RUN --mount=type=secret,id=ca_bundle,target=/etc/ssl/certs/ca-certificates.crt SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt uv sync --no-cache --locked --no-dev --extra web --no-editable
USER 10001
CMD [".venv/bin/uvicorn","foundry.api:app","--app-dir","/app","--host","0.0.0.0","--port","8000"]
