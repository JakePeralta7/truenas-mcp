"""SMB and NFS sharing management tools."""

from __future__ import annotations

from typing import Any

from truenas_mcp import runtime
from truenas_mcp.client import TruenasClientHandle, build_filters
from truenas_mcp.helpers._shared import job_call, one, paged
from truenas_mcp.results import ListResult, WriteResult
from truenas_mcp.schema import (
    Confirm,
    Id,
    Limit,
    Offset,
    Path,
    Properties,
    ShareName,
    Wait,
)

# --- SMB reads -------------------------------------------------------------


def do_list_smb_shares(
    client: TruenasClientHandle,
    *,
    name: str | None = None,
    path: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> ListResult:
    return paged(
        client,
        "sharing.smb",
        filters=build_filters(name=name, path=path),
        limit=limit,
        offset=offset,
    )


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_smb_shares(
    name: ShareName | None = None,
    path: Path | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> ListResult:
    """List SMB shares (paginated)."""
    return do_list_smb_shares(
        runtime.get_client(), name=name, path=path, limit=limit, offset=offset
    )


def do_get_smb_share(client: TruenasClientHandle, name: ShareName) -> dict[str, Any]:
    return one(
        client,
        "sharing.smb",
        build_filters(name=name),
        f"SMB share {name!r}",
    )


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_smb_share(name: ShareName) -> dict[str, Any]:
    """Get one SMB share by name."""
    return do_get_smb_share(runtime.get_client(), name=name)


def do_get_smb_config(client: TruenasClientHandle) -> dict[str, Any]:
    return client.call("smb.config")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_smb_config() -> dict[str, Any]:
    """Get global SMB configuration."""
    return do_get_smb_config(runtime.get_client())


def do_list_smb_bindip_choices(client: TruenasClientHandle) -> dict[str, str]:
    return client.call("smb.bindip_choices")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_smb_bindip_choices() -> dict[str, str]:
    """List bind-IP choices for SMB."""
    return do_list_smb_bindip_choices(runtime.get_client())


def do_list_smb_unixcharset_choices(client: TruenasClientHandle) -> dict[str, str]:
    return client.call("smb.unixcharset_choices")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_smb_unixcharset_choices() -> dict[str, str]:
    """List Unix charset choices for SMB."""
    return do_list_smb_unixcharset_choices(runtime.get_client())


def do_get_smb_presets(client: TruenasClientHandle) -> dict[str, Any]:
    return client.call("sharing.smb.presets")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_smb_presets() -> dict[str, Any]:
    """Get SMB share presets."""
    return do_get_smb_presets(runtime.get_client())


def do_get_smb_acl(client: TruenasClientHandle, share_name: ShareName) -> dict[str, Any]:
    return client.call("sharing.smb.getacl", {"share_name": share_name})


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_smb_acl(share_name: ShareName) -> dict[str, Any]:
    """Get the SMB share ACL for a share."""
    return do_get_smb_acl(runtime.get_client(), share_name=share_name)


# --- SMB writes ------------------------------------------------------------


def do_create_smb_share(
    client: TruenasClientHandle,
    name: ShareName,
    path: Path,
    comment: str | None = None,
    browseable: bool = True,
    read_only: bool = False,
    guest_ok: bool = False,
    hosts_allow: str | None = None,
    hosts_deny: str | None = None,
    acl: bool = True,
    home: bool = False,
    abe: bool = False,
    shadow_copy: bool = False,
    recyclebin: bool = False,
    wait: Wait = True,
) -> WriteResult:
    body: dict[str, Any] = {
        "name": name,
        "path": path,
        "browseable": browseable,
        "read_only": read_only,
        "guest_ok": guest_ok,
        "acl": acl,
        "home": home,
        "abe": abe,
        "shadow_copy": shadow_copy,
        "recyclebin": recyclebin,
    }
    if comment:
        body["comment"] = comment
    if hosts_allow:
        body["hosts_allow"] = hosts_allow
    if hosts_deny:
        body["hosts_deny"] = hosts_deny
    return job_call(client, "sharing.smb.create", body, wait=wait)


def _register_create_smb_share() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def create_smb_share(
        name: ShareName,
        path: Path,
        comment: str | None = None,
        browseable: bool = True,
        read_only: bool = False,
        guest_ok: bool = False,
        hosts_allow: str | None = None,
        hosts_deny: str | None = None,
        acl: bool = True,
        home: bool = False,
        abe: bool = False,
        shadow_copy: bool = False,
        recyclebin: bool = False,
        wait: Wait = True,
    ) -> WriteResult:
        """Create an SMB share."""
        return do_create_smb_share(
            runtime.get_client(),
            name=name,
            path=path,
            comment=comment,
            browseable=browseable,
            read_only=read_only,
            guest_ok=guest_ok,
            hosts_allow=hosts_allow,
            hosts_deny=hosts_deny,
            acl=acl,
            home=home,
            abe=abe,
            shadow_copy=shadow_copy,
            recyclebin=recyclebin,
            wait=wait,
        )


def do_update_smb_share(
    client: TruenasClientHandle, name: ShareName, properties: Properties, wait: Wait = True
) -> WriteResult:
    return job_call(
        client,
        "sharing.smb.update",
        name,
        properties,
        wait=wait,
    )


def _register_update_smb_share() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def update_smb_share(name: ShareName, properties: Properties, wait: Wait = True) -> WriteResult:
        """Update an SMB share."""
        return do_update_smb_share(
            runtime.get_client(), name=name, properties=properties, wait=wait
        )


def do_delete_smb_share(
    client: TruenasClientHandle, name: ShareName, wait: Wait = True, confirm: Confirm = False
) -> WriteResult:
    runtime.require_confirm(confirm, "delete_smb_share")
    return job_call(client, "sharing.smb.delete", name, wait=wait)


def _register_delete_smb_share() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def delete_smb_share(
        name: ShareName, wait: Wait = True, confirm: Confirm = False
    ) -> WriteResult:
        """Delete an SMB share."""
        return do_delete_smb_share(runtime.get_client(), name=name, wait=wait, confirm=confirm)


def do_set_smb_acl(
    client: TruenasClientHandle,
    path: Path,
    acl: list[dict[str, Any]],
    wait: Wait = True,
    confirm: Confirm = False,
) -> WriteResult:
    runtime.require_confirm(confirm, "set_smb_acl")
    return job_call(
        client,
        "sharing.smb.setacl",
        path,
        {"acl": acl},
        wait=wait,
    )


def _register_set_smb_acl() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def set_smb_acl(
        path: Path,
        acl: list[dict[str, Any]],
        wait: Wait = True,
        confirm: Confirm = False,
    ) -> WriteResult:
        """Replace the SMB ACL for a path."""
        return do_set_smb_acl(runtime.get_client(), path=path, acl=acl, wait=wait, confirm=confirm)


def do_update_smb_config(client: TruenasClientHandle, properties: Properties) -> WriteResult:
    return job_call(client, "smb.update", properties, wait=True)


def _register_update_smb_config() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def update_smb_config(properties: Properties) -> WriteResult:
        """Update global SMB configuration."""
        return do_update_smb_config(runtime.get_client(), properties=properties)


# --- NFS reads -------------------------------------------------------------


def do_list_nfs_shares(
    client: TruenasClientHandle,
    *,
    id: int | None = None,
    path: str | None = None,
    network: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> ListResult:
    return paged(
        client,
        "sharing.nfs",
        filters=build_filters(id=id, path=path, network=network),
        limit=limit,
        offset=offset,
    )


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_nfs_shares(
    id: int | None = None,
    path: Path | None = None,
    network: str | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> ListResult:
    """List NFS shares (paginated)."""
    return do_list_nfs_shares(
        runtime.get_client(),
        id=id,
        path=path,
        network=network,
        limit=limit,
        offset=offset,
    )


def do_get_nfs_share(client: TruenasClientHandle, id: Id) -> dict[str, Any]:
    return one(
        client,
        "sharing.nfs",
        build_filters(id=id),
        f"NFS share {id}",
    )


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_nfs_share(id: Id) -> dict[str, Any]:
    """Get one NFS share by id."""
    return do_get_nfs_share(runtime.get_client(), id=id)


def do_list_nfs_bindip_choices(client: TruenasClientHandle) -> dict[str, str]:
    return client.call("nfs.bindip_choices")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_nfs_bindip_choices() -> dict[str, str]:
    """List bind-IP choices for NFS."""
    return do_list_nfs_bindip_choices(runtime.get_client())


def do_get_nfs_config(client: TruenasClientHandle) -> dict[str, Any]:
    return client.call("nfs.config")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_nfs_config() -> dict[str, Any]:
    """Get global NFS configuration."""
    return do_get_nfs_config(runtime.get_client())


# --- NFS writes ------------------------------------------------------------


def do_create_nfs_share(
    client: TruenasClientHandle,
    paths: list[str],
    networks: list[str],
    comment: str | None = None,
    ro: bool = False,
    maproot_user: str | None = None,
    maproot_group: str | None = None,
    mapall_user: str | None = None,
    mapall_group: str | None = None,
    security: list[str] | None = None,
    alldirs: bool = False,
    quiet: bool = False,
    wait: Wait = True,
) -> WriteResult:
    if not networks:
        raise runtime.TruenasMcpError(
            "INVALID_INPUT",
            "networks: pass at least one CIDR, e.g. ['192.168.1.0/24']",
        )
    body: dict[str, Any] = {
        "paths": paths,
        "networks": networks,
        "ro": ro,
        "security": security or ["sys"],
        "alldirs": alldirs,
        "quiet": quiet,
    }
    if comment:
        body["comment"] = comment
    if maproot_user:
        body["maproot_user"] = maproot_user
    if maproot_group:
        body["maproot_group"] = maproot_group
    if mapall_user:
        body["mapall_user"] = mapall_user
    if mapall_group:
        body["mapall_group"] = mapall_group
    return job_call(client, "sharing.nfs.create", body, wait=wait)


def _register_create_nfs_share() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def create_nfs_share(
        paths: list[str],
        networks: list[str],
        comment: str | None = None,
        ro: bool = False,
        maproot_user: str | None = None,
        maproot_group: str | None = None,
        mapall_user: str | None = None,
        mapall_group: str | None = None,
        security: list[str] | None = None,
        alldirs: bool = False,
        quiet: bool = False,
        wait: Wait = True,
    ) -> WriteResult:
        """Create an NFS share for explicit paths and allowed networks."""
        return do_create_nfs_share(
            runtime.get_client(),
            paths=paths,
            networks=networks,
            comment=comment,
            ro=ro,
            maproot_user=maproot_user,
            maproot_group=maproot_group,
            mapall_user=mapall_user,
            mapall_group=mapall_group,
            security=security,
            alldirs=alldirs,
            quiet=quiet,
            wait=wait,
        )


def do_update_nfs_share(
    client: TruenasClientHandle, id: Id, properties: Properties, wait: Wait = True
) -> WriteResult:
    return job_call(
        client,
        "sharing.nfs.update",
        id,
        properties,
        wait=wait,
    )


def _register_update_nfs_share() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def update_nfs_share(id: Id, properties: Properties, wait: Wait = True) -> WriteResult:
        """Update an NFS share."""
        return do_update_nfs_share(runtime.get_client(), id=id, properties=properties, wait=wait)


def do_delete_nfs_share(
    client: TruenasClientHandle, id: Id, wait: Wait = True, confirm: Confirm = False
) -> WriteResult:
    runtime.require_confirm(confirm, "delete_nfs_share")
    return job_call(client, "sharing.nfs.delete", id, wait=wait)


def _register_delete_nfs_share() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def delete_nfs_share(id: Id, wait: Wait = True, confirm: Confirm = False) -> WriteResult:
        """Delete an NFS share."""
        return do_delete_nfs_share(runtime.get_client(), id=id, wait=wait, confirm=confirm)


def do_update_nfs_config(client: TruenasClientHandle, properties: Properties) -> WriteResult:
    return job_call(client, "nfs.update", properties, wait=True)


def _register_update_nfs_config() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def update_nfs_config(properties: Properties) -> WriteResult:
        """Update global NFS configuration."""
        return do_update_nfs_config(runtime.get_client(), properties=properties)


_WRITE_REGISTRARS = (
    _register_create_smb_share,
    _register_update_smb_share,
    _register_delete_smb_share,
    _register_set_smb_acl,
    _register_update_smb_config,
    _register_create_nfs_share,
    _register_update_nfs_share,
    _register_delete_nfs_share,
    _register_update_nfs_config,
)


def register_writes() -> None:
    """Register this domain's write tools."""
    for register in _WRITE_REGISTRARS:
        register()


__all__ = [
    "do_create_nfs_share",
    "do_create_smb_share",
    "do_delete_nfs_share",
    "do_delete_smb_share",
    "do_get_nfs_config",
    "do_get_nfs_share",
    "do_get_smb_acl",
    "do_get_smb_config",
    "do_get_smb_presets",
    "do_get_smb_share",
    "do_list_nfs_bindip_choices",
    "do_list_nfs_shares",
    "do_list_smb_bindip_choices",
    "do_list_smb_shares",
    "do_list_smb_unixcharset_choices",
    "do_set_smb_acl",
    "do_update_nfs_config",
    "do_update_nfs_share",
    "do_update_smb_config",
    "do_update_smb_share",
    "get_nfs_config",
    "get_nfs_share",
    "get_smb_acl",
    "get_smb_config",
    "get_smb_presets",
    "get_smb_share",
    "list_nfs_bindip_choices",
    "list_nfs_shares",
    "list_smb_bindip_choices",
    "list_smb_shares",
    "list_smb_unixcharset_choices",
    "register_writes",
]
