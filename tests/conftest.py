"""Shared test fixtures: register writes once and clear the injected client."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from truenas_mcp import helpers, runtime


@pytest.fixture(scope="session", autouse=True)
def register_write_tools() -> None:
    """Register write tools for the whole test session."""
    helpers.register_writes()


@pytest.fixture(autouse=True)
def clear_client() -> Iterator[None]:
    """Never leak an injected client between tests."""
    runtime.set_client(None)
    runtime.set_read_only(False)
    yield
    runtime.set_client(None)
    runtime.set_read_only(False)
