# Render: Language = Docker. Build the React app, then run FastAPI, which serves it and the API on one port.
FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm install --no-audit --no-fund
COPY frontend .
RUN npm run build

FROM python:3.12-slim
WORKDIR /app/backend
COPY backend/pyproject.toml .
COPY backend/seenly seenly
COPY backend/db db
RUN pip install --no-cache-dir .
COPY --from=web /web/dist /app/frontend/dist
# No disk needed: uploaded files are kept in the database (see blobs.py).
EXPOSE 8091
CMD ["sh", "-c", "uvicorn seenly.main:app --host 0.0.0.0 --port ${PORT:-8091} --proxy-headers --forwarded-allow-ips='*'"]
