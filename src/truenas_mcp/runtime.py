"""Shared runtime state for truenas-mcp.

This module is the leaf dependency for tool helpers: it owns the single MCP
server instance, the injected client handle, the per-call correlation ID, the
tool annotations, and error mapping. Keeping it separate from ``server.py``
avoids the import cycle between the entrypoint and the helper modules.
"""

from __future__ import annotations

import inspect
import logging
import re
import uuid
from collections.abc import Callable
from contextvars import ContextVar
from functools import wraps
from typing import TYPE_CHECKING, Any

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from truenas_mcp._version import __version__

if TYPE_CHECKING:
    from truenas_mcp.client import TruenasClientHandle

_NAME = "truenas-mcp"

logger = logging.getLogger(__name__)

mcp = MCPServer(
    _NAME,
    title="TrueNAS",
    description=(
        "TrueNAS middleware access over MCP: pools, datasets, snapshots, VMs, "
        "apps, users, shares, filesystems, disks and system configuration."
    ),
    instructions=(
        "TrueNAS MCP. Start with the list_* and get_* tools to discover pools, "
        "datasets, VMs, apps, users and shares before acting. List tools are "
        "paginated (limit/offset) and return items, returned_count, has_more "
        "and next_offset. Write tools are only registered when "
        "TRUENAS_READ_ONLY=false; destructive tools additionally require "
        "confirm=true. Long-running middleware operations accept wait=true "
        "(default) to wait for the job, or wait=false to receive a job_id. "
        "Never invent pool, dataset or VM names: query them first."
    ),
    version=__version__,
)

READ_ONLY = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=True,
)
WRITE_SAFE = ToolAnnotations(
    read_only_hint=False,
    destructive_hint=False,
    idempotent_hint=False,
    open_world_hint=True,
)
WRITE_DESTRUCTIVE = ToolAnnotations(
    read_only_hint=False,
    destructive_hint=True,
    idempotent_hint=False,
    open_world_hint=True,
)

correlation_id: ContextVar[str | None] = ContextVar("correlation_id", default=None)

# Set in ``server.main`` from settings; also consulted by ``client.call_write``
# as defense in depth if a write helper is reached directly.
READ_ONLY_MODE = True

_client: TruenasClientHandle | None = None

_SENSITIVE_KEY = re.compile(
    r"(?:^|_)(token|secret|password|passwd|pwd|credential|api_key|sshpubkey|"
    r"private_key|data)(?:$|_)",
    re.IGNORECASE,
)
_SENSITIVE_VALUE = re.compile(
    r"(?i)\b(password|passwd|pwd|token|secret|credential|api_key)\s*[:=]\s*([^\s,;]+)"
)
_URL_USERINFO = re.compile(r"(?i)\b([a-z][a-z0-9+.-]*://[^/\s:@]+):([^@\s/]+)@")
_BEARER = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+")
_QUOTED = re.compile(r"'([^'\\]|\\.)*'|\"([^\"\\]|\\.)*\"")


