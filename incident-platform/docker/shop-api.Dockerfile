FROM python:3.13-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

COPY simulators/shop-api/pyproject.toml /app/shop-api/pyproject.toml
COPY simulators/shop-api/app /app/shop-api/app

RUN pip install --upgrade pip && pip install /app/shop-api

WORKDIR /app/shop-api

EXPOSE 8001

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
