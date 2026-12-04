"""Read-only queries for process liveness, readiness, and diagnostic health."""

import logging

from django.conf import settings
from django.core.cache import cache
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from core.systems.types import (
    ComponentStatus,
    OptionalComponentStatus,
    OverallStatus,
    SchemaStatus,
    SystemHealth,
    SystemHealthChecks,
    SystemHealthFlags,
    SystemLive,
    SystemReady,
    SystemReadyChecks,
)

logger = logging.getLogger(__name__)

_HEALTHCHECK_CACHE_KEY = "__systems_healthcheck__"


def system_live_get() -> SystemLive:
    """Process is up. Does not touch Postgres, Redis, or other deps."""
    return SystemLive(status="ok", version=_app_version())


def system_ready_get() -> SystemReady:
    """
    Traffic readiness: database ping, migrations applied, cache (unless DummyCache).
    """
    database = _check_database()
    schema = _check_schema() if database == "ok" else "error"
    cache_status = _check_cache()
    overall = _overall(database=database, schema=schema, cache=cache_status)
    result = SystemReady(
        status=overall,
        version=_app_version(),
        checks=SystemReadyChecks(
            database=database,
            schema=schema,
            cache=cache_status,
        ),
    )
    if overall == "unhealthy":
        logger.warning(
            "System ready check unhealthy: database=%s schema=%s cache=%s",
            database,
            schema,
            cache_status,
        )
    return result


def system_health_get() -> SystemHealth:
    """Readiness probes plus a short dump of runtime flags."""
    ready = system_ready_get()
    flags = _flags()
    return SystemHealth(
        status=ready.status,
        version=ready.version,
        env=flags.environment,
        checks=SystemHealthChecks(
            database=ready.checks.database,
            schema=ready.checks.schema,
            cache=ready.checks.cache,
        ),
        flags=flags,
    )


def _app_version() -> str:
    return str(getattr(settings, "APP_VERSION", "0.1.0"))


def _overall(
    *,
    database: ComponentStatus,
    schema: SchemaStatus,
    cache: OptionalComponentStatus,
) -> OverallStatus:
    if database != "ok":
        return "unhealthy"
    if schema != "ok":
        return "unhealthy"
    if cache == "error":
        return "unhealthy"
    return "ok"


def _check_database() -> ComponentStatus:
    try:
        connection.ensure_connection()
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:
        return "error"
    return "ok"


def _check_schema() -> SchemaStatus:
    """Compare applied django_migrations rows to disk. Empty plan → current."""
    try:
        executor = MigrationExecutor(connection)
        plan = executor.migration_plan(executor.loader.graph.leaf_nodes())
    except Exception:
        return "error"
    return "outdated" if plan else "ok"


def _check_cache() -> OptionalComponentStatus:
    backend = ((settings.CACHES.get("default") or {}).get("BACKEND") or "").lower()
    if "dummycache" in backend or backend.endswith(".dummycache"):
        return "not_configured"
    try:
        cache.set(_HEALTHCHECK_CACHE_KEY, "1", timeout=10)
        if cache.get(_HEALTHCHECK_CACHE_KEY) != "1":
            return "error"
        cache.delete(_HEALTHCHECK_CACHE_KEY)
    except Exception:
        return "error"
    return "ok"


def _flags() -> SystemHealthFlags:
    cache_backend = (settings.CACHES.get("default") or {}).get("BACKEND") or ""
    return SystemHealthFlags(
        debug=bool(settings.DEBUG),
        environment=str(getattr(settings, "ENVIRONMENT", "development")),
        app_name=str(getattr(settings, "APP_NAME", "ticket-sales-event-booking-system-backend")),
        auth_required=bool(getattr(settings, "AUTH_REQUIRED", True)),
        permissions=bool(getattr(settings, "PERMISSIONS_ENABLED", True)),
        rate_limit=bool(getattr(settings, "RATE_LIMIT_ENABLED", False)),
        swagger=bool(getattr(settings, "SWAGGER_ENABLED", True)),
        cache_backend=str(cache_backend),
        cors=bool(getattr(settings, "CORS_ENABLED", False)),
    )
