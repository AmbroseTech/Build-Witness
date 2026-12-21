# BuildWitness Architecture

## Backend Domain Modules (`backend/app/`)

- `core/`: Pydantic settings (`config.py`), Argon2/Fernet/HMAC/rate-limiting (`security.py`), structured JSON logging with request IDs (`logging.py`), MIME/magic-byte validated uploads (`storage.py`).
- `models/`: Normalized SQLAlchemy 2.0 schema with UUID PKs, timestamps, soft deletes, and workspace scoping across 14 domain modules (`identity`, `workspaces`, `projects`, `integrations`, `activities`, `stories`, `journal`, `content`, `publishing`, `analytics`, `strategist`, `public_pages`, `teams`, `billing`).
- `integrations/adapters.py`: First-class GitHub REST & HMAC webhook adapter plus extensible adapter structures for GitLab, Bitbucket, Linear, Jira, Notion, Slack, and Discord.
- `services/`: Domain services including deterministic fallback AI (`ai_service.py`), transparent story discovery (`story_service.py`), idempotent publishing state machine (`publishing_service.py`), CSV analytics preview/confirm/undo (`analytics_service.py`), workspace-grounded strategist (`strategist_service.py`), and isolated demo workspace seeding (`demo_service.py`).
- `workers/`: Celery app and tasks routed across `general`, `integrations`, `ai`, and `publishing` queues plus Beat scheduler.
- `api/v1/`: Versioned FastAPI routers under `/api/v1/`.

## Frontend Routes (`frontend/app/`)

- Public: `/` (Landing), `/pricing`, `/sign-in`, `/register`, `/auth/callback`, `/onboarding`, `/p/[slug]` (Public Project Journey).
- Dashboard (`(dashboard)/`): `/overview`, `/projects`, `/projects/[id]`, `/activity`, `/stories`, `/stories/[id]`, `/journal`, `/content`, `/calendar`, `/publishing`, `/analytics`, `/strategist`, `/integrations`, `/team`, `/settings`.
