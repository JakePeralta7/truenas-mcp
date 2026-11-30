"""Tests for the client wrapper and query helpers."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any

import pytest

from tests.fakes import make_settings
from truenas_mcp import runtime
from truenas_mcp.client import (
    TruenasClientHandle,
    build_filter_and,
    build_filter_or,
    build_filters,
    build_options,
    create_client,
    validate_page,
)


@dataclass
class RecordingNamespace:
    result: Any = None
    calls: list[tuple[tuple[Any, ...], dict[str, Any]]] = field(default_factory=list)

    def query(self, *args: Any) -> Any:
        self.calls.append((args, {}))
        return self.result

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        self.calls.append((args, kwargs))
        return self.result


def handle_with(namespace: Any, **settings: Any) -> tuple[TruenasClientHandle, Any]:
    driver = SimpleNamespace(api=namespace)
    return TruenasClientHandle(driver=driver, settings=make_settings(**settings)), driver


# --- Filters and options ---------------------------------------------------


def test_build_filters() -> None:
    assert build_filters(name="test", status="active") == [
        ["name", "=", "test"],
        ["status", "=", "active"],
    ]
    assert build_filters(name="test", status=None) == [["name", "=", "test"]]
    assert build_filters() == []


def test_build_options() -> None:
    assert build_options(limit=10, offset=5) == {"limit": 10, "offset": 5}
    assert build_options(order_by="name") == {"order_by": "name"}
    assert build_options(select=["id"]) == {"select": ["id"]}
    assert build_options(count=True) == {"count": True}
    assert build_options() == {}


def test_build_filter_or() -> None:
    assert build_filter_or() == []
    assert build_filter_or(["name", "=", "a"]) == ["name", "=", "a"]
    assert build_filter_or(["name", "=", "a"], ["name", "=", "b"]) == [
        "OR",
        ["name", "=", "a"],
        ["name", "=", "b"],
    ]


def test_build_filter_and() -> None:
    assert build_filter_and() == []
    assert build_filter_and(["name", "=", "a"]) == ["name", "=", "a"]
    assert build_filter_and(["name", "=", "a"], ["status", "=", "active"]) == [
        "AND",
        ["name", "=", "a"],
        ["status", "=", "active"],
    ]


def test_validate_page_clamps_to_cap() -> None:
    assert validate_page(50, 0, 10) == (10, 0)
    assert validate_page(5, 20, 10) == (5, 20)


@pytest.mark.parametrize(
    ("limit", "offset"),
    [(0, 0), (-1, 0), (5, -1), (True, 0), (5, False)],
)
def test_validate_page_rejects_invalid(limit: object, offset: object) -> None:
    with pytest.raises(ValueError):
        validate_page(limit, offset, 100)  # type: ignore[arg-type]


# --- Handle call conventions ----------------------------------------------


def test_query_passes_filters_and_options_positionally() -> None:
    namespace = RecordingNamespace(result=[{"name": "tank"}])
    handle, _ = handle_with(SimpleNamespace(pool=namespace))

    rows = handle.query("pool", [["name", "=", "tank"]], {"limit": 1})

    assert rows == [{"name": "tank"}]
    assert namespace.calls == [(([["name", "=", "tank"]], {"limit": 1}), {})]


def test_query_without_arguments_uses_no_arg_call() -> None:
    namespace = RecordingNamespace(result=[])
    handle, _ = handle_with(SimpleNamespace(pool=namespace))

    assert handle.query("pool") == []
    assert namespace.calls == [((), {})]


def test_nested_namespace_is_resolved() -> None:
    dataset = RecordingNamespace(result=[])
    handle, _ = handle_with(SimpleNamespace(pool=SimpleNamespace(dataset=dataset)))

    handle.query("pool.dataset")
    assert dataset.calls == [((), {})]


def test_query_can_use_a_dedicated_list_method() -> None:
    snapshot_query = RecordingNamespace(result=[{"name": "snap"}])
    handle, _ = handle_with(
        SimpleNamespace(
            pool=SimpleNamespace(dataset=SimpleNamespace(snapshot_query=snapshot_query))
        )
    )

    rows = handle.query("pool.dataset", method="snapshot_query")

    assert rows == [{"name": "snap"}]
    assert snapshot_query.calls == [((), {})]


def test_call_with_wait_requests_the_job() -> None:
    namespace = RecordingNamespace(result={"ok": True})
    handle, _ = handle_with(
        SimpleNamespace(pool=SimpleNamespace(create=namespace)), job_timeout=42.0
    )

    handle.call("pool.create", {"name": "tank"}, wait=True)

    assert namespace.calls == [(({"name": "tank"},), {"job": True, "_timeout": 42.0})]


def test_call_without_wait_uses_plain_positional_call() -> None:
    namespace = RecordingNamespace(result=7)
    handle, _ = handle_with(SimpleNamespace(pool=SimpleNamespace(delete=namespace)))

    assert handle.call("pool.delete", "tank") == 7
    assert namespace.calls == [(("tank",), {})]


def test_read_only_blocks_writes(monkeypatch: pytest.MonkeyPatch) -> None:
    namespace = RecordingNamespace(result={"ok": True})
    handle, _ = handle_with(SimpleNamespace(pool=namespace))

    monkeypatch.setattr(runtime, "READ_ONLY_MODE", True)
    with pytest.raises(runtime.TruenasMcpError) as caught:
        handle.call_write("pool.delete", "tank")

    assert caught.value.code == "READ_ONLY"
    assert namespace.calls == []


def test_create_client_passes_timeout_and_logs_in(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}

    class FakeDriver:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            captured["args"] = args
            captured["kwargs"] = kwargs

        def login(self, credentials: Any) -> None:
            captured["login"] = credentials

    monkeypatch.setattr("truenas_mcp.client.TrueNASClient", FakeDriver)
    monkeypatch.setattr(
        "truenas_mcp.client.Credentials.from_host_credentials",
        lambda **kwargs: ("creds", kwargs),
    )
    settings = make_settings(url="wss://nas/api/current", timeout=12.0)

    handle = create_client(settings)

    assert handle.settings is settings
    assert captured["args"] == ("wss://nas/api/current",)
    assert captured["kwargs"]["verify"] is True
    assert captured["kwargs"]["timeout"] == 12.0
    assert captured["login"] == (
        "creds",
        {"username": None, "api_key": "1-secret-key"},
    )


def test_local_client_skips_login(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}

    class FakeDriver:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            captured["args"] = args
            captured["kwargs"] = kwargs

        def login(self, credentials: Any) -> None:  # pragma: no cover - must not run
            raise AssertionError("local mode must not log in")

    monkeypatch.setattr("truenas_mcp.client.TrueNASClient", FakeDriver)
    settings = make_settings(local=True, url=None, api_key=None)

    create_client(settings)

    assert captured["args"] == ()
    assert captured["kwargs"] == {"timeout": 30.0}
