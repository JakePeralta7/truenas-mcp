"""Test doubles for the TrueNAS client seam (no network, no real driver)."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any

from truenas_mcp import runtime
from truenas_mcp.settings import Settings


@dataclass
class RecordedCall:
    """One call recorded by the fake client."""

    kind: str
    path: str
    args: tuple[Any, ...]
    wait: bool = False
    method: str = "query"


@dataclass
class FakeClient:
    """Implements the ``TruenasClientHandle`` surface used by helpers."""

    settings: Settings
    rows: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    responses: dict[str, Any] = field(default_factory=dict)
    download_data: dict[str, bytes] = field(default_factory=dict)
    calls: list[RecordedCall] = field(default_factory=list)

    def query(
        self,
        path: str,
        filters: list[Any] | None = None,
        options: dict[str, Any] | None = None,
        *,
        method: str = "query",
    ) -> list[dict[str, Any]]:
        self.calls.append(RecordedCall("query", path, (filters, options), method=method))
        return list(self.rows.get(path, []))

    def call(self, path: str, *args: Any, wait: bool = False) -> Any:
        self.calls.append(RecordedCall("call", path, args, wait))
        if path in self.responses:
            return self.responses[path]
        return {}

    def call_write(self, path: str, *args: Any, wait: bool = False) -> Any:
        self.calls.append(RecordedCall("write", path, args, wait))
        if path in self.responses:
            return self.responses[path]
        return {"ok": True}

    def download(self, method: str, *args: Any) -> bytes:
        self.calls.append(RecordedCall("download", method, args))
        return self.download_data.get(method, b"")

    def upload(self, data: bytes, method: str, *args: Any, wait: bool = True) -> Any:
        self.calls.append(RecordedCall("upload", method, (*args, data), wait))
        return self.responses.get(method, {"ok": True})


def make_settings(**overrides: Any) -> Settings:
    """Build Settings with test defaults; pass e.g. ``max_rows=2``."""
    values: dict[str, Any] = {
        "url": "wss://nas.invalid/api/current",
        "api_key": "1-secret-key",
        "username": None,
        "verify_ssl": True,
        "timeout": 30.0,
        "max_rows": 1000,
        "job_timeout": 300.0,
        "local": False,
        "read_only": False,
    }
    values.update(overrides)
    return Settings(**values)


def make_client(**overrides: Any) -> FakeClient:
    """Build a fake client with test settings."""
    rows = overrides.pop("rows", {})
    responses = overrides.pop("responses", {})
    return FakeClient(
        settings=make_settings(**overrides),
        rows=rows,
        responses=responses,
    )


def call_tool(name: str, arguments: dict[str, Any]) -> Any:
    """Invoke a registered MCP tool synchronously (tests only)."""
    return asyncio.run(runtime.mcp.call_tool(name, arguments))
