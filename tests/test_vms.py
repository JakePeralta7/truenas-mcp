"""Tests for virtual machine tools."""

from __future__ import annotations

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from tests.fakes import call_tool, make_client
from truenas_mcp import runtime
from truenas_mcp.helpers import vm


def test_list_vms_returns_envelope() -> None:
    client = make_client(rows={"vm": [{"name": "ubuntu"}]})

    result = vm.do_list_vms(client, status="RUNNING")

    assert result["items"] == [{"name": "ubuntu"}]
    assert client.calls[0].args[0] == [["status", "=", "RUNNING"]]


def test_get_vm_status_resolves_the_numeric_id() -> None:
    client = make_client(
        rows={"vm": [{"id": 3, "name": "ubuntu"}]},
        responses={"vm.status": {"state": "RUNNING"}},
    )
    runtime.set_client(client)

    call_tool("get_vm_status", {"name": "ubuntu"})

    assert client.calls[-1].path == "vm.status"
    assert client.calls[-1].args == (3,)


def test_get_vm_console_returns_the_console_string() -> None:
    client = make_client(
        rows={"vm": [{"id": 3, "name": "ubuntu"}]},
        responses={"vm.get_console": "3_ubuntu"},
    )
    runtime.set_client(client)

    result = call_tool("get_vm_console", {"name": "ubuntu"})

    assert client.calls[-1].path == "vm.get_console"
    assert client.calls[-1].args == (3,)
    assert result.structured_content == {"result": "3_ubuntu"}


def test_list_vm_devices_filters_by_numeric_id() -> None:
    client = make_client(
        rows={"vm": [{"id": 3, "name": "ubuntu"}]},
        responses={"vm.device.query": []},
    )
    runtime.set_client(client)

    call_tool("list_vm_devices", {"name": "ubuntu"})

    assert client.calls[-1].path == "vm.device.query"
    assert client.calls[-1].args == ([["vm", "=", 3]],)


def test_start_vm() -> None:
    client = make_client()
    runtime.set_client(client)

    call_tool("start_vm", {"name": "ubuntu"})

    assert client.calls[0].path == "vm.start"
    assert client.calls[0].args == ("ubuntu",)


def test_stop_vm_requires_confirmation() -> None:
    client = make_client()
    runtime.set_client(client)

    with pytest.raises(ToolError):
        call_tool("stop_vm", {"name": "ubuntu"})

    assert client.calls == []


def test_stop_vm_sends_options() -> None:
    client = make_client()
    runtime.set_client(client)

    call_tool("stop_vm", {"name": "ubuntu", "force": True, "confirm": True})

    assert client.calls[0].path == "vm.stop"
    assert client.calls[0].args == ("ubuntu", {"force": True})


def test_create_vm_builds_body() -> None:
    client = make_client()
    runtime.set_client(client)

    call_tool("create_vm", {"name": "ubuntu", "vcpus": 4, "memory": 4096})

    body = client.calls[0].args[0]
    assert body["name"] == "ubuntu"
    assert body["vcpus"] == 4
    assert body["memory"] == 4096


def test_delete_vm_requires_confirmation() -> None:
    runtime.set_client(make_client())
    with pytest.raises(ToolError) as caught:
        call_tool("delete_vm", {"name": "ubuntu"})
    assert "CONFIRMATION_REQUIRED" in str(caught.value)


def test_vm_device_delete_requires_confirmation() -> None:
    runtime.set_client(make_client())
    with pytest.raises(ToolError) as caught:
        call_tool("vm_device_delete", {"vm": "ubuntu", "device_id": 1})
    assert "CONFIRMATION_REQUIRED" in str(caught.value)


# --- Direct do_* layer: no MCP registration, no injected client ---


def test_do_get_vm_returns_the_row() -> None:
    client = make_client(rows={"vm": [{"name": "ubuntu"}]})
    assert vm.do_get_vm(client, "ubuntu") == {"name": "ubuntu"}
    assert client.calls[0].args[0] == [["name", "=", "ubuntu"]]


def test_do_get_vm_status_resolves_the_numeric_id() -> None:
    client = make_client(
        rows={"vm": [{"id": 3, "name": "ubuntu"}]},
        responses={"vm.status": {"state": "RUNNING"}},
    )
    assert vm.do_get_vm_status(client, "ubuntu") == {"state": "RUNNING"}
    assert client.calls[-1].path == "vm.status"
    assert client.calls[-1].args == (3,)


def test_do_stop_vm_requires_confirmation_directly() -> None:
    client = make_client()
    with pytest.raises(runtime.TruenasMcpError) as caught:
        vm.do_stop_vm(client, "ubuntu")
    assert caught.value.code == "CONFIRMATION_REQUIRED"
    assert client.calls == []


def test_do_create_vm_builds_the_body_with_defaults() -> None:
    client = make_client()
    vm.do_create_vm(client, "ubuntu", vcpus=4, memory=4096)
    body = client.calls[0].args[0]
    assert client.calls[0].path == "vm.create"
    assert body["bootloader"] == "UEFI"
    assert body["vcpus"] == 4


def test_do_vm_device_delete_sends_vm_and_device() -> None:
    client = make_client()
    vm.do_vm_device_delete(client, "ubuntu", 7, confirm=True)
    assert client.calls[0].path == "vm.device.delete"
    assert client.calls[0].args == ("ubuntu", 7)
