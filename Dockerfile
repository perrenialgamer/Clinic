# ---- Narayani Dental Clinic PMS ----
# Small, production-leaning image. Runs the same code locally or in the cloud.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install dependencies first for better layer caching.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the application.
COPY . .

# Run as a non-root user (security best practice).
RUN useradd --create-home appuser \
    && mkdir -p /app/data /app/storage \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# Healthcheck hits the lightweight /health endpoint.
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health').status==200 else 1)"

# Seed (idempotent) then launch. Override CMD in production as needed.
CMD ["sh", "-c", "python -m scripts.seed && uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4"]
