FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN useradd --create-home appuser
COPY --chown=appuser:appuser app ./app
COPY --chown=appuser:appuser main.py .
USER appuser

EXPOSE 8000
# Forme « exec » (tableau JSON) : uvicorn est le processus 1 et reçoit lui-même le SIGTERM
# de « docker stop ». Il termine alors les requêtes en cours pendant 10 s au plus.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--timeout-graceful-shutdown", "10"]
