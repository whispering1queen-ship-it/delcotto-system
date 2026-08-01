FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY universal_hub ./universal_hub

EXPOSE 8765

# Run via uvicorn for production-grade ASGI serving.
CMD ["uvicorn", "universal_hub.app:app", "--host", "0.0.0.0", "--port", "8765"]
