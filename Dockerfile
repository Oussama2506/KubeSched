FROM python:3.10-slim

WORKDIR /app

# Install only necessary system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first to use caching
COPY requirements.txt ./

# Install dependencies
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir --prefer-binary -r requirements.txt

# Copy application files
COPY ai-scheduler.py memory_efficiency_model.h5 ./

# Create a non-root user
RUN useradd -m appuser
USER appuser

# Run the scheduler
CMD ["python", "ai-scheduler.py"]
