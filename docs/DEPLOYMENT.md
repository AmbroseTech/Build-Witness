# BuildWitness Deployment Guide

## Production Docker Compose
1. Copy `.env.example` to `.env` and set strong values for `SECRET_KEY`, `ENCRYPTION_KEY`, `POSTGRES_PASSWORD`, and `GITHUB_WEBHOOK_SECRET`.
2. Optionally set `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` for Google OAuth 2.0 and `AI_PROVIDER=ollama` (or `openai_compatible`) for live LLM generation.
3. Launch all services:
   ```bash
   docker compose up -d --build
   ```
   Or with bundled Ollama:
   ```bash
   docker compose --profile ollama up -d --build
   ```

## Services & Ports
- `nginx`: `:8080` (routes `/api/*` and `/health` to `backend:8000`, everything else to `frontend:3000`)
- `frontend`: `:3000` (Next.js standalone server)
- `backend`: `:8000` (runs `alembic upgrade head` on startup, then Uvicorn)
- `worker_general`, `worker_integrations`, `worker_ai`, `worker_publishing`, `scheduler`: Celery workers and Beat
- `postgres`: PostgreSQL 16 with health checks
- `redis`: Redis 7 with health checks

## Verification
```bash
curl -f http://localhost:8080/health
curl -f http://localhost:8080/api/v1/ai/health
```
