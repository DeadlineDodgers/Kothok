# Run `make help` to list the commands.

.DEFAULT_GOAL := help
.PHONY: help up down down-volumes ps logs check-storage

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
