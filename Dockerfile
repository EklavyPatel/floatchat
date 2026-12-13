FROM python:3.14-slim AS base
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY requirements.lock requirements.production.txt ./
RUN pip install --no-cache-dir -r requirements.lock
COPY . .
CMD ["python","-m","uvicorn","apps.api.main:app","--host","0.0.0.0","--port","8000"]

# Production integration image. Keep large optional dependencies off the offline path.
FROM base AS integrations
RUN pip install --no-cache-dir -r requirements.production.txt
