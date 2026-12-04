# Stage 1: Build React frontend bundle
FROM node:20.18.1-alpine AS frontend-builder

WORKDIR /app/frontend
COPY src/frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY src/frontend/ ./
RUN npm run build

# Stage 2: Python 3.12 runtime for BondIQ API + static frontend
FROM python:3.12.6-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    BONDIQ_ENV=production \
    BONDIQ_API_HOST=0.0.0.0 \
    BONDIQ_API_PORT=8000 \
    BONDIQ_DATABASE_URL=sqlite:////app/data/bondiq.db \
    BONDIQ_DATA_PATH=/app/data/synthetic_bonds.csv \
    BONDIQ_MODELS_DIR=/app/models

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY pytest.ini ./
COPY src/ ./src/
COPY data/ ./data/
COPY models/ ./models/
COPY tests/ ./tests/
COPY --from=frontend-builder /app/frontend/dist ./src/frontend/dist

# Ensure trained artifacts exist inside image
RUN python -c "import pathlib; from src.train import run_training_pipeline; \
    m = pathlib.Path('/app/models/bondiq_bundle.joblib'); \
    m.exists() or run_training_pipeline(data_path=pathlib.Path('/app/data/synthetic_bonds.csv'), models_dir=pathlib.Path('/app/models'))"

# Create non-root user and grant write permissions for SQLite & artifacts
RUN groupadd --system bondiq && useradd --system --gid bondiq --create-home bondiq \
    && chown -R bondiq:bondiq /app

USER bondiq

EXPOSE 8000

CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
