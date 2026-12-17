# Run `make help` to list the commands.

.DEFAULT_GOAL := help
<<<<<<< Updated upstream
.PHONY: help up down down-volumes ps logs check-storage migrate lint test
=======
.PHONY: help up down down-volumes ps logs check-storage lint test
>>>>>>> Stashed changes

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

<<<<<<< Updated upstream
migrate: .env ## Apply pending Alembic database migrations in Docker
	$(COMPOSE) run --rm backend uv run alembic upgrade head

lint: .env ## Run ruff and mypy checks in Docker
	$(COMPOSE) run --rm --no-deps backend sh -c "uv run ruff check . && uv run ruff format --check . && uv run mypy alembic tests"

test: .env ## Run backend tests with coverage in Docker
	$(COMPOSE) run --rm --no-deps backend uv run pytest --cov=. --cov-report=term-missing
=======
lint: .env ## Run linters and type checks in containers
	$(COMPOSE) run --rm --no-deps frontend sh -c "pnpm lint && pnpm typecheck"

test: .env ## Run automated tests in containers
	$(COMPOSE) run --rm --no-deps frontend pnpm test
>>>>>>> Stashed changes
