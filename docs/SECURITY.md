# BuildWitness Security & Privacy Model

## Authentication & Session Security
- Passwords are hashed with **Argon2** (`argon2-cffi`).
- Session tokens are cryptographically random (`secrets.token_urlsafe`) and stored only as **SHA-256 hashes** in `user_sessions`.
- Login endpoints enforce sliding-window rate limiting.
- Google OAuth 2.0 uses signed state parameters and never fakes login when `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` are unset.

## Workspace Isolation & RBAC
- Every workspace resource is strictly scoped by `workspace_id`.
- Roles are ordered `viewer < contributor < editor < admin < owner` and enforced via `require_workspace_role`.
- Sensitive actions (invitations, disconnects, publishing, account deletion) are recorded in `audit_logs`.

## Private Repository & Public Page Boundaries
- Integration credentials are encrypted at rest with **Fernet** symmetric encryption.
- GitHub webhooks require valid **HMAC-SHA256** signatures (`X-Hub-Signature-256`) and reject replayed delivery IDs.
- Public project pages (`/p/{slug}`) only expose explicitly published pages, public milestones, and approved public stories — never private repository URLs, private code, internal notes, or unapproved drafts.

## Upload Validation
- Project media uploads validate both allowed MIME types/extensions and file **magic bytes** (PNG/JPEG/WebP/GIF) with path-traversal protection and strict size limits.
