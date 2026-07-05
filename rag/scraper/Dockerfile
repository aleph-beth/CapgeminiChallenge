# Scraper « Mon Parcours Handicap » -> fichiers markdown pour LightRAG
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    OUTPUT_DIR=/app/data/inputs

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY scraper.py .

ENTRYPOINT ["python3", "scraper.py"]
