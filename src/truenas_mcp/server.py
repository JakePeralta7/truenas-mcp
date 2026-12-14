"""truenas-mcp entrypoint: settings, wiring, logging and stdio startup.

Configuration comes exclusively from environment variables; a single
``TruenasClientHandle`` serves the process. Read tools register at import;
write tools register only after settings are loaded and only when the process
is not read-only.
"""

from __future__ import annotations

import logging
import math
import os
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field

from truenas_mcp import runtime
from truenas_mcp._version import __version__
from truenas_mcp.client import create_client

_TRUE = {"1", "true", "yes", "on"}
_FALSE = {"0", "false", "no", "off"}

_DEFAULT_TIMEOUT = 30.0
_DEFAULT_MAX_ROWS = 1000
_DEFAULT_JOB_TIMEOUT = 300.0

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Settings:
    """Validated process configuration."""

    url: str | None
    api_key: str | None = field(repr=False)
    username: str | None
    verify_ssl: bool
    timeout: float
    max_rows: int
    job_timeout: float
    local: bool
    read_only: bool = False


def env_bool(name: str, env: Mapping[str, str], default: bool) -> bool:
    """Parse a boolean environment variable, failing closed on bad input."""
    raw = env.get(name)
    if raw is None or not raw.strip():
        return default
    value = raw.strip().lower()
    if value in _TRUE:
        return True
    if value in _FALSE:
        return False
    raise RuntimeError(f"Invalid boolean for {name}: {raw!r} (use true/false/1/0/yes/no/on/off)")


def _env_int(name: str, raw: str, *, minimum: int) -> int:
    try:
        value = int(raw)
    except ValueError:
        raise RuntimeError(f"Invalid {name}: {raw!r}") from None
    if value < minimum:
        raise RuntimeError(f"{name} must be >= {minimum}: {value!r}")
    return value


def _env_float(name: str, raw: str, *, default: float) -> float:
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError:
        raise RuntimeError(f"Invalid {name}: {raw!r}") from None
    if not math.isfinite(value) or value <= 0:
        raise RuntimeError(f"{name} must be a finite positive number: {value!r}")
    return value


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    """Load and validate settings from a mapping (defaults to ``os.environ``)."""
    env = os.environ if env is None else env

    local = env_bool("TRUENAS_LOCAL", env, False)

    if local:
        url = None
        api_key = None
        username = None
    else:
        url = env.get("TRUENAS_URL", "").strip()
        api_key = env.get("TRUENAS_API_KEY", "").strip()
        username = env.get("TRUENAS_USERNAME", "").strip() or None
        if not url:
            raise RuntimeError("TRUENAS_URL is required (or set TRUENAS_LOCAL=true)")
        if not api_key:
            raise RuntimeError("TRUENAS_API_KEY is required (or set TRUENAS_LOCAL=true)")

    timeout = _env_float(
        "TRUENAS_TIMEOUT", env.get("TRUENAS_TIMEOUT", "").strip(), default=_DEFAULT_TIMEOUT
    )
    job_timeout = _env_float(
        "TRUENAS_JOB_TIMEOUT",
        env.get("TRUENAS_JOB_TIMEOUT", "").strip(),
        default=_DEFAULT_JOB_TIMEOUT,
    )

    max_rows_raw = env.get("TRUENAS_MAX_ROWS", "").strip()
    max_rows = (
        _env_int("TRUENAS_MAX_ROWS", max_rows_raw, minimum=1) if max_rows_raw else _DEFAULT_MAX_ROWS
    )

    return Settings(
        url=url.rstrip("/") if url else None,
        api_key=api_key,
        username=username,
        verify_ssl=env_bool("TRUENAS_VERIFY_SSL", env, True),
        timeout=timeout,
        max_rows=max_rows,
        job_timeout=job_timeout,
        local=local,
        read_only=env_bool("TRUENAS_READ_ONLY", env, False),
    )


def register_helpers(read_only: bool) -> None:
    """Register write tools unless the process is read-only.

    Read tools register when ``truenas_mcp.helpers`` is imported. This function
    is deliberately separate from module import so ``TRUENAS_READ_ONLY`` takes
    effect before any write tool reaches the MCP registry.
    """

    if not read_only:
        helpers.register_writes()


def _configure_logging() -> None:
    handler = logging.StreamHandler(sys.stderr)
    handler.addFilter(runtime._CorrelationFilter())
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s [%(correlation_id)s] %(message)s",
        handlers=[handler],
    )


def main() -> None:
    """Wire the client and run the stdio MCP server."""
    settings = load_settings()
    runtime.set_read_only(settings.read_only)
    _configure_logging()

    runtime.set_client(create_client(settings))
    register_helpers(settings.read_only)

    logger.info(
        "server_start",
        extra={
            "correlation_id": "init",
            "version": __version__,
            "read_only": settings.read_only,
            "local": settings.local,
            "max_rows": settings.max_rows,
        },
    )
    runtime.mcp.run(transport="stdio")


# Importing the helper package registers every read tool (and defines the
# write-tool registration functions). It imports ``runtime``, not this module,
# so there is no import cycle.
from truenas_mcp import helpers  # noqa: E402,F401

if __name__ == "__main__":
    main()
