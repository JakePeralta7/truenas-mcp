"""Tests for system and hardware tools."""

from __future__ import annotations

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from tests.fakes import call_tool, make_client
from truenas_mcp import runtime
from truenas_mcp.helpers import system


def test_get_system_info_calls_system_info() -> None:
    client = make_client(responses={"system.info": {"version": "26.0"}})
    runtime.set_client(client)

    call_tool("get_system_info", {})

    assert client.calls[0].path == "system.info"


def test_get_fips_enabled_reads_the_namespaced_method() -> None:
    client = make_client(responses={"system.security.info.fips_enabled": True})
    runtime.set_client(client)

    call_tool("get_fips_enabled", {})

    assert client.calls[0].path == "system.security.info.fips_enabled"


def test_get_system_security_info_combines_config_and_fips() -> None:
    client = make_client(
        responses={
            "system.security.config": {"id": 1},
            "system.security.info.fips_available": True,
            "system.security.info.fips_enabled": False,
        }
    )
    runtime.set_client(client)

    call_tool("get_system_security_info", {})

    assert [call.path for call in client.calls] == [
        "system.security.config",
        "system.security.info.fips_available",
        "system.security.info.fips_enabled",
    ]


def test_get_boot_environment_uses_a_query() -> None:
    client = make_client(rows={"boot.environment": [{"id": "23.10.2"}]})
    runtime.set_client(client)

    call_tool("get_boot_environment", {"name": "23.10.2"})

    assert client.calls[0].path == "boot.environment"
    assert client.calls[0].args[0] == [["id", "=", "23.10.2"]]


def test_get_disk_info_picks_the_disk_by_name() -> None:
    client = make_client(responses={"device.get_info": {"sda": {"name": "sda", "size": 1}}})
    runtime.set_client(client)

    call_tool("get_disk_info", {"name": "sda"})

    assert client.calls[0].path == "device.get_info"
    assert client.calls[0].args == ({"type": "DISK"},)


def test_get_disk_temperature_alerts_defaults_to_every_disk() -> None:
    client = make_client(
        rows={"disk": [{"name": "sda"}, {"name": "sdb"}]},
        responses={"disk.temperature_alerts": []},
    )
    runtime.set_client(client)

    call_tool("get_disk_temperature_alerts", {})

    assert client.calls[-1].path == "disk.temperature_alerts"
    assert client.calls[-1].args == (["sda", "sdb"],)


def test_list_disks_returns_envelope_and_filters() -> None:
    client = make_client(rows={"disk": [{"name": "ada0"}, {"name": "ada1"}]})

    result = system.do_list_disks(client, name="ada0", limit=1)

    assert result["items"] == [{"name": "ada0"}]
    assert result["has_more"] is True
    assert client.calls[0].args[0] == [["name", "=", "ada0"]]


def test_reboot_requires_confirmation() -> None:
    runtime.set_client(make_client())
    with pytest.raises(ToolError) as caught:
        call_tool("reboot", {"delay": 5})
    assert "CONFIRMATION_REQUIRED" in str(caught.value)


def test_reboot_sends_delay() -> None:
    client = make_client()
    runtime.set_client(client)

    call_tool("reboot", {"delay": 5, "confirm": True})

    assert client.calls[0].path == "system.reboot"
    assert client.calls[0].args == (5,)


def test_update_system_general_sends_properties() -> None:
    client = make_client()
    runtime.set_client(client)

    call_tool("update_system_general", {"properties": {"hostname": "nas"}})

    assert client.calls[0].path == "system.general.update"
    assert client.calls[0].args == ({"hostname": "nas"},)


def test_create_ntp_server_builds_body() -> None:
    client = make_client()
    runtime.set_client(client)

    call_tool("create_ntp_server", {"address": "pool.ntp.org"})

    body = client.calls[0].args[0]
    assert body["address"] == "pool.ntp.org"
    assert body["iburst"] is True


def test_list_system_country_choices_returns_a_mapping() -> None:
    client = make_client(responses={"system.general.country_choices": {"US": "United States"}})
    runtime.set_client(client)

    call_tool("list_system_country_choices", {})

    assert client.calls[0].path == "system.general.country_choices"


# --- Direct do_* layer: no MCP registration, no injected client ---


def test_do_get_system_info_calls_the_middleware() -> None:
    client = make_client(responses={"system.info": {"version": "26.0"}})
    assert system.do_get_system_info(client) == {"version": "26.0"}
    assert client.calls[0].path == "system.info"


def test_do_get_system_security_info_combines_config_and_fips() -> None:
    client = make_client(
        responses={
            "system.security.config": {"id": 1},
            "system.security.info.fips_available": True,
            "system.security.info.fips_enabled": False,
        }
    )
    result = system.do_get_system_security_info(client)
    expected = {"config": {"id": 1}, "fips_available": True, "fips_enabled": False}
    assert result == expected


def test_do_get_disk_info_picks_the_disk_by_name() -> None:
    client = make_client(responses={"device.get_info": {"ada0": {"serial": "XYZ"}}})
    assert system.do_get_disk_info(client, "ada0") == {"serial": "XYZ"}


def test_do_get_disk_temperature_alerts_queries_disks_when_unnamed() -> None:
    client = make_client(
        rows={"disk": [{"name": "ada0"}]},
        responses={"disk.temperature_alerts": [{"disk": "ada0"}]},
    )
    assert system.do_get_disk_temperature_alerts(client) == [{"disk": "ada0"}]
    assert client.calls[-1].args == (["ada0"],)


def test_do_activate_boot_environment_requires_confirmation_directly() -> None:
    client = make_client()
    with pytest.raises(runtime.TruenasMcpError) as caught:
        system.do_activate_boot_environment(client, "23.10.2")
    assert caught.value.code == "CONFIRMATION_REQUIRED"
    assert client.calls == []


def test_do_create_ntp_server_builds_the_body() -> None:
    client = make_client()
    system.do_create_ntp_server(client, "pool.ntp.org")
    body = client.calls[0].args[0]
    assert client.calls[0].path == "system.ntpserver.create"
    assert body["address"] == "pool.ntp.org"
