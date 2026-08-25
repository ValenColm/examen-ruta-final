FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --break-system-packages -r requirements.txt

COPY . .

ENV PYTHONPATH=/app

EXPOSE 8000

# Backfill de embeddings reales (si hay OPENAI_API_KEY) antes de servir.
# Sin key, el script cae en MockEmbeddings y la API sigue funcional.
CMD ["sh", "-c", "python scripts/backfill_embeddings.py || true; uvicorn app.api.main:app --host 0.0.0.0 --port 8000"]