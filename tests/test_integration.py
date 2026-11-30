"""Live read-only checks. Skipped unless TRUENAS_INTEGRATION=1.

Run with a reachable appliance and a least-privilege API key::

    $env:TRUENAS_URL = "wss://nas.example.com/api/current"
    $env:TRUENAS_API_KEY = "..."
    $env:TRUENAS_INTEGRATION = "1"
    uv run pytest -q -m integration

The parametrized sweep calls every argument-free read tool once. It exists
because the MCP SDK rejects a tool whose return value contradicts its declared
return type with a bare ``UnexpectedToolError``, which is invisible in unit
tests that only assert on the recorded middleware call.

No write tool is exercised here; write checks belong to a dedicated test
appliance and are intentionally opt-in.
"""

from __future__ import annotations

import asyncio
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


_NO_ARG_READ_TOOLS = [
    "get_fips_available",
    "get_fips_enabled",
    "get_ipmi_status",
    "get_next_gid",
    "get_next_uid",
    "get_nfs_config",
    "get_smb_config",
    "get_smb_presets",
    "get_system_general_config",
    "get_system_info",
    "get_system_security_config",
    "get_system_security_info",
    "get_vm_available_memory",
    "has_local_administrator_set_up",
    "list_acl_templates",
    "list_app_categories",
    "list_app_certificate_choices",
    "list_app_gpu_choices",
    "list_app_images",
    "list_app_ip_choices",
    "list_app_ix_volumes",
    "list_app_registries",
    "list_app_used_ports",
    "list_available_apps",
    "list_boot_environments",
    "list_certificate_acme_server_choices",
    "list_certificate_country_choices",
    "list_certificate_ec_curve_choices",
    "list_certificate_extended_key_usage_choices",
    "list_certificates",
    "list_datasets",
    "list_disks",
    "list_groups",
    "list_interfaces",
    "list_nfs_bindip_choices",
    "list_nfs_shares",
    "list_ntp_servers",
    "list_outdated_app_images",
    "list_pools",
    "list_smb_bindip_choices",
    "list_smb_shares",
    "list_smb_unixcharset_choices",
    "list_snapshot_tasks",
    "list_snapshots",
    "list_system_country_choices",
    "list_user_shell_choices",
    "list_users",
    "list_vm_bootloader_ovmf_choices",
    "list_vm_cpu_model_choices",
    "list_vm_guest_architecture_choices",
    "list_vm_resolution_choices",
    "list_vms",
]


@pytest.mark.parametrize("tool", _NO_ARG_READ_TOOLS)
def test_argument_free_read_tool_succeeds(client, tool: str) -> None:
    """Every no-argument read tool must return a value matching its annotation."""
    asyncio.run(runtime.mcp.call_tool(tool, {}))


def test_named_read_tools_follow_the_numeric_id_api(client) -> None:
    pools = pool.do_list_pools(client, limit=1)["items"]
    if not pools:
        pytest.skip("no pools on the appliance")
    name = pools[0]["name"]

    assert asyncio.run(runtime.mcp.call_tool("get_pool_status", {"name": name}))
    assert asyncio.run(runtime.mcp.call_tool("get_scrub", {"pool": name}))
    asyncio.run(runtime.mcp.call_tool("list_scrubs", {"pool": name}))
    asyncio.run(runtime.mcp.call_tool("get_acl_template_by_path", {"path": f"/mnt/{name}"}))

    vms = vm.do_list_vms(client, limit=1)["items"]
    if vms:
        vm_name = vms[0]["name"]
        assert asyncio.run(runtime.mcp.call_tool("get_vm_status", {"name": vm_name}))
        asyncio.run(runtime.mcp.call_tool("get_vm_console", {"name": vm_name}))
        asyncio.run(runtime.mcp.call_tool("list_vm_devices", {"name": vm_name}))

    disks = system.do_list_disks(client, limit=1)["items"]
    if disks:
        disk_name = disks[0]["name"]
        assert asyncio.run(runtime.mcp.call_tool("get_disk_info", {"name": disk_name}))

    shares = sharing.do_list_smb_shares(client, limit=1)["items"]
    if shares:
        share_name = shares[0]["name"]
        assert asyncio.run(runtime.mcp.call_tool("get_smb_acl", {"share_name": share_name}))
