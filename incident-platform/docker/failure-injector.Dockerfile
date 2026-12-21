FROM python:3.13-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

COPY failure-injector/pyproject.toml /app/failure-injector/pyproject.toml
COPY failure-injector/controller.py /app/failure-injector/controller.py
COPY failure-injector/app.py /app/failure-injector/app.py

RUN pip install --upgrade pip && pip install /app/failure-injector

WORKDIR /app/failure-injector

EXPOSE 8090

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8090"]
