COMPOSE = docker compose \
	-f compose.yml \
	-f compose.postgres.yml \
	-f compose.redis.yml \
	--env-file .env

.PHONY: env up up-core down stop logs ps restart reset help

help:
	@echo "infra targets:"
	@echo "  make up            start postgres and redis"
	@echo "  make down          stop and remove containers"
	@echo "  make stop          stop containers"
	@echo "  make logs s=X      follow logs (e.g. s=redis)"
	@echo "  make ps            list containers"
	@echo "  make restart       restart infra services"
	@echo "  make reset         down + delete volumes (destructive)"

env:
	@test -f .env || cp .env.example .env
	@echo ".env ready"

up up-core: env
	@$(COMPOSE) up -d
	@echo "postgres         → localhost:$${POSTGRES_PORT:-5432}"
	@echo "redis            → localhost:$${REDIS_PORT:-6379}"

down:
	@$(COMPOSE) down

stop:
	@$(COMPOSE) stop

logs:
	@$(COMPOSE) logs -f $(s)

ps:
	@$(COMPOSE) ps

restart:
	@$(COMPOSE) restart $(or $(s),postgres redis)

# Wipe named volumes. Destructive.
reset:
	@$(COMPOSE) down -v
