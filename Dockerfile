FROM node:22-bookworm-slim AS frontend
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm install --no-audit --no-fund
COPY frontend/ ./
ENV VITE_HOSTED_DEMO=1
RUN npm run build

FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 MATHFLOW_SERVE_UI=1 MATHFLOW_SHOWCASE=1 MATHFLOW_HOSTED_DEMO=1 MATHFLOW_CORS_ORIGINS=""
WORKDIR /app
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt && useradd -m -u 10001 mathflow && mkdir -p /app/storage && chown mathflow:mathflow /app/storage
COPY backend/app /app/backend/app
COPY --from=frontend /app/frontend/dist /app/frontend/dist
COPY deploy/start.py /app/backend/start.py
USER mathflow
WORKDIR /app/backend
EXPOSE 10000
CMD ["python", "start.py"]
