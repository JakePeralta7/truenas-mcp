"""Live read-only checks. Skipped unless TRUENAS_INTEGRATION=1.

Run with a reachable appliance and a least-privilege API key::

    $env:TRUENAS_URL = "wss://nas.example.com/api/current"
    $env:TRUENAS_API_KEY = "..."
    $env:TRUENAS_INTEGRATION = "1"
    uv run pytest -q -m integration

No write tool is exercised here; write checks belong to a dedicated test
appliance and are intentionally opt-in.
"""

from __future__ import annotations

import os

import pytest

from truenas_mcp import runtime
from truenas_mcp.client import create_client
from truenas_mcp.helpers import app, pool, sharing, system, user, vm
from truenas_mcp.server import load_settings

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not os.getenv("TRUENAS_INTEGRATION"),
        reason="set TRUENAS_INTEGRATION=1 and TRUENAS_URL/TRUENAS_API_KEY",
    ),
]


@pytest.fixture(scope="module")
def client():
    handle = create_client(load_settings())
    runtime.set_client(handle)
    try:
        yield handle
    finally:
        runtime.set_client(None)
        handle.close()


def _assert_envelope(result: dict) -> None:
    assert isinstance(result["items"], list)
    assert result["returned_count"] == len(result["items"])
    assert isinstance(result["has_more"], bool)
    assert result["query_id"]


def test_system_info(client) -> None:
    info = runtime.get_client().call("system.info")
    assert isinstance(info, dict)


def test_list_pools(client) -> None:
    _assert_envelope(pool.do_list_pools(client, limit=5))


def test_list_datasets(client) -> None:
    _assert_envelope(pool.do_list_datasets(client, limit=5))


def test_list_disks(client) -> None:
    _assert_envelope(system.do_list_disks(client, limit=5))


def test_list_interfaces(client) -> None:
    _assert_envelope(system.do_list_interfaces(client, limit=5))


def test_list_smb_shares(client) -> None:
    _assert_envelope(sharing.do_list_smb_shares(client, limit=5))


def test_list_nfs_shares(client) -> None:
    _assert_envelope(sharing.do_list_nfs_shares(client, limit=5))


def test_list_users(client) -> None:
    _assert_envelope(user.do_list_users(client, limit=5))


def test_list_vms(client) -> None:
    _assert_envelope(vm.do_list_vms(client, limit=5))


def test_list_apps(client) -> None:
    _assert_envelope(app.do_list_apps(client, limit=5))
