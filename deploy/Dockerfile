# One-container build of EkaYantra for a free single-image host (Render web service, or `docker run -p 7860:7860`).
# It clones the public repository, so the build context only needs this Dockerfile.
# FastAPI listens on 127.0.0.1:8000 inside the container; Next.js serves the site on $PORT (7860 by default)
# and forwards /api to FastAPI. The empty data folder is filled from backend/seed on first start,
# so every saved study, run, proof and image opens with no provider keys.

FROM node:22-slim AS web
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*
ARG REPO=https://github.com/Parva-28/EkaYantra.git
ARG REF=main
RUN git clone --depth 1 --branch "$REF" "$REPO" /src
WORKDIR /src
RUN npm ci
ENV BACKEND_URL=http://127.0.0.1:8000 NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM python:3.12-slim
COPY --from=web /usr/local/bin/node /usr/local/bin/node
RUN useradd -m -u 1000 user
WORKDIR /app
COPY --from=web /src/backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY --from=web /src/backend backend
COPY --from=web /src/benchmarks benchmarks
COPY --from=web /src/submission/*.json /src/submission/*.md /src/submission/*.html submission/
COPY --from=web /src/.next/standalone web/
COPY --from=web /src/.next/static web/.next/static
COPY --from=web /src/public web/public
RUN chown -R user:user /app
USER user
ENV EKAYANTRA_DATA_DIR=/tmp/ekayantra-data EKAYANTRA_SEED_DIR=/app/backend/seed EKAYANTRA_FREE_ONLY=1 EKAYANTRA_HOSTED_DEMO=1 \
    PYTHONUNBUFFERED=1 NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 HOSTNAME=0.0.0.0 PORT=7860
EXPOSE 7860
CMD ["sh", "-c", "uvicorn backend.main:create_app --factory --host 127.0.0.1 --port 8000 & for i in $(seq 1 60); do python -c \"import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health')\" 2>/dev/null && break; sleep 1; done; exec node web/server.js"]
