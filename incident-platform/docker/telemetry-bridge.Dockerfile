FROM python:3.13-slim
WORKDIR /app
COPY telemetry-bridge/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY telemetry-bridge/app.py .
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8010"]
