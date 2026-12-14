"""Pool, dataset, snapshot and scrub management tools."""

from __future__ import annotations

from typing import Any

from truenas_mcp import runtime
from truenas_mcp.client import (
    TruenasClientHandle,
    build_filters,
    validate_page,
)
from truenas_mcp.helpers._shared import job_call, one, paged, resolve_id
from truenas_mcp.results import ListResult, WriteResult
from truenas_mcp.schema import (
    Confirm,
    DatasetName,
    Id,
    Limit,
    Name,
    Offset,
    PoolName,
    Properties,
    SnapshotName,
    Wait,
)

# --- Pools -----------------------------------------------------------------


def do_list_pools(
    client: TruenasClientHandle,
    *,
    name: str | None = None,
    status: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> ListResult:
    return paged(
        client,
        "pool",
        filters=build_filters(name=name, status=status),
        limit=limit,
        offset=offset,
    )


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_pools(
    name: Name | None = None,
    status: str | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> ListResult:
    """List storage pools (paginated)."""
    return do_list_pools(runtime.get_client(), name=name, status=status, limit=limit, offset=offset)


def do_get_pool(client: TruenasClientHandle, name: str) -> dict[str, Any]:
    return one(client, "pool", build_filters(name=name), f"Pool {name!r}")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_pool(name: PoolName) -> dict[str, Any]:
    """Get one pool by name."""
    return do_get_pool(runtime.get_client(), name)


def do_get_pool_status(client: TruenasClientHandle, name: PoolName) -> dict[str, Any]:
    pool_id = resolve_id(client, "pool", build_filters(name=name), f"Pool {name!r}")
    return client.call("pool.get_instance", pool_id)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_pool_status(name: PoolName) -> dict[str, Any]:
    """Get pool health and vdev topology."""
    return do_get_pool_status(runtime.get_client(), name=name)


# --- Datasets --------------------------------------------------------------


def do_list_datasets(
    client: TruenasClientHandle,
    *,
    pool: str | None = None,
    name: str | None = None,
    type: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> ListResult:
    # TrueNAS expects uppercase dataset type values.
    type_upper = type.upper() if type else None
    return paged(
        client,
        "pool.dataset",
        filters=build_filters(pool=pool, name=name, type=type_upper),
        limit=limit,
        offset=offset,
    )


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_datasets(
    pool: PoolName | None = None,
    name: DatasetName | None = None,
    type: str | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> ListResult:
    """List datasets (paginated)."""
    return do_list_datasets(
        runtime.get_client(),
        pool=pool,
        name=name,
        type=type,
        limit=limit,
        offset=offset,
    )


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_dataset(name: DatasetName) -> dict[str, Any]:
    """Get one dataset by full name."""
    return do_get_dataset(runtime.get_client(), name)


def do_get_dataset(client: TruenasClientHandle, name: str) -> dict[str, Any]:
    return one(
        client,
        "pool.dataset",
        build_filters(name=name),
        f"Dataset {name!r}",
    )


# --- Snapshots -------------------------------------------------------------


def do_list_snapshots(
    client: TruenasClientHandle,
    *,
    dataset: str | None = None,
    name: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> ListResult:
    limit, offset = validate_page(limit, offset, client.settings.max_rows)
    # ``pool.snapshot`` is filterable and replaces the removed
    # ``pool.dataset.snapshot_query`` in TrueNAS 27.
    return paged(
        client,
        "pool.snapshot",
        filters=build_filters(dataset=dataset, name=name),
        limit=limit,
        offset=offset,
    )


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_snapshots(
    dataset: DatasetName | None = None,
    name: Name | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> ListResult:
    """List ZFS snapshots (paginated)."""
    return do_list_snapshots(
        runtime.get_client(),
        dataset=dataset,
        name=name,
        limit=limit,
        offset=offset,
    )


def do_list_snapshot_tasks(
    client: TruenasClientHandle,
    *,
    pool: str | None = None,
    enabled: bool | None = None,
    limit: int = 50,
    offset: int = 0,
) -> ListResult:
    # Periodic snapshot tasks filter by their dataset field.
    return paged(
        client,
        "pool.snapshottask",
        filters=build_filters(dataset=pool, enabled=enabled),
        limit=limit,
        offset=offset,
    )


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_snapshot_tasks(
    pool: PoolName | None = None,
    enabled: bool | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> ListResult:
    """List periodic snapshot tasks (paginated)."""
    return do_list_snapshot_tasks(
        runtime.get_client(), pool=pool, enabled=enabled, limit=limit, offset=offset
    )


# --- Scrubs ----------------------------------------------------------------


def do_list_scrubs(
    client: TruenasClientHandle,
    *,
    pool: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> ListResult:
    filters: list[Any] = []
    if pool is not None:
        # ``pool.scrub.pool`` is the numeric pool id, not the pool name.
        filters = build_filters(
            pool=resolve_id(client, "pool", build_filters(name=pool), f"Pool {pool!r}")
        )
    return paged(
        client,
        "pool.scrub",
        filters=filters,
        limit=limit,
        offset=offset,
    )


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_scrubs(
    pool: PoolName | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> ListResult:
    """List scrub tasks (paginated)."""
    return do_list_scrubs(runtime.get_client(), pool=pool, limit=limit, offset=offset)


def do_get_scrub(client: TruenasClientHandle, pool: str) -> dict[str, Any]:
    pool_id = resolve_id(client, "pool", build_filters(name=pool), f"Pool {pool!r}")
    return one(
        client,
        "pool.scrub",
        build_filters(pool=pool_id),
        f"Scrub for pool {pool!r}",
    )


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_scrub(pool: PoolName) -> dict[str, Any]:
    """Get the scrub task for one pool."""
    return do_get_scrub(runtime.get_client(), pool)


# --- Pool writes -----------------------------------------------------------


def do_create_pool(
    client: TruenasClientHandle,
    name: PoolName,
    topology: dict[str, Any],
    encryption: bool = False,
    encryption_options: dict[str, Any] | None = None,
    wait: Wait = True,
    confirm: Confirm = False,
) -> WriteResult:
    runtime.require_confirm(confirm, "create_pool")
    body: dict[str, Any] = {"name": name, "topology": topology}
    if encryption:
        body["encryption"] = True
        if encryption_options:
            body["encryption_options"] = encryption_options
    return job_call(client, "pool.create", body, wait=wait)


def _register_create_pool() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def create_pool(
        name: PoolName,
        topology: dict[str, Any],
        encryption: bool = False,
        encryption_options: dict[str, Any] | None = None,
        wait: Wait = True,
        confirm: Confirm = False,
    ) -> WriteResult:
        """Create a pool from a vdev topology (wipes the selected disks)."""
        return do_create_pool(
            runtime.get_client(),
            name=name,
            topology=topology,
            encryption=encryption,
            encryption_options=encryption_options,
            wait=wait,
            confirm=confirm,
        )


def do_delete_pool(
    client: TruenasClientHandle, name: PoolName, wait: Wait = True, confirm: Confirm = False
) -> WriteResult:
    runtime.require_confirm(confirm, "delete_pool")
    return job_call(client, "pool.delete", name, wait=wait)


def _register_delete_pool() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def delete_pool(name: PoolName, wait: Wait = True, confirm: Confirm = False) -> WriteResult:
        """Destroy a storage pool."""
        return do_delete_pool(runtime.get_client(), name=name, wait=wait, confirm=confirm)


def do_import_pool(
    client: TruenasClientHandle,
    name: PoolName,
    guid: str | None = None,
    devices: list[str] | None = None,
    wait: Wait = True,
) -> WriteResult:
    body: dict[str, Any] = {"name": name}
    if guid:
        body["guid"] = guid
    if devices:
        body["devices"] = devices
    return job_call(client, "pool.import_pool", body, wait=wait)


def _register_import_pool() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def import_pool(
        name: PoolName,
        guid: str | None = None,
        devices: list[str] | None = None,
        wait: Wait = True,
    ) -> WriteResult:
        """Import an existing pool."""
        return do_import_pool(
            runtime.get_client(), name=name, guid=guid, devices=devices, wait=wait
        )


def do_export_pool(
    client: TruenasClientHandle,
    name: PoolName,
    cascade: bool = False,
    wait: Wait = True,
    confirm: Confirm = False,
) -> WriteResult:
    runtime.require_confirm(confirm, "export_pool")
    return job_call(
        client,
        "pool.export",
        name,
        {"cascade": cascade},
        wait=wait,
    )


def _register_export_pool() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def export_pool(
        name: PoolName,
        cascade: bool = False,
        wait: Wait = True,
        confirm: Confirm = False,
    ) -> WriteResult:
        """Export a pool, optionally cascading to busy datasets."""
        return do_export_pool(
            runtime.get_client(), name=name, cascade=cascade, wait=wait, confirm=confirm
        )


def do_run_pool_scrub(
    client: TruenasClientHandle, pool: PoolName, threshold: int | None = None, wait: Wait = False
) -> WriteResult:
    args: list[Any] = [pool]
    if threshold is not None:
        args.append(threshold)
    return job_call(client, "pool.scrub.run", *args, wait=wait)


def _register_run_pool_scrub() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def run_pool_scrub(
        pool: PoolName, threshold: int | None = None, wait: Wait = False
    ) -> WriteResult:
        """Start a scrub on a pool."""
        return do_run_pool_scrub(runtime.get_client(), pool=pool, threshold=threshold, wait=wait)


# --- Dataset writes --------------------------------------------------------


def do_create_dataset(
    client: TruenasClientHandle,
    name: DatasetName,
    type: str = "FILESYSTEM",
    volsize: str | None = None,
    properties: Properties | None = None,
    wait: Wait = True,
) -> WriteResult:
    body: dict[str, Any] = {"name": name, "type": type}
    if type.upper() == "VOLUME" and volsize:
        body["volsize"] = volsize
    if properties:
        body["properties"] = properties
    return job_call(client, "pool.dataset.create", body, wait=wait)


def _register_create_dataset() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def create_dataset(
        name: DatasetName,
        type: str = "FILESYSTEM",
        volsize: str | None = None,
        properties: Properties | None = None,
        wait: Wait = True,
    ) -> WriteResult:
        """Create a dataset; properties accepts any ZFS user property."""
        return do_create_dataset(
            runtime.get_client(),
            name=name,
            type=type,
            volsize=volsize,
            properties=properties,
            wait=wait,
        )


def do_delete_dataset(
    client: TruenasClientHandle,
    name: DatasetName,
    force: bool = False,
    recursive: bool = False,
    wait: Wait = True,
    confirm: Confirm = False,
) -> WriteResult:
    runtime.require_confirm(confirm, "delete_dataset")
    return job_call(
        client,
        "pool.dataset.delete",
        name,
        {"force": force, "recursive": recursive},
        wait=wait,
    )


def _register_delete_dataset() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def delete_dataset(
        name: DatasetName,
        force: bool = False,
        recursive: bool = False,
        wait: Wait = True,
        confirm: Confirm = False,
    ) -> WriteResult:
        """Delete a dataset."""
        return do_delete_dataset(
            runtime.get_client(),
            name=name,
            force=force,
            recursive=recursive,
            wait=wait,
            confirm=confirm,
        )


def do_update_dataset(
    client: TruenasClientHandle,
    name: DatasetName,
    properties: Properties,
    wait: Wait = True,
) -> WriteResult:
    return job_call(
        client,
        "pool.dataset.update",
        name,
        properties,
        wait=wait,
    )


def _register_update_dataset() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def update_dataset(
        name: DatasetName,
        properties: Properties,
        wait: Wait = True,
    ) -> WriteResult:
        """Update dataset properties."""
        return do_update_dataset(runtime.get_client(), name=name, properties=properties, wait=wait)


# --- Snapshot writes -------------------------------------------------------


def do_create_snapshot(
    client: TruenasClientHandle,
    dataset: DatasetName,
    name: Name,
    recursive: bool = False,
    exclude: list[str] | None = None,
    vmware_sync: bool = False,
    wait: Wait = True,
) -> WriteResult:
    body: dict[str, Any] = {
        "dataset": dataset,
        "name": name,
        "recursive": recursive,
    }
    if exclude:
        body["exclude"] = exclude
    if vmware_sync:
        body["vmware_sync"] = vmware_sync
    return job_call(client, "pool.dataset.create_snapshot", body, wait=wait)


def _register_create_snapshot() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def create_snapshot(
        dataset: DatasetName,
        name: Name,
        recursive: bool = False,
        exclude: list[str] | None = None,
        vmware_sync: bool = False,
        wait: Wait = True,
    ) -> WriteResult:
        """Create a ZFS snapshot."""
        return do_create_snapshot(
            runtime.get_client(),
            dataset=dataset,
            name=name,
            recursive=recursive,
            exclude=exclude,
            vmware_sync=vmware_sync,
            wait=wait,
        )


def do_delete_snapshot(
    client: TruenasClientHandle,
    name: SnapshotName,
    force: bool = False,
    wait: Wait = True,
    confirm: Confirm = False,
) -> WriteResult:
    runtime.require_confirm(confirm, "delete_snapshot")
    return job_call(
        client,
        "pool.dataset.delete_snapshot",
        name,
        {"force": force},
        wait=wait,
    )


def _register_delete_snapshot() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def delete_snapshot(
        name: SnapshotName,
        force: bool = False,
        wait: Wait = True,
        confirm: Confirm = False,
    ) -> WriteResult:
        """Delete a ZFS snapshot."""
        return do_delete_snapshot(
            runtime.get_client(), name=name, force=force, wait=wait, confirm=confirm
        )


def do_rollback_snapshot(
    client: TruenasClientHandle, name: SnapshotName, wait: Wait = True, confirm: Confirm = False
) -> WriteResult:
    runtime.require_confirm(confirm, "rollback_snapshot")
    return job_call(client, "pool.dataset.rollback", name, wait=wait)


def _register_rollback_snapshot() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def rollback_snapshot(
        name: SnapshotName, wait: Wait = True, confirm: Confirm = False
    ) -> WriteResult:
        """Roll a dataset back to one of its snapshots (discards newer data)."""
        return do_rollback_snapshot(runtime.get_client(), name=name, wait=wait, confirm=confirm)


def do_create_snapshot_task(
    client: TruenasClientHandle,
    dataset: DatasetName,
    recursive: bool = True,
    exclude: list[str] | None = None,
    schedule: dict[str, Any] | None = None,
    naming_schema: str | None = None,
    lifetime: str | None = None,
    enabled: bool = True,
    vmware_sync: bool = False,
    wait: Wait = True,
) -> WriteResult:
    body: dict[str, Any] = {
        "dataset": dataset,
        "recursive": recursive,
        "enabled": enabled,
        "vmware_sync": vmware_sync,
    }
    if exclude:
        body["exclude"] = exclude
    if schedule:
        body["schedule"] = schedule
    if naming_schema:
        body["naming_schema"] = naming_schema
    if lifetime:
        body["lifetime"] = lifetime
    return job_call(client, "pool.snapshottask.create", body, wait=wait)


def _register_create_snapshot_task() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def create_snapshot_task(
        dataset: DatasetName,
        recursive: bool = True,
        exclude: list[str] | None = None,
        schedule: dict[str, Any] | None = None,
        naming_schema: str | None = None,
        lifetime: str | None = None,
        enabled: bool = True,
        vmware_sync: bool = False,
        wait: Wait = True,
    ) -> WriteResult:
        """Create a periodic snapshot task."""
        return do_create_snapshot_task(
            runtime.get_client(),
            dataset=dataset,
            recursive=recursive,
            exclude=exclude,
            schedule=schedule,
            naming_schema=naming_schema,
            lifetime=lifetime,
            enabled=enabled,
            vmware_sync=vmware_sync,
            wait=wait,
        )


def do_delete_snapshot_task(
    client: TruenasClientHandle, id: Id, wait: Wait = True, confirm: Confirm = False
) -> WriteResult:
    runtime.require_confirm(confirm, "delete_snapshot_task")
    return job_call(client, "pool.snapshottask.delete", id, wait=wait)


def _register_delete_snapshot_task() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def delete_snapshot_task(id: Id, wait: Wait = True, confirm: Confirm = False) -> WriteResult:
        """Delete a periodic snapshot task."""
        return do_delete_snapshot_task(runtime.get_client(), id=id, wait=wait, confirm=confirm)


def do_create_scrub(
    client: TruenasClientHandle,
    pool: PoolName,
    threshold: int = 35,
    schedule: dict[str, Any] | None = None,
    enabled: bool = True,
    wait: Wait = True,
) -> WriteResult:
    body: dict[str, Any] = {
        "pool": pool,
        "threshold": threshold,
        "enabled": enabled,
    }
    if schedule:
        body["schedule"] = schedule
    return job_call(client, "pool.scrub.create", body, wait=wait)


def _register_create_scrub() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def create_scrub(
        pool: PoolName,
        threshold: int = 35,
        schedule: dict[str, Any] | None = None,
        enabled: bool = True,
        wait: Wait = True,
    ) -> WriteResult:
        """Create a scheduled scrub task."""
        return do_create_scrub(
            runtime.get_client(),
            pool=pool,
            threshold=threshold,
            schedule=schedule,
            enabled=enabled,
            wait=wait,
        )


_WRITE_REGISTRARS = (
    _register_create_pool,
    _register_delete_pool,
    _register_import_pool,
    _register_export_pool,
    _register_run_pool_scrub,
    _register_create_dataset,
    _register_delete_dataset,
    _register_update_dataset,
    _register_create_snapshot,
    _register_delete_snapshot,
    _register_rollback_snapshot,
    _register_create_snapshot_task,
    _register_delete_snapshot_task,
    _register_create_scrub,
)


def register_writes() -> None:
    """Register this domain's write tools (idempotency is handled centrally)."""
    for register in _WRITE_REGISTRARS:
        register()


__all__ = [
    "do_create_dataset",
    "do_create_pool",
    "do_create_scrub",
    "do_create_snapshot",
    "do_create_snapshot_task",
    "do_delete_dataset",
    "do_delete_pool",
    "do_delete_snapshot",
    "do_delete_snapshot_task",
    "do_export_pool",
    "do_get_dataset",
    "do_get_pool",
    "do_get_pool_status",
    "do_get_scrub",
    "do_import_pool",
    "do_list_datasets",
    "do_list_pools",
    "do_list_snapshot_tasks",
    "do_list_snapshots",
    "do_rollback_snapshot",
    "do_run_pool_scrub",
    "do_update_dataset",
    "get_dataset",
    "get_pool",
    "get_pool_status",
    "get_scrub",
    "list_datasets",
    "list_pools",
    "list_scrubs",
    "list_snapshot_tasks",
    "list_snapshots",
    "register_writes",
]
