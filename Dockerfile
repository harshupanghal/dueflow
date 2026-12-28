# Production image: the built frontend served by the backend from one origin (see app/main.py),
# plus the background worker, started together by infra/start-prod.sh. Not used by scripts/demo.sh
# or the tests, which run both processes directly from source.

FROM node:20-slim AS frontend-build
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
# The Google client ID and the key for Google's file window are built into the web app (VITE_*; both
# are public by nature), so they must be known at build time. Render passes a service's environment variables to the Docker build as build arguments of the same name.
ARG VITE_GOOGLE_CLIENT_ID=""
ENV VITE_GOOGLE_CLIENT_ID=$VITE_GOOGLE_CLIENT_ID
ARG VITE_GOOGLE_API_KEY=""
ENV VITE_GOOGLE_API_KEY=$VITE_GOOGLE_API_KEY
RUN npm run build

FROM python:3.12-slim AS backend
LABEL app=dueflow

# Tesseract (English and Hindi) and poppler for scanned/image documents (AGENTS.md prerequisites);
# without them text PDFs still work and a scan fails with ocr_unavailable.
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr tesseract-ocr-hin poppler-utils \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY backend/pyproject.toml backend/requirements.lock backend/
RUN pip install --no-cache-dir -r backend/requirements.lock
COPY backend/ backend/
RUN pip install --no-cache-dir --no-deps -e backend
COPY --from=frontend-build /src/frontend/dist frontend/dist
COPY infra/start-prod.sh /app/start-prod.sh
RUN chmod +x /app/start-prod.sh
# The scripts that run this image on a server travel with it, so they always match (docs/deploy-aws.md).
COPY infra/server infra/server

# Nothing here needs root. Only the data folder is writable.
RUN useradd --create-home --uid 10001 dueflow && install -d -o dueflow -g dueflow /app/data
USER dueflow

ENV PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["/app/start-prod.sh"]
