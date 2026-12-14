"""Tests for pool, dataset, snapshot and scrub tools."""

from __future__ import annotations

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from tests.fakes import call_tool, make_client
from truenas_mcp import runtime
from truenas_mcp.helpers import pool
from truenas_mcp.helpers._shared import job_call
from truenas_mcp.runtime import TruenasMcpError


def test_list_pools_returns_page_with_probe_row() -> None:
    client = make_client(rows={"pool": [{"name": "a"}, {"name": "b"}, {"name": "c"}]})

    result = pool.do_list_pools(client, limit=2, offset=0)

    assert result["items"] == [{"name": "a"}, {"name": "b"}]
    assert result["returned_count"] == 2
    assert result["has_more"] is True
    assert result["next_offset"] == 2
    assert result["query_id"]
    call = client.calls[0]
    assert call.path == "pool"
    assert call.args[0] == []
    assert call.args[1] == {"limit": 3, "offset": 0}


def test_list_pools_clamps_limit_to_max_rows() -> None:
    client = make_client(
        max_rows=2,
        rows={"pool": [{"name": str(i)} for i in range(5)]},
    )

    result = pool.do_list_pools(client, limit=50)

    assert result["returned_count"] == 2
    assert result["has_more"] is True
    assert client.calls[0].args[1]["limit"] == 3


def test_list_pools_builds_filters() -> None:
    client = make_client()

    pool.do_list_pools(client, name="tank", status="HEALTHY")

    assert client.calls[0].args[0] == [
        ["name", "=", "tank"],
        ["status", "=", "HEALTHY"],
    ]


def test_get_pool_returns_one() -> None:
    client = make_client(rows={"pool": [{"name": "tank"}]})

    assert pool.do_get_pool(client, "tank") == {"name": "tank"}
    assert client.calls[0].args == ([["name", "=", "tank"]], {"limit": 1})


def test_get_pool_not_found() -> None:
    client = make_client(rows={"pool": []})
    with pytest.raises(TruenasMcpError) as caught:
        pool.do_get_pool(client, "missing")
    assert caught.value.code == "NOT_FOUND"


def test_list_datasets_uppercases_type() -> None:
    client = make_client()
    pool.do_list_datasets(client, type="filesystem")
    assert client.calls[0].args[0] == [["type", "=", "FILESYSTEM"]]


def test_list_snapshots_queries_pool_snapshot() -> None:
    client = make_client()

    pool.do_list_snapshots(client, dataset="tank/data", name="daily")

    assert client.calls[0].path == "pool.snapshot"
    assert client.calls[0].args == (
        [["dataset", "=", "tank/data"], ["name", "=", "daily"]],
        {"limit": 51, "offset": 0},
    )


def test_get_pool_status_resolves_the_numeric_id() -> None:
    client = make_client(
        rows={"pool": [{"id": 5, "name": "tank"}]},
        responses={"pool.get_instance": {"id": 5}},
    )
    runtime.set_client(client)

    call_tool("get_pool_status", {"name": "tank"})

    assert client.calls[-1].path == "pool.get_instance"
    assert client.calls[-1].args == (5,)


def test_list_scrubs_filters_by_numeric_pool_id() -> None:
    client = make_client(rows={"pool": [{"id": 5, "name": "tank"}]})

    pool.do_list_scrubs(client, pool="tank")

    assert client.calls[-1].path == "pool.scrub"
    assert client.calls[-1].args[0] == [["pool", "=", 5]]


def test_get_scrub_filters_by_numeric_pool_id() -> None:
    client = make_client(
        rows={"pool": [{"id": 5, "name": "tank"}], "pool.scrub": [{"id": 1, "pool": 5}]}
    )

    assert pool.do_get_scrub(client, "tank") == {"id": 1, "pool": 5}
    assert client.calls[-1].args[0] == [["pool", "=", 5]]


def test_create_pool_requires_confirmation() -> None:
    runtime.set_client(make_client())
    with pytest.raises(ToolError) as caught:
        call_tool("create_pool", {"name": "tank", "topology": {"data": []}})
    assert "CONFIRMATION_REQUIRED" in str(caught.value)


