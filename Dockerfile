# AI Voice Mock-Interviewer Dockerfile
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install system dependencies for audio processing
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libsndfile1 \
    git \
    && rm -rf /var/lib/apt/lists/*

# Install python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source code and data assets
COPY backend/ ./backend/
COPY data/ ./data/
COPY config.yaml .

# Expose backend REST and WebSocket port
EXPOSE 8000

# Run FastAPI backend via Uvicorn with lifespan support
CMD ["uvicorn", "backend.server:app", "--host", "0.0.0.0", "--port", "8000"]
