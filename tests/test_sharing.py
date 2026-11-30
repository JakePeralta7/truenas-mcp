"""Tests for SMB and NFS sharing tools."""

from __future__ import annotations

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from tests.fakes import call_tool, make_client
from truenas_mcp import runtime
from truenas_mcp.helpers import sharing


def test_list_smb_shares_returns_envelope() -> None:
    client = make_client(rows={"sharing.smb": [{"name": "media"}]})

    result = sharing.do_list_smb_shares(client, name="media")

    assert result["items"] == [{"name": "media"}]
    assert result["has_more"] is False
    assert client.calls[0].args[0] == [["name", "=", "media"]]


def test_get_smb_share_not_found() -> None:
    client = make_client(rows={"sharing.smb": []})
    runtime.set_client(client)
    with pytest.raises(ToolError) as caught:
        call_tool("get_smb_share", {"name": "missing"})
    assert "NOT_FOUND" in str(caught.value)


def test_get_smb_acl_sends_the_share_name() -> None:
    client = make_client()
    runtime.set_client(client)

    call_tool("get_smb_acl", {"share_name": "media"})

    assert client.calls[0].path == "sharing.smb.getacl"
    assert client.calls[0].args == ({"share_name": "media"},)


def test_get_nfs_share_not_found() -> None:
    client = make_client(rows={"sharing.nfs": []})
    runtime.set_client(client)

    with pytest.raises(ToolError) as caught:
        call_tool("get_nfs_share", {"id": 99})

    assert "NOT_FOUND" in str(caught.value)


def test_create_nfs_share_requires_networks() -> None:
    runtime.set_client(make_client())
    with pytest.raises(ToolError) as caught:
        call_tool("create_nfs_share", {"paths": ["/mnt/tank/data"], "networks": []})
    assert "networks" in str(caught.value)


def test_create_nfs_share_builds_body() -> None:
    client = make_client()
    runtime.set_client(client)

    call_tool(
        "create_nfs_share",
        {
            "paths": ["/mnt/tank/data"],
            "networks": ["192.168.1.0/24"],
            "ro": True,
        },
    )

    body = client.calls[0].args[0]
    assert body["paths"] == ["/mnt/tank/data"]
    assert body["networks"] == ["192.168.1.0/24"]
    assert body["ro"] is True
    assert body["security"] == ["sys"]


def test_update_smb_share_sends_properties() -> None:
    client = make_client()
    runtime.set_client(client)

    call_tool(
        "update_smb_share",
        {"name": "media", "properties": {"comment": "updated"}},
    )

    assert client.calls[0].path == "sharing.smb.update"
    assert client.calls[0].args == ("media", {"comment": "updated"})


def test_delete_smb_share_requires_confirmation() -> None:
    client = make_client()
    runtime.set_client(client)

    with pytest.raises(ToolError):
        call_tool("delete_smb_share", {"name": "media"})

    assert client.calls == []


def test_delete_smb_share_sends_name() -> None:
    client = make_client()
    runtime.set_client(client)

    call_tool("delete_smb_share", {"name": "media", "confirm": True})

    assert client.calls[0].path == "sharing.smb.delete"
    assert client.calls[0].args == ("media",)


def test_list_nfs_shares_filters_by_id() -> None:
    client = make_client()

    sharing.do_list_nfs_shares(client, id=3)

    assert client.calls[0].args[0] == [["id", "=", 3]]
