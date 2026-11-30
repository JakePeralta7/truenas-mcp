"""Small helpers shared by the domain modules."""

from __future__ import annotations

from typing import Any

from truenas_mcp import runtime
from truenas_mcp.client import TruenasClientHandle, build_options, validate_page
from truenas_mcp.results import ListResult, WriteResult, list_result, write_result


def paged(
    client: TruenasClientHandle,
    path: str,
    *,
    filters: list[Any] | None = None,
    limit: int = 50,
    offset: int = 0,
    order_by: str | list[str] | None = None,
) -> ListResult:
    """Query one extra probe row and return the standard pagination envelope."""
    limit, offset = validate_page(limit, offset, client.settings.max_rows)
    options = build_options(limit=limit + 1, offset=offset, order_by=order_by)
    rows = client.query(path, filters or [], options)
    query_id = runtime.current_query_id() or runtime.new_correlation_id()
    return list_result(rows, limit=limit, offset=offset, query_id=query_id)


def one(
    client: TruenasClientHandle,
    path: str,
    filters: list[Any],
    label: str,
) -> dict[str, Any]:
    """Return exactly one row or raise a coded NOT_FOUND error."""
    rows = client.query(path, filters, build_options(limit=1))
    if not rows:
        raise runtime.TruenasMcpError("NOT_FOUND", f"{label} not found")
    return rows[0]


def resolve_id(
    client: TruenasClientHandle,
    path: str,
    filters: list[Any],
    label: str,
) -> int:
    """Look an object up and return its numeric middleware ``id``.

    TrueNAS 27 methods such as ``pool.get_instance`` and ``vm.status`` take the
    numeric id, while the MCP tools are name based.
    """
    row = one(client, path, filters, label)
    value = row.get("id")
    if not isinstance(value, int) or isinstance(value, bool):
        raise runtime.TruenasMcpError("NOT_FOUND", f"{label} has no numeric id")
    return value


def job_call(
    client: TruenasClientHandle,
    path: str,
    *args: Any,
    wait: bool = True,
) -> WriteResult:
    """Call a mutating middleware method and normalize the job answer."""
    runtime.ensure_writes_allowed()
    value = client.call_write(path, *args, wait=wait)
    query_id = runtime.current_query_id() or runtime.new_correlation_id()
    return write_result(value, waited=wait, query_id=query_id)


def text(value: object) -> str:
    """Render a middleware value as text without turning None into 'None'."""
    return "" if value is None else str(value)


__all__ = ["job_call", "one", "paged", "resolve_id", "text"]
