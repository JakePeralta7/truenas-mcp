"""Typed result envelopes returned by the tool helpers.

Returning TypedDicts instead of ``dict[str, Any]`` lets the MCP SDK publish a
real ``outputSchema`` and validate ``structuredContent``.
"""

from __future__ import annotations

from typing import Any, TypedDict


class ListResult(TypedDict):
    """Uniform envelope for paginated list tools."""

    items: list[dict[str, Any]]
    returned_count: int
    has_more: bool
    next_offset: int | None
    query_id: str


class WriteResult(TypedDict, total=False):
    """Envelope for middleware calls that may start a job."""

    result: Any
    job_id: int
    state: str
    query_id: str


def list_result(
    rows: list[dict[str, Any]],
    *,
    limit: int,
    offset: int,
    query_id: str,
) -> ListResult:
    """Trim a probe row and build the standard pagination envelope."""
    has_more = len(rows) > limit
    items = rows[:limit]
    return {
        "items": items,
        "returned_count": len(items),
        "has_more": has_more,
        "next_offset": offset + len(items) if has_more else None,
        "query_id": query_id,
    }


def write_result(value: Any, *, waited: bool, query_id: str) -> WriteResult:
    """Normalize a middleware answer into a job-aware envelope."""
    if not waited and isinstance(value, int) and not isinstance(value, bool):
        return {"job_id": value, "state": "SUBMITTED", "query_id": query_id}
    return {"result": value, "query_id": query_id}


__all__ = ["ListResult", "WriteResult", "list_result", "write_result"]
