FROM python:3.10-slim

WORKDIR /app


RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir --prefer-binary -r requirements.txt

COPY ai-scheduler.py memory_efficiency_model.h5 ./

RUN useradd -m appuser
USER appuser

CMD ["python", "ai-scheduler.py"]
