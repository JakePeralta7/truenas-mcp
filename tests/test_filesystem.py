"""Tests for filesystem tools."""

from __future__ import annotations

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from tests.fakes import call_tool, make_client
from truenas_mcp import runtime
from truenas_mcp.helpers import filesystem


def test_read_file_uses_download_and_decodes() -> None:
    client = make_client()
    client.download_data["filesystem.get"] = b"hello\n"
    runtime.set_client(client)

    call_tool("read_file", {"path": "/mnt/tank/hello.txt"})

    assert client.calls[0].kind == "download"
    assert client.calls[0].path == "filesystem.get"


def test_read_file_rejects_large_file() -> None:
    client = make_client()
    client.download_data["filesystem.get"] = b"x" * 10
    runtime.set_client(client)

    with pytest.raises(ToolError) as caught:
        call_tool("read_file", {"path": "/mnt/tank/big.txt", "max_bytes": 5})

    assert "FILE_TOO_LARGE" in str(caught.value)


def test_write_file_requires_confirmation() -> None:
    client = make_client()
    runtime.set_client(client)

    with pytest.raises(ToolError):
        call_tool("write_file", {"path": "/mnt/tank/a.txt", "data": "x"})

    assert client.calls == []


def test_write_file_uploads_data() -> None:
    client = make_client()
    runtime.set_client(client)

    call_tool(
        "write_file",
        {"path": "/mnt/tank/a.txt", "data": "hello", "confirm": True},
    )

    call = client.calls[0]
    assert call.kind == "upload"
    assert call.path == "filesystem.put"
    assert call.args[0] == "/mnt/tank/a.txt"
    assert call.args[1]["mode"] == "w"
    assert call.args[2] == b"hello"


def test_list_directory_passes_options() -> None:
    client = make_client(responses={"filesystem.listdir": []})
    runtime.set_client(client)

    call_tool(
        "list_directory",
        {"path": "/mnt/tank", "options": {"select": ["name"]}},
    )

    assert client.calls[0].path == "filesystem.listdir"
    assert client.calls[0].args == ("/mnt/tank", [], {"select": ["name"]})


def test_get_acl_passes_simplified_and_resolve_ids() -> None:
    client = make_client()
    runtime.set_client(client)

    call_tool(
        "get_acl",
        {"path": "/mnt/tank", "simplified": False, "resolve_ids": True},
    )

    assert client.calls[0].args == ("/mnt/tank", False, True)


def test_get_acl_template_resolves_the_numeric_id() -> None:
    client = make_client(rows={"filesystem.acltemplate": [{"id": 7, "name": "NFS4_OPEN"}]})
    runtime.set_client(client)

    call_tool("get_acl_template", {"name": "NFS4_OPEN"})

    assert client.calls[-1].path == "filesystem.acltemplate.get_instance"
    assert client.calls[-1].args == (7,)


def test_get_acl_template_by_path_sends_a_payload() -> None:
    client = make_client(responses={"filesystem.acltemplate.by_path": [{"name": "NFS4_OPEN"}]})
    runtime.set_client(client)

    result = call_tool("get_acl_template_by_path", {"path": "/mnt/tank"})

    assert client.calls[0].path == "filesystem.acltemplate.by_path"
    assert client.calls[0].args == ({"path": "/mnt/tank"},)
    assert result.structured_content == {"result": [{"name": "NFS4_OPEN"}]}


def test_stat_is_available_in_read_only_mode() -> None:
    client = make_client(responses={"filesystem.stat": {"size": 1}})
    runtime.set_client(client)
    runtime.set_read_only(True)

    call_tool("stat", {"path": "/mnt/tank/a.txt"})

    assert client.calls[0].path == "filesystem.stat"


def test_get_acl_is_read_only() -> None:
    client = make_client()
    runtime.set_client(client)
    runtime.set_read_only(True)

    call_tool("get_acl", {"path": "/mnt/tank"})

    assert client.calls[0].path == "filesystem.getacl"


def test_mkdir_sends_options() -> None:
    client = make_client()
    runtime.set_client(client)

    call_tool("mkdir", {"path": "/mnt/tank/new", "mode": 493})

    assert client.calls[0].path == "filesystem.mkdir"
    assert client.calls[0].args == (
        "/mnt/tank/new",
        {"mode": 493, "parents": True},
    )


def test_delete_acl_template_requires_confirmation() -> None:
    runtime.set_client(make_client())
    with pytest.raises(ToolError) as caught:
        call_tool("delete_acl_template", {"name": "default"})
    assert "CONFIRMATION_REQUIRED" in str(caught.value)


# --- Direct do_* layer: no MCP registration, no injected client ---


def test_do_read_file_uses_download_and_decodes() -> None:
    client = make_client()
    client.download_data["filesystem.get"] = b"hello\n"
    assert filesystem.do_read_file(client, "/mnt/tank/hello.txt") == "hello\n"
    assert client.calls[0].kind == "download"
    assert client.calls[0].path == "filesystem.get"


def test_do_write_file_requires_confirmation_directly() -> None:
    client = make_client()
    with pytest.raises(runtime.TruenasMcpError) as caught:
        filesystem.do_write_file(client, "/mnt/tank/a.txt", "x")
    assert caught.value.code == "CONFIRMATION_REQUIRED"
    assert client.calls == []


def test_do_get_acl_template_resolves_the_numeric_id() -> None:
    client = make_client(
        rows={"filesystem.acltemplate": [{"id": 7, "name": "NFS4_OPEN"}]},
        responses={"filesystem.acltemplate.get_instance": {"id": 7}},
    )
    assert filesystem.do_get_acl_template(client, "NFS4_OPEN") == {"id": 7}
    assert client.calls[-1].path == "filesystem.acltemplate.get_instance"
    assert client.calls[-1].args == (7,)


def test_do_chown_requires_confirmation_directly() -> None:
    client = make_client()
    with pytest.raises(runtime.TruenasMcpError) as caught:
        filesystem.do_chown(client, "/mnt/tank/a.txt", uid=1000)
    assert caught.value.code == "CONFIRMATION_REQUIRED"
    assert client.calls == []


def test_do_set_permissions_sends_mode_and_recursion() -> None:
    client = make_client()
    filesystem.do_set_permissions(client, "/mnt/tank/a.txt", 0o640, confirm=True)
    assert client.calls[0].path == "filesystem.setperm"
    expected = ("/mnt/tank/a.txt", {"mode": 0o640, "recursive": False})
    assert client.calls[0].args == expected
