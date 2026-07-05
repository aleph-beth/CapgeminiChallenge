# Proxy MCP -> LightRAG (outil rechercher_handicap exposé à Hermes)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY server.py .

EXPOSE 8000
ENTRYPOINT ["python3", "server.py"]
