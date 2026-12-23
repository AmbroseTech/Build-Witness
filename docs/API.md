# BuildWitness API Reference (`/api/v1`)

All authenticated routes accept either `Authorization: Bearer <session_token>` or the HttpOnly session cookie. Interactive OpenAPI docs are served at `/docs`.

## Health & AI
- `GET /health`, `GET /api/v1/health`, `GET /ready`
- `GET /api/v1/ai/health` — configured AI provider (`ollama`, `openai_compatible`, or `fallback`)

## Authentication & Identity (`/api/v1/auth`)
- `POST /register`, `POST /login`, `POST /logout`
- `POST /verify-email`, `POST /forgot-password`, `POST /reset-password`
- `GET /google/authorize`, `GET /google/callback`
- `GET /me`, `PATCH /profile`, `POST /onboarding`
- `GET /sessions`, `DELETE /sessions/{session_id}`
- `GET /export`, `DELETE /account`

## Workspaces, RBAC & Demo (`/api/v1/workspaces`)
- `GET /`, `POST /`, `GET /{ws_id}`, `PATCH /{ws_id}`
- `POST /demo/seed?reset=false` — creates/resets an isolated `[DEMO] PulseAPI Build-in-Public` workspace
- `GET /{ws_id}/overview`, `GET /{ws_id}/search?q=...`
- `GET /{ws_id}/members`, `POST /{ws_id}/invitations`, `POST /invitations/{token}/accept`
- `GET /{ws_id}/audit-logs`, `GET /{ws_id}/notifications`

## Projects & Milestones (`/api/v1/workspaces/{ws_id}/projects`)
- `GET /`, `POST /`, `GET /{project_id}`, `PATCH /{project_id}`, `DELETE /{project_id}`
- `POST /{project_id}/milestones`, `POST /{project_id}/media`

## Integrations & Webhooks
- `GET /api/v1/integrations/catalog`
- `GET|POST /api/v1/workspaces/{ws_id}/integrations`, `POST /connect`, `POST /{id}/repositories`, `POST /{id}/sync`, `DELETE /{id}`
- `POST /api/v1/webhooks/github/{integration_id}` — HMAC-SHA256 verified, delivery-ID idempotent

## Activities, Stories & Build Journal
- `GET|POST /api/v1/workspaces/{ws_id}/activities`, `POST /activities/group`
- `POST /api/v1/workspaces/{ws_id}/stories/discover`, `GET /stories`, `GET|PATCH /stories/{id}`, `POST /stories/{id}/review`, `POST /stories/{id}/to-journal`
- `GET|POST /api/v1/workspaces/{ws_id}/journal`, `POST /journal/generate-summary`, `GET /journal/export`

## Content Studio, Voice Engine & Publishing
- `GET|POST /api/v1/workspaces/{ws_id}/voice-profiles`, `POST /writing-samples`, `POST /voice-profiles/{id}/reset`
- `GET /api/v1/workspaces/{ws_id}/drafts`, `POST /drafts/generate`, `PATCH /drafts/{id}`, `GET /drafts/{id}/versions`, `POST /drafts/{id}/transform`
- `GET /api/v1/workspaces/{ws_id}/publishing`, `POST /publishing/schedule`, `POST /publishing/scheduled/{id}/execute`, `POST /publishing/scheduled/{id}/cancel`

## Analytics, Strategist, Public Pages & Billing
- `GET /api/v1/workspaces/{ws_id}/analytics`, `POST /analytics/import/preview`, `POST /analytics/import/confirm`, `POST /analytics/imports/{id}/undo`
- `GET|POST /api/v1/workspaces/{ws_id}/strategist/conversations`, `GET|POST /conversations/{id}/messages`, `POST /messages/{id}/to-draft`, `POST /messages/{id}/to-journal`
- `GET|POST /api/v1/workspaces/{ws_id}/public-pages`, `GET /api/v1/public/pages/{slug}` (unauthenticated)
- `GET /api/v1/workspaces/{ws_id}/billing`
