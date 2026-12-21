# BuildWitness

AI-Powered Build-in-Public Intelligence & Personal Brand Growth Platform.

BuildWitness turns real software engineering activity into authentic developer stories, structured build journals, platform-tailored social posts, honest analytics, and SEO-ready public project journey pages — without fabricating metrics or leaking private repository details.

## Core Workflow

`BUILD → CAPTURE → UNDERSTAND → DISCOVER → CREATE → REVIEW → PUBLISH → MEASURE → IMPROVE`

## Architecture

- **Backend (`backend/`)**: FastAPI, Python 3.12, SQLAlchemy 2.0, Alembic, PostgreSQL, Redis, Celery workers (`general`, `integrations`, `ai`, `publishing`) + Celery Beat scheduler.
- **Frontend (`frontend/`)**: Next.js 15 App Router, TypeScript, Tailwind CSS (dark-first design system), Recharts, Lucide Icons, Vitest + React Testing Library.
- **Infrastructure**: Docker Compose (11 services + optional `ollama` profile), Nginx reverse proxy, GitHub Actions CI/CD (`.github/workflows/ci.yml`).

## Quick Start (Docker Compose)

```bash
cp .env.example .env
make up
```

Services:
- Frontend UI: `http://localhost:3000`
- Backend API & OpenAPI Docs: `http://localhost:8000/docs`
- Nginx Reverse Proxy: `http://localhost:8080`

Optional local LLM via Ollama:

```bash
make up-ollama
```

## Running Tests Locally

```bash
# Backend (unit, security/RBAC, webhooks, 30-step E2E journey, demo/journal/strategist)
cd backend && pytest -v

# Frontend (Vitest + TypeScript + production build)
cd frontend && npm test && npm run typecheck && npm run build
```

## Security & Trust Guarantees

- Real Argon2 password hashing, session revocation, sliding-window login rate limiting, and signed OAuth state.
- Google OAuth 2.0 is never faked; missing credentials surface a clear unconfigured state.
- Strict workspace isolation and RBAC (`owner`, `admin`, `editor`, `contributor`, `viewer`).
- Private repository data is never exposed on public project pages or sent to AI without explicit consent.
- Transparent story scoring separating confirmed facts from AI interpretations.
- Human approval required before scheduling/publishing; CSV analytics include preview, validation, duplicate detection, and undo.