def test_create_pool_sends_body_and_waits() -> None:
    client = make_client()
    runtime.set_client(client)

    call_tool(
        "create_pool",
        {
            "name": "tank",
            "topology": {"data": [{"type": "MIRROR", "disks": ["ada0", "ada1"]}]},
            "confirm": True,
        },
    )

    call = client.calls[0]
    assert call.kind == "write"
    assert call.path == "pool.create"
    assert call.args == (
        {
            "name": "tank",
            "topology": {"data": [{"type": "MIRROR", "disks": ["ada0", "ada1"]}]},
        },
    )
    assert call.wait is True


def test_delete_pool_sends_name() -> None:
    client = make_client()
    runtime.set_client(client)

    call_tool("delete_pool", {"name": "tank", "confirm": True})

    assert client.calls[0].path == "pool.delete"
    assert client.calls[0].args == ("tank",)


def test_delete_dataset_sends_options() -> None:
    client = make_client()
    runtime.set_client(client)

    call_tool(
        "delete_dataset",
        {"name": "tank/data", "recursive": True, "confirm": True},
    )

    assert client.calls[0].path == "pool.dataset.delete"
    assert client.calls[0].args == (
        "tank/data",
        {"force": False, "recursive": True},
    )


def test_run_pool_scrub_passes_threshold() -> None:
    client = make_client()
    runtime.set_client(client)

    call_tool("run_pool_scrub", {"pool": "tank", "threshold": 20})

    assert client.calls[0].path == "pool.scrub.run"
    assert client.calls[0].args == ("tank", 20)
    assert client.calls[0].wait is False


def test_job_call_reports_job_id_when_not_waiting() -> None:
    client = make_client(responses={"pool.delete": 7})

    result = job_call(client, "pool.delete", "tank", wait=False)

    assert result["job_id"] == 7
    assert result["state"] == "SUBMITTED"


def test_write_is_blocked_in_read_only_mode() -> None:
    client = make_client()
    runtime.set_client(client)
    runtime.set_read_only(True)

    with pytest.raises(ToolError) as caught:
        call_tool("delete_pool", {"name": "tank", "confirm": True})

    assert "READ_ONLY" in str(caught.value)
    assert client.calls == []


# --- Direct do_* layer: no MCP registration, no injected client ---


def test_do_get_pool_status_resolves_the_numeric_id() -> None:
    client = make_client(
        rows={"pool": [{"id": 5, "name": "tank"}]},
        responses={"pool.get_instance": {"id": 5}},
    )
    assert pool.do_get_pool_status(client, "tank") == {"id": 5}
    assert client.calls[-1].path == "pool.get_instance"
    assert client.calls[-1].args == (5,)


def test_do_create_pool_requires_confirmation_directly() -> None:
    client = make_client()
    with pytest.raises(runtime.TruenasMcpError) as caught:
        pool.do_create_pool(client, "tank", {"data": []})
    assert caught.value.code == "CONFIRMATION_REQUIRED"
    assert client.calls == []


def test_do_create_pool_sends_body_and_waits() -> None:
    client = make_client()
    topology = {"data": [{"type": "MIRROR", "disks": ["ada0"]}]}
    pool.do_create_pool(client, "tank", topology, confirm=True)
    call = client.calls[0]
    assert call.path == "pool.create"
    assert call.args == ({"name": "tank", "topology": topology},)
    assert call.wait is True


def test_do_delete_dataset_sends_options() -> None:
    client = make_client()
    pool.do_delete_dataset(client, "tank/data", recursive=True, confirm=True)
    assert client.calls[0].path == "pool.dataset.delete"
    assert client.calls[0].args == ("tank/data", {"force": False, "recursive": True})


def test_do_rollback_snapshot_requires_confirmation_directly() -> None:
    client = make_client()
    with pytest.raises(runtime.TruenasMcpError) as caught:
        pool.do_rollback_snapshot(client, "tank/data@snap")
    assert caught.value.code == "CONFIRMATION_REQUIRED"
    assert client.calls == []
