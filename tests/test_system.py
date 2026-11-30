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


def test_get_fips_enabled_reads_security_info() -> None:
    client = make_client(responses={"system.security.info": {"fips_enabled": True}})
    runtime.set_client(client)

    call_tool("get_fips_enabled", {})

    assert client.calls[0].path == "system.security.info"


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


def test_list_system_country_choices_returns_list() -> None:
    client = make_client(responses={"system.general.country_choices": [{"code": "US"}]})
    runtime.set_client(client)

    call_tool("list_system_country_choices", {})

    assert client.calls[0].path == "system.general.country_choices"
