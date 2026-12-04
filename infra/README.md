# Infra

Postgres and Redis for local development. The reviewer stack is the root `compose.yml`, which starts its own Postgres and Redis.

## Layout

| File | Role |
|------|------|
| `compose.yml` | Shared project name and network |
| `compose.postgres.yml` | Postgres |
| `compose.redis.yml` | Redis cache |
| `.env.example` | Host ports and passwords (copy to `.env`) |

## Usage

```bash
cd infra
cp .env.example .env
make up
make down
```

From the repo root: `make infra-up` and `make infra-down`.

| Service | Host |
|---------|------|
| Postgres | `localhost:${POSTGRES_PORT}` |
| Redis | `localhost:${REDIS_PORT}` |

App `.env` uses `DJANGO_DB_*` for Postgres and `DJANGO_CACHE_REDIS_URL` for Redis DB `/1`. On the machine the host is `localhost`. Inside Docker the hostnames are `postgres` and `redis`.
