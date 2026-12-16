FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend /app/backend
COPY benchmarks /app/benchmarks
COPY submission/requirement-evidence.json submission/cross-family-results.json submission/difficulty-sweep-results.json \
     submission/understanding-results.json submission/teach-results.json submission/teach-dataset-card.json \
     submission/trust-audit.json /app/submission/
# An empty volume is filled from backend/seed on first start.
ENV EKAYANTRA_DATA_DIR=/data EKAYANTRA_SEED_DIR=/app/backend/seed PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["uvicorn", "backend.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
