"""Types for the systems app."""

from dataclasses import dataclass
from typing import Literal

ComponentStatus = Literal["ok", "error"]
OptionalComponentStatus = Literal["ok", "error", "not_configured"]
SchemaStatus = Literal["ok", "outdated", "error"]
OverallStatus = Literal["ok", "unhealthy"]


@dataclass(frozen=True, slots=True)
class SystemLive:
    """Process liveness. No dependency probes."""

    status: Literal["ok"]
    version: str


@dataclass(frozen=True, slots=True)
class SystemReadyChecks:
    """Probes that must pass before this process takes traffic."""

    database: ComponentStatus
    schema: SchemaStatus
    cache: OptionalComponentStatus


@dataclass(frozen=True, slots=True)
class SystemReady:
    """Readiness: database, applied migrations, cache (when not DummyCache)."""

    status: OverallStatus
    version: str
    checks: SystemReadyChecks


@dataclass(frozen=True, slots=True)
class SystemHealthChecks:
    """Same probes as readiness."""

    database: ComponentStatus
    schema: SchemaStatus
    cache: OptionalComponentStatus


@dataclass(frozen=True, slots=True)
class SystemHealthFlags:
    """Runtime config dump for operators. Not a probe."""

    debug: bool
    environment: str
    app_name: str
    auth_required: bool
    permissions: bool
    rate_limit: bool
    swagger: bool
    cache_backend: str
    cors: bool


@dataclass(frozen=True, slots=True)
class SystemHealth:
    """Diagnostic health. Extra probes never change HTTP status; ready-set does."""

    status: OverallStatus
    version: str
    env: str
    checks: SystemHealthChecks
    flags: SystemHealthFlags
