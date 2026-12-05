FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    PORT=7860

# System dependencies for WeasyPrint (PDF generation) & Playwright Chromium
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    fonts-liberation \
    libcairo2 \
    libffi-dev \
    libgdk-pixbuf-2.0-0 \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libpangoft2-1.0-0 \
    shared-mime-info \
    && rm -rf /var/lib/apt/lists/*

# Non-root user required by Hugging Face Spaces (UID 1000)
RUN useradd -m -u 1000 appuser

WORKDIR /app

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

# Install Chromium + OS libraries in shared path accessible to UID 1000
RUN mkdir -p /ms-playwright \
    && playwright install chromium \
    && playwright install-deps chromium \
    && chmod -R 755 /ms-playwright

COPY . .
RUN chown -R appuser:appuser /app

USER appuser

EXPOSE 7860

# Start FastAPI backend internally on 8000 and Streamlit UI on Hugging Face Spaces port 7860
CMD ["sh", "-c", "uvicorn app.api:app --host 127.0.0.1 --port 8000 & exec streamlit run app/main.py --server.port=${PORT:-7860} --server.address=0.0.0.0 --server.headless=true"]
