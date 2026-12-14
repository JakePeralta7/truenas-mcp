"""Tests for runtime error mapping, redaction and correlation IDs."""

from __future__ import annotations

import logging
import subprocess
import sys
from pathlib import Path

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from truenas_mcp import runtime
from truenas_mcp.runtime import TruenasMcpError

ROOT = Path(__file__).resolve().parents[1]


def test_error_carries_code_and_is_a_tool_error() -> None:
    error = TruenasMcpError("NOT_FOUND", "missing")
    assert isinstance(error, ToolError)
    assert error.code == "NOT_FOUND"
    assert error.message == "missing"
    assert str(error) == "NOT_FOUND: missing"


def test_value_error_is_wrapped() -> None:
    @runtime.truenas_errors
    def fails() -> None:
        raise ValueError("bad limit")

    with pytest.raises(TruenasMcpError) as caught:
        fails()
    assert caught.value.code == "INVALID_INPUT"
    assert "bad limit" in str(caught.value)


def test_file_not_found_is_wrapped() -> None:
    @runtime.truenas_errors
    def fails() -> None:
        raise FileNotFoundError("no pool")

    with pytest.raises(TruenasMcpError) as caught:
        fails()
    assert caught.value.code == "NOT_FOUND"


def test_driver_error_is_wrapped_and_redacted() -> None:
    @runtime.truenas_errors
    def fails() -> None:
        raise RuntimeError("connect failed password=hunter2 to ws://a:b@nas")

    with pytest.raises(TruenasMcpError) as caught:
        fails()
    text = str(caught.value)
    assert caught.value.code == "API_FAILED"
    assert "hunter2" not in text
    assert "[REDACTED]" in text


def test_anticipated_error_is_preserved() -> None:
    sentinel = runtime.TruenasMcpError("CONFIRMATION_REQUIRED", "nope")

    @runtime.truenas_errors
    def fails() -> None:
        raise sentinel

    with pytest.raises(TruenasMcpError) as caught:
        fails()
    assert caught.value is sentinel


def test_require_confirm() -> None:
    runtime.require_confirm(True, "delete_pool")
    with pytest.raises(TruenasMcpError) as caught:
        runtime.require_confirm(False, "delete_pool")
    assert caught.value.code == "CONFIRMATION_REQUIRED"
    assert "confirm=true" in str(caught.value)


def test_correlation_id_is_set_during_call_and_reset_after() -> None:
    @runtime.truenas_errors
    def current() -> str | None:
        return runtime.get_correlation_id()

    cid = current()
    assert cid is not None
    assert len(cid) == 12
    assert runtime.get_correlation_id() is None


def test_sensitive_arguments_are_redacted(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG, logger="truenas_mcp.runtime")

    @runtime.truenas_errors
    def tool(username: str, password: str, data: str) -> str:
        return "ok"

    assert tool("admin", "hunter2", "file contents") == "ok"
    safe_args = next(record.safe_args for record in caplog.records if hasattr(record, "safe_args"))
    assert safe_args["username"] == "admin"
    assert safe_args["password"] == "[REDACTED]"
    assert safe_args["data"] == "[REDACTED]"
    assert "hunter2" not in str(safe_args)


def test_positional_arguments_are_redacted(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG, logger="truenas_mcp.runtime")

    @runtime.truenas_errors
    def tool(username: str, password: str) -> str:
        return "ok"

    tool("admin", "hunter2")
    safe_args = next(record.safe_args for record in caplog.records if hasattr(record, "safe_args"))
    assert safe_args["password"] == "[REDACTED]"


def test_non_secret_arguments_are_kept(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG, logger="truenas_mcp.runtime")

    @runtime.truenas_errors
    def tool(dataset: str, private_key: str) -> str:
        return "ok"

    tool("tank/data", "-----BEGIN KEY-----")
    safe_args = next(record.safe_args for record in caplog.records if hasattr(record, "safe_args"))
    assert safe_args["dataset"] == "tank/data"
    assert safe_args["private_key"] == "[REDACTED]"


def test_correlation_filter_fills_missing_field() -> None:
    record = logging.LogRecord("x", logging.INFO, __file__, 1, "msg", (), None)
    assert runtime._CorrelationFilter().filter(record) is True
    assert record.correlation_id == "init"


def test_ensure_writes_allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runtime, "READ_ONLY_MODE", False)
    runtime.ensure_writes_allowed()

    monkeypatch.setattr(runtime, "READ_ONLY_MODE", True)
    with pytest.raises(TruenasMcpError) as caught:
        runtime.ensure_writes_allowed()
    assert caught.value.code == "READ_ONLY"


def test_fresh_import_defaults_to_read_only_and_blocks_writes() -> None:
    code = (
        "from truenas_mcp import runtime\n"
        "print(runtime.READ_ONLY_MODE)\n"
        "try:\n"
        "    runtime.ensure_writes_allowed()\n"
        "except Exception as exc:\n"
        "    print(getattr(exc, 'code', type(exc).__name__))\n"
        "else:\n"
        "    print('ALLOWED')\n"
    )
    result = subprocess.run(
        [sys.executable, "-B", "-c", code],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip().splitlines() == ["True", "READ_ONLY"]


def test_get_client_fails_closed() -> None:
    runtime.set_client(None)
    with pytest.raises(TruenasMcpError) as caught:
        runtime.get_client()
    assert caught.value.code == "CONFIG_ERROR"
