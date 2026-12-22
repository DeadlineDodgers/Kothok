# Run `make help` to list the commands.

.DEFAULT_GOAL := help
.PHONY: help up down down-volumes ps logs check-storage migrate seed api-client lint test

COMPOSE := docker compose

help: ## List the commands
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "} {printf "  make %-14s %s\n", $$1, $$2}'

.env: .env.example
	@if [ -f .env ]; then \
	  echo "! .env.example changed since your .env was made. Copy any new variables into .env."; touch .env; \
	else \
	  cp .env.example .env; echo "✓ Created .env from .env.example. Fill in real values when a task needs them."; \
	fi

up: .env ## Start the core services and wait until they are healthy
	$(COMPOSE) up -d --wait

down: ## Stop the services (your data is kept)
	$(COMPOSE) down

down-volumes: ## Stop the services AND delete all local data (db, redis, files)
	$(COMPOSE) down --volumes

ps: ## Show each service and its health
	$(COMPOSE) ps

logs: ## Follow the logs of all services (Ctrl+C to stop)
	$(COMPOSE) logs -f --tail=100

check-storage: .env ## Check that signed file links work and expire (ADR-0017)
	@bash scripts/check-storage.sh

migrate: .env ## Apply pending Alembic database migrations in Docker
	$(COMPOSE) run --rm backend uv run alembic upgrade head

seed: .env ## Load demo workspaces (shop, bank, Islamic site) in Docker
	$(COMPOSE) run --rm backend uv run python -m scripts.seed

api-client: .env ## Regenerate the frontend API client from FastAPI OpenAPI
	$(COMPOSE) run --rm --no-deps backend uv run python -c "import json; from app.main import app; print(json.dumps(app.openapi()))" > frontend/openapi.json
	$(COMPOSE) run --rm --no-deps frontend pnpm generate:api
	rm -f frontend/openapi.json

lint: .env ## Run linters and type checks in Docker
	$(COMPOSE) run --rm --no-deps backend sh -c "uv run ruff check --config pyproject.toml . ../benchmark && uv run ruff format --check --config pyproject.toml . ../benchmark && uv run mypy app alembic tests ../benchmark"
	$(COMPOSE) run --rm --no-deps frontend sh -c "pnpm lint && pnpm typecheck"

test: .env ## Run automated tests in Docker (backend tests use the real database)
	$(COMPOSE) run --rm backend sh -c 'uv run alembic upgrade head && TEST_DATABASE_URL="$$DATABASE_URL" uv run pytest -c pyproject.toml tests ../benchmark --cov=app --cov-report=term-missing'
	$(COMPOSE) run --rm --no-deps frontend pnpm test