class TruenasMcpError(ToolError):
    """An anticipated tool failure with a machine-readable code."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")


def set_client(client: TruenasClientHandle | None) -> None:
    """Inject the client handle. Production wiring does this in ``main()``."""
    global _client
    _client = client


def get_client() -> TruenasClientHandle:
    """Return the injected client handle, failing closed if none was wired."""
    if _client is None:
        raise TruenasMcpError("CONFIG_ERROR", "TrueNAS client is not configured")
    return _client


def set_read_only(value: bool) -> None:
    """Record whether the process is running read-only."""
    global READ_ONLY_MODE
    READ_ONLY_MODE = value


def ensure_writes_allowed() -> None:
    """Fail closed when a write reaches a read-only process."""
    if READ_ONLY_MODE:
        raise TruenasMcpError(
            "READ_ONLY",
            "write operations are disabled; set TRUENAS_READ_ONLY=false to enable them",
        )


def require_confirm(confirm: bool, action: str) -> None:
    """Require an explicit confirmation for a destructive operation."""
    if not confirm:
        raise TruenasMcpError(
            "CONFIRMATION_REQUIRED",
            f"{action}: pass confirm=true to proceed",
        )


def new_correlation_id() -> str:
    """Generate a short ID used in logs and tool envelopes."""
    return uuid.uuid4().hex[:12]


def get_correlation_id() -> str | None:
    """Return the correlation ID for the current tool call, if any."""
    return correlation_id.get()


def current_query_id() -> str:
    """Return the current correlation ID for result envelopes."""
    return get_correlation_id() or ""


class _CorrelationFilter(logging.Filter):
    """Give records from third-party libraries a correlation ID."""

    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "correlation_id"):
            record.correlation_id = get_correlation_id() or "init"
        return True


def _safe_args(
    fn: Callable[..., Any], args: tuple[Any, ...], kwargs: dict[str, Any]
) -> dict[str, Any]:
    """Build a log-safe argument summary; secrets and file data are hidden."""
    try:
        bound: dict[Any, Any] = inspect.signature(fn).bind_partial(*args, **kwargs).arguments
    except TypeError:
        bound = dict(enumerate(args)) | kwargs

    safe: dict[str, Any] = {}
    for key, value in bound.items():
        if key == "client":
            continue
        if _SENSITIVE_KEY.search(str(key)):
            safe[str(key)] = "[REDACTED]"
        else:
            safe[str(key)] = str(value)[:200]
    return safe


def safe_message(exc: BaseException) -> str:
    """Redact credentials and long literals from a driver message."""
    text = str(exc).strip() or exc.__class__.__name__
    text = _URL_USERINFO.sub(r"\1:[REDACTED]@", text)
    text = _BEARER.sub("Bearer [REDACTED]", text)
    text = _SENSITIVE_VALUE.sub(r"\1=[REDACTED]", text)
    text = _QUOTED.sub("[REDACTED]", text)
    return text[:300]


def truenas_errors(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Map helper failures to ``ToolError`` so the model sees a useful message."""

    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        cid = new_correlation_id()
        token = correlation_id.set(cid)
        logger.debug(
            "tool_call_start",
            extra={
                "correlation_id": cid,
                "tool": fn.__name__,
                "safe_args": _safe_args(fn, args, kwargs),
            },
        )
        try:
            result = fn(*args, **kwargs)
        except TruenasMcpError, ToolError:
            logger.error("tool_call_error", extra={"correlation_id": cid, "tool": fn.__name__})
            raise
        except FileNotFoundError as exc:
            message = safe_message(exc)
            logger.error(
                "tool_call_error",
                extra={"correlation_id": cid, "tool": fn.__name__, "error": message},
            )
            raise TruenasMcpError("NOT_FOUND", message) from exc
        except ValueError as exc:
            message = safe_message(exc)
            logger.error(
                "tool_call_error",
                extra={"correlation_id": cid, "tool": fn.__name__, "error": message},
            )
            raise TruenasMcpError("INVALID_INPUT", message) from exc
        except Exception as exc:  # middleware/network failures
            message = safe_message(exc)
            logger.error(
                "tool_call_error",
                extra={
                    "correlation_id": cid,
                    "tool": fn.__name__,
                    "error": f"{exc.__class__.__name__}: {message}",
                },
            )
            raise TruenasMcpError("API_FAILED", f"{exc.__class__.__name__}: {message}") from exc
        else:
            logger.debug(
                "tool_call_end",
                extra={"correlation_id": cid, "tool": fn.__name__, "success": True},
            )
            return result
        finally:
            correlation_id.reset(token)

    return wrapper


__all__ = [
    "READ_ONLY",
    "READ_ONLY_MODE",
    "TruenasMcpError",
    "WRITE_DESTRUCTIVE",
    "WRITE_SAFE",
    "_CorrelationFilter",
    "current_query_id",
    "ensure_writes_allowed",
    "get_client",
    "get_correlation_id",
    "logger",
    "mcp",
    "new_correlation_id",
    "require_confirm",
    "safe_message",
    "set_client",
    "set_read_only",
    "truenas_errors",
]
