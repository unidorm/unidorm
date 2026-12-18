# UniDorm production image: builds the React app, then runs FastAPI, which serves the API and the website.
# Used by Render (see render.yaml and docs/DEPLOYMENT.md). Local development does not need Docker.

# 1. Build the website (frontend/dist).
FROM node:22-slim AS frontend
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
# Optional Google Analytics 4 Measurement ID (G-XXXXXXXXXX). Render passes environment variables as build args.
ARG VITE_GA_ID=""
ENV VITE_GA_ID=$VITE_GA_ID
RUN npm run build

# 2. Run the backend.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
COPY --from=frontend /app/frontend/dist /app/frontend/dist
ENV APP_ENV=production PORT=8000
EXPOSE 8000
# init_db is safe to repeat: it creates missing tables and loads the questionnaire on every start.
CMD ["sh", "-c", "python -m app.db.init_db && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
