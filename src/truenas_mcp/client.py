"""The only place truenas-mcp talks to the TrueNAS middleware.

The production driver is wrapped in a small handle that carries the validated
settings alongside the driver. Helpers never touch ``pytruenas`` directly:
every call goes through :meth:`TruenasClientHandle.query` (reads),
:meth:`TruenasClientHandle.call`/:meth:`call_write` (mutations) or the
download/upload side channels.

``pytruenas`` 0.7.x exposes middleware methods as **synchronous,
positional-only** calls: ``client.api.pool.query(filters, options)`` — keyword
arguments other than the documented call options (``job``, ``_timeout``, ...)
raise ``TypeError``. This module is the single place that knows that.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, cast

from pytruenas import TrueNASClient
from pytruenas.auth import Credentials

from truenas_mcp import runtime

if TYPE_CHECKING:
    from truenas_mcp.settings import Settings


@dataclass(frozen=True)
class TruenasClientHandle:
    """Injected driver plus the settings that govern every call."""

    driver: TrueNASClient = field(repr=False)
    settings: Settings

    @property
    def api(self) -> Any:
        """The root ``pytruenas`` API namespace."""
        return self.driver.api

    def _namespace(self, path: str) -> Any:
        namespace: Any = self.driver.api
        for part in path.split("."):
            namespace = getattr(namespace, part)
        return namespace

    def query(
        self,
        path: str,
        filters: list[Any] | None = None,
        options: dict[str, Any] | None = None,
        *,
        method: str = "query",
    ) -> list[dict[str, Any]]:
        """Run a list method (``query`` by default) and return its rows."""
        namespace = self._namespace(path)
        query_method = getattr(namespace, method)
        if not filters and not options:
            rows = query_method()
        elif not options:
            rows = query_method(filters or [])
        else:
            rows = query_method(filters or [], options)
        return list(rows or [])

    def call(self, path: str, *args: Any, wait: bool = False) -> Any:
        """Call a middleware method positionally.

        ``wait=True`` asks ``pytruenas`` to wait for the job the method starts
        (methods that are not jobs return normally).
        """
        namespace = self._namespace(path)
        if wait:
            return namespace(*args, job=True, _timeout=self.settings.job_timeout)
        return namespace(*args)

    def call_write(self, path: str, *args: Any, wait: bool = False) -> Any:
        """Call a mutating middleware method, failing closed when read-only."""
        runtime.ensure_writes_allowed()
        return self.call(path, *args, wait=wait)

    def wait(self, job_id: int, *, timeout: float | None = None) -> Any:
        """Block until a middleware job finishes and return its result."""
        return self.driver.wait(job_id, timeout=timeout)

    def download(self, method: str, *args: Any) -> bytes:
        """Fetch bytes produced by a middleware download method."""
        return cast(bytes, self.driver.download(method, *args, wait=True))

    def upload(self, data: bytes, method: str, *args: Any, wait: bool = True) -> Any:
        """Upload bytes for a middleware method that consumes them."""
        return self.driver.upload(data, method, *args, wait=wait)

    def close(self) -> None:
        """Close the underlying websocket connection."""
        self.driver.close()


def create_client(settings: Settings) -> TruenasClientHandle:
    """Build and authenticate the production client from validated settings."""
    if settings.local:
        driver = TrueNASClient(timeout=settings.timeout)
    else:
        driver = TrueNASClient(
            settings.url,
            verify=settings.verify_ssl,
            timeout=settings.timeout,
        )
        credentials = Credentials.from_host_credentials(
            username=settings.username,
            api_key=settings.api_key,
        )
        driver.login(credentials)
    return TruenasClientHandle(driver=driver, settings=settings)


def validate_page(limit: int, offset: int, max_rows: int) -> tuple[int, int]:
    """Validate and clamp the limit/offset pair used by paginated list tools."""
    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
        raise ValueError(f"limit: must be >= 1 (got {limit!r})")
    if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
        raise ValueError(f"offset: must be >= 0 (got {offset!r})")
    return min(limit, max_rows), offset


def build_filters(**kwargs: Any) -> list[list[Any]]:
    """Convert keyword args to TrueNAS filter format.

    Example:
        build_filters(name="mypool", status="HEALTHY")
        -> [["name", "=", "mypool"], ["status", "=", "HEALTHY"]]
    """
    filters: list[list[Any]] = []
    for key, value in kwargs.items():
        if value is not None:
            filters.append([key, "=", value])
    return filters


def build_options(
    limit: int | None = None,
    offset: int | None = None,
    order_by: str | list[str] | None = None,
    select: list[str] | None = None,
    count: bool = False,
) -> dict[str, Any]:
    """Build the query options dict for the TrueNAS API."""
    options: dict[str, Any] = {}
    if limit is not None:
        options["limit"] = limit
    if offset is not None:
        options["offset"] = offset
    if order_by is not None:
        options["order_by"] = order_by
    if select is not None:
        options["select"] = select
    if count:
        options["count"] = True
    return options


def build_filter_or(*conditions: list[Any]) -> list[Any]:
    """Build an OR filter from multiple conditions."""
    if not conditions:
        return []
    if len(conditions) == 1:
        return conditions[0]
    result: list[Any] = ["OR"]
    result.extend(conditions)
    return result


def build_filter_and(*conditions: list[Any]) -> list[Any]:
    """Build an AND filter from multiple conditions."""
    if not conditions:
        return []
    if len(conditions) == 1:
        return conditions[0]
    result: list[Any] = ["AND"]
    result.extend(conditions)
    return result


__all__ = [
    "TruenasClientHandle",
    "build_filter_and",
    "build_filter_or",
    "build_filters",
    "build_options",
    "create_client",
    "validate_page",
]
