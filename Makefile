.PHONY: up down logs migrate test test-backend test-frontend build-frontend

up:
	docker compose up -d --build

up-ollama:
	docker compose --profile ollama up -d --build

down:
	docker compose down

logs:
	docker compose logs -f --tail=100

migrate:
	cd backend && alembic upgrade head

test-backend:
	cd backend && pytest -v

test-frontend:
	cd frontend && npm test && npm run typecheck

build-frontend:
	cd frontend && npm run build

test: test-backend test-frontend
