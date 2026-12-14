"""Tests for user and group tools."""

from __future__ import annotations

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from tests.fakes import call_tool, make_client
from truenas_mcp import runtime
from truenas_mcp.helpers import user


def test_list_users_returns_envelope_and_filters() -> None:
    client = make_client(rows={"user": [{"username": "root"}]})

    result = user.do_list_users(client, username="root", builtin=True)

    assert result["items"] == [{"username": "root"}]
    assert client.calls[0].args[0] == [
        ["username", "=", "root"],
        ["builtin", "=", True],
    ]


def test_get_next_uid() -> None:
    client = make_client(responses={"user.get_next_uid": 3000})
    runtime.set_client(client)

    call_tool("get_next_uid", {})

    assert client.calls[0].path == "user.get_next_uid"


def test_create_user_builds_body() -> None:
    client = make_client()
    runtime.set_client(client)

    call_tool(
        "create_user",
        {"username": "alice", "full_name": "Alice", "password": "s3cret"},
    )

    body = client.calls[0].args[0]
    assert body["username"] == "alice"
    assert body["password"] == "s3cret"
    assert body["locked"] is False


def test_delete_user_requires_confirmation() -> None:
    runtime.set_client(make_client())
    with pytest.raises(ToolError) as caught:
        call_tool("delete_user", {"username": "alice"})
    assert "CONFIRMATION_REQUIRED" in str(caught.value)


def test_set_user_password_requires_confirmation() -> None:
    client = make_client()
    runtime.set_client(client)

    with pytest.raises(ToolError):
        call_tool("set_user_password", {"username": "alice", "password": "new"})

    assert client.calls == []


def test_set_user_password_sends_values() -> None:
    client = make_client()
    runtime.set_client(client)

    call_tool(
        "set_user_password",
        {"username": "alice", "password": "new", "confirm": True},
    )

    assert client.calls[0].path == "user.set_password"
    assert client.calls[0].args == ("alice", "new")


def test_group_has_password_enabled_user_resolves_the_gid() -> None:
    client = make_client(
        rows={"group": [{"id": 41, "gid": 0, "name": "root"}]},
        responses={"group.has_password_enabled_user": True},
    )
    runtime.set_client(client)

    call_tool("group_has_password_enabled_user", {"name": "root"})

    assert client.calls[-1].path == "group.has_password_enabled_user"
    assert client.calls[-1].args == ([0],)


def test_list_groups_returns_envelope() -> None:
    client = make_client(rows={"group": [{"name": "wheel"}]})

    result = user.do_list_groups(client)

    assert result["items"] == [{"name": "wheel"}]
    assert set(result) == {
        "items",
        "returned_count",
        "has_more",
        "next_offset",
        "query_id",
    }


# --- Direct do_* layer: no MCP registration, no injected client ---


def test_do_get_user_returns_the_row() -> None:
    client = make_client(rows={"user": [{"username": "root"}]})
    assert user.do_get_user(client, "root") == {"username": "root"}
    assert client.calls[0].args[0] == [["username", "=", "root"]]


def test_do_get_next_uid_calls_the_middleware() -> None:
    client = make_client(responses={"user.get_next_uid": 1005})
    assert user.do_get_next_uid(client) == 1005
    assert client.calls[0].path == "user.get_next_uid"


def test_do_group_has_password_enabled_user_resolves_the_gid() -> None:
    client = make_client(
        rows={"group": [{"name": "wheel", "gid": 0}]},
        responses={"group.has_password_enabled_user": True},
    )
    assert user.do_group_has_password_enabled_user(client, "wheel") is True
    assert client.calls[-1].path == "group.has_password_enabled_user"
    assert client.calls[-1].args == ([0],)


def test_do_create_user_builds_the_body() -> None:
    client = make_client()
    user.do_create_user(client, "alice", "Alice", "pw", email="a@example.com")
    body = client.calls[0].args[0]
    assert client.calls[0].path == "user.create"
    assert body["username"] == "alice"
    assert body["shell"] == "/bin/sh"
    assert body["email"] == "a@example.com"


def test_do_delete_user_requires_confirmation_directly() -> None:
    client = make_client()
    with pytest.raises(runtime.TruenasMcpError) as caught:
        user.do_delete_user(client, "alice")
    assert caught.value.code == "CONFIRMATION_REQUIRED"
    assert client.calls == []


def test_do_set_user_password_sends_username_and_password() -> None:
    client = make_client()
    user.do_set_user_password(client, "alice", "new-pw", confirm=True)
    assert client.calls[0].path == "user.set_password"
    assert client.calls[0].args == ("alice", "new-pw")
