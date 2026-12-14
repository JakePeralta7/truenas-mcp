"""Tests for application/container tools."""

from __future__ import annotations

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from tests.fakes import call_tool, make_client
from truenas_mcp import runtime
from truenas_mcp.helpers import app


def test_list_apps_returns_envelope() -> None:
    client = make_client(rows={"app": [{"name": "plex"}]})

    result = app.do_list_apps(client, state="RUNNING")

    assert result["items"] == [{"name": "plex"}]
    assert client.calls[0].args[0] == [["state", "=", "RUNNING"]]


def test_list_app_images_queries_image_namespace() -> None:
    client = make_client(responses={"app.image.query": []})
    runtime.set_client(client)

    call_tool("list_app_images", {})

    assert client.calls[0].path == "app.image.query"


def test_get_app_latest_filters_by_name() -> None:
    client = make_client(responses={"app.latest": [{"name": "plex", "version": "1.2"}]})
    runtime.set_client(client)

    call_tool("get_app_latest", {"name": "plex"})

    assert client.calls[0].path == "app.latest"
    assert client.calls[0].args == ([["name", "=", "plex"]], {})


def test_list_outdated_app_images_aggregates_every_app() -> None:
    client = make_client(
        rows={"app": [{"name": "plex"}, {"name": "sonarr"}]},
        responses={"app.outdated_docker_images": ["image:1"]},
    )
    runtime.set_client(client)

    call_tool("list_outdated_app_images", {})

    app_names = [call.args[0] for call in client.calls if call.path == "app.outdated_docker_images"]
    assert app_names == ["plex", "sonarr"]


def test_start_app() -> None:
    client = make_client()
    runtime.set_client(client)

    call_tool("start_app", {"name": "plex"})

    assert client.calls[0].path == "app.start"
    assert client.calls[0].args == ("plex",)


def test_redeploy_app_sends_force_option() -> None:
    client = make_client()
    runtime.set_client(client)

    call_tool("redeploy_app", {"name": "plex", "force": True})

    assert client.calls[0].path == "app.redeploy"
    assert client.calls[0].args == ("plex", {"force": True})


def test_delete_app_requires_confirmation() -> None:
    client = make_client()
    runtime.set_client(client)

    with pytest.raises(ToolError):
        call_tool("delete_app", {"name": "plex"})

    assert client.calls == []


def test_delete_app_sends_remove_data() -> None:
    client = make_client()
    runtime.set_client(client)

    call_tool("delete_app", {"name": "plex", "remove_data": True, "confirm": True})

    assert client.calls[0].path == "app.delete"
    assert client.calls[0].args == ("plex", {"remove_data": True})


def test_app_registry_create_builds_body() -> None:
    client = make_client()
    runtime.set_client(client)

    call_tool(
        "app_registry_create",
        {"url": "ghcr.io", "username": "alice", "password": "token"},
    )

    body = client.calls[0].args[0]
    assert body == {
        "url": "ghcr.io",
        "username": "alice",
        "password": "token",
    }


def test_app_registry_delete_requires_confirmation() -> None:
    runtime.set_client(make_client())
    with pytest.raises(ToolError) as caught:
        call_tool("app_registry_delete", {"id": 1})
    assert "CONFIRMATION_REQUIRED" in str(caught.value)


# --- Direct do_* layer: no MCP registration, no injected client ---


def test_do_get_app_returns_the_row() -> None:
    client = make_client(rows={"app": [{"name": "plex"}]})
    assert app.do_get_app(client, "plex") == {"name": "plex"}


def test_do_get_app_latest_accepts_a_dict_response() -> None:
    client = make_client(responses={"app.latest": {"name": "plex", "version": "1"}})
    assert app.do_get_app_latest(client, "plex") == {"name": "plex", "version": "1"}
    assert client.calls[0].path == "app.latest"


def test_do_list_outdated_app_images_collects_per_app() -> None:
    client = make_client(
        rows={"app": [{"name": "plex"}, {"name": "jellyfin"}]},
        responses={"app.outdated_docker_images": ["img:tag"]},
    )
    assert app.do_list_outdated_app_images(client) == ["img:tag"]
    seen = [c.args for c in client.calls if c.path == "app.outdated_docker_images"]
    assert seen == [("plex",), ("jellyfin",)]


def test_do_start_app_sends_the_name() -> None:
    client = make_client()
    app.do_start_app(client, "plex")
    assert client.calls[0].path == "app.start"
    assert client.calls[0].args == ("plex",)


def test_do_delete_app_requires_confirmation_directly() -> None:
    client = make_client()
    with pytest.raises(runtime.TruenasMcpError) as caught:
        app.do_delete_app(client, "plex")
    assert caught.value.code == "CONFIRMATION_REQUIRED"
    assert client.calls == []


def test_do_app_registry_create_builds_the_body() -> None:
    client = make_client()
    app.do_app_registry_create(client, "https://ghcr.io", username="u", password="p")
    body = client.calls[0].args[0]
    assert client.calls[0].path == "app.registry.create"
    assert body == {"url": "https://ghcr.io", "username": "u", "password": "p"}
