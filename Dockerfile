# One container = dashboard + REST API + MCP (streamable HTTP at /mcp).

# ---- 1. build the dashboard -------------------------------------------------
FROM node:24-alpine AS dashboard
WORKDIR /build/dashboard
COPY dashboard/package.json dashboard/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY dashboard/ ./
# vite.config.ts writes to ../dejafix/static
RUN mkdir -p /build/dejafix && npm run build

# ---- 2. python runtime ------------------------------------------------------
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000 \
    DEJAFIX_DB=/data/dejafix.db \
    DEJAFIX_SEED_ON_START=1 \
    DEJAFIX_MAX_FIXES=500
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY dejafix/ ./dejafix/
COPY --from=dashboard /build/dejafix/static ./dejafix/static
RUN useradd --create-home --uid 1000 app && mkdir -p /data && chown app /data
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD python -c "import os,urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\",\"8000\")}/health', timeout=4)"
# --proxy-headers: trust X-Forwarded-Proto from the host's TLS proxy so URLs are https.
CMD ["sh", "-c", "uvicorn dejafix.api:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
