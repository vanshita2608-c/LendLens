# Build from the repository root (the backend imports ml/ and data/ from there):
#   docker build -f backend/Dockerfile -t lendlens-api .
FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/backend:/app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend backend
COPY ml ml
COPY data data
COPY database database
COPY alembic.ini .

# Bake a seeded SQLite database into the image so a demo instance starts instantly
# and resets to a clean state on every deploy or restart. When DATABASE_URL points
# at Postgres instead, the entrypoint seeds it on first boot.
ARG SEED_COUNT=10000
ENV SEED_COUNT=${SEED_COUNT}
RUN python -m data.generation.seed_data --count ${SEED_COUNT}

RUN chmod +x backend/docker-entrypoint.sh

EXPOSE 8000
CMD ["backend/docker-entrypoint.sh"]
