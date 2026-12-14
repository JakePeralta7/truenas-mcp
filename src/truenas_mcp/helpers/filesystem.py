"""Filesystem operations tools (list, read, write, permissions, ACLs)."""

from __future__ import annotations

from typing import Any

from truenas_mcp import runtime
from truenas_mcp.client import TruenasClientHandle, build_filters
from truenas_mcp.helpers._shared import job_call, resolve_id
from truenas_mcp.results import WriteResult, write_result
from truenas_mcp.schema import (
    Confirm,
    Name,
    Options,
    Path,
    ResolveIds,
    Simplified,
    Wait,
)

_DEFAULT_MAX_READ_BYTES = 1_000_000


# --- Reads -----------------------------------------------------------------


def do_list_directory(
    client: TruenasClientHandle, path: Path, options: Options | None = None
) -> list[dict[str, Any]]:
    return client.call("filesystem.listdir", path, [], options or {})


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_directory(path: Path, options: Options | None = None) -> list[dict[str, Any]]:
    """List directory entries; pass options.select for non-ZFS paths."""
    return do_list_directory(runtime.get_client(), path=path, options=options)


def do_read_file(
    client: TruenasClientHandle,
    path: Path,
    max_bytes: int = _DEFAULT_MAX_READ_BYTES,
) -> str:
    data = client.download("filesystem.get", path)
    if len(data) > max_bytes:
        raise runtime.TruenasMcpError(
            "FILE_TOO_LARGE",
            f"read_file: {path!r} is {len(data)} bytes, above max_bytes={max_bytes}",
        )
    return data.decode("utf-8", errors="replace")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def read_file(
    path: Path,
    max_bytes: int = _DEFAULT_MAX_READ_BYTES,
) -> str:
    """Read a UTF-8 text file through the download side channel."""
    return do_read_file(runtime.get_client(), path=path, max_bytes=max_bytes)


def do_stat(client: TruenasClientHandle, path: Path) -> dict[str, Any]:
    return client.call("filesystem.stat", path)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def stat(path: Path) -> dict[str, Any]:
    """Get file or directory status."""
    return do_stat(runtime.get_client(), path=path)


def do_get_acl(
    client: TruenasClientHandle,
    path: Path,
    simplified: Simplified = True,
    resolve_ids: ResolveIds = False,
) -> dict[str, Any]:
    return client.call("filesystem.getacl", path, simplified, resolve_ids)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_acl(
    path: Path,
    simplified: Simplified = True,
    resolve_ids: ResolveIds = False,
) -> dict[str, Any]:
    """Get the filesystem ACL for a path."""
    return do_get_acl(
        runtime.get_client(), path=path, simplified=simplified, resolve_ids=resolve_ids
    )


def do_list_acl_templates(client: TruenasClientHandle) -> list[dict[str, Any]]:
    return client.call("filesystem.acltemplate.query")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_acl_templates() -> list[dict[str, Any]]:
    """List filesystem ACL templates."""
    return do_list_acl_templates(runtime.get_client())


def do_get_acl_template(client: TruenasClientHandle, name: Name) -> dict[str, Any]:
    template_id = resolve_id(
        client,
        "filesystem.acltemplate",
        build_filters(name=name),
        f"ACL template {name!r}",
    )
    return client.call("filesystem.acltemplate.get_instance", template_id)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_acl_template(name: Name) -> dict[str, Any]:
    """Get one ACL template by name."""
    return do_get_acl_template(runtime.get_client(), name=name)


def do_get_acl_template_by_path(client: TruenasClientHandle, path: Path) -> list[dict[str, Any]]:
    return client.call("filesystem.acltemplate.by_path", {"path": path})


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_acl_template_by_path(path: Path) -> list[dict[str, Any]]:
    """List the ACL templates compatible with a path."""
    return do_get_acl_template_by_path(runtime.get_client(), path=path)


# --- Writes ----------------------------------------------------------------


def do_write_file(
    client: TruenasClientHandle,
    path: Path,
    data: str,
    mode: str = "w",
    options: Options | None = None,
    wait: Wait = True,
    confirm: Confirm = False,
) -> WriteResult:
    runtime.require_confirm(confirm, "write_file")
    runtime.ensure_writes_allowed()
    put_options: dict[str, Any] = {"mode": mode, **(options or {})}
    value = client.upload(data.encode("utf-8"), "filesystem.put", path, put_options, wait=wait)
    query_id = runtime.current_query_id() or runtime.new_correlation_id()
    return write_result(value, waited=wait, query_id=query_id)


def _register_write_file() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def write_file(
        path: Path,
        data: str,
        mode: str = "w",
        options: Options | None = None,
        wait: Wait = True,
        confirm: Confirm = False,
    ) -> WriteResult:
        """Write text to a file through the upload side channel."""
        return do_write_file(
            runtime.get_client(),
            path=path,
            data=data,
            mode=mode,
            options=options,
            wait=wait,
            confirm=confirm,
        )


def do_mkdir(
    client: TruenasClientHandle,
    path: Path,
    mode: int = 0o755,
    parents: bool = True,
    wait: Wait = True,
) -> WriteResult:
    return job_call(
        client,
        "filesystem.mkdir",
        path,
        {"mode": mode, "parents": parents},
        wait=wait,
    )


def _register_mkdir() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def mkdir(
        path: Path,
        mode: int = 0o755,
        parents: bool = True,
        wait: Wait = True,
    ) -> WriteResult:
        """Create a directory."""
        return do_mkdir(runtime.get_client(), path=path, mode=mode, parents=parents, wait=wait)


def do_chown(
    client: TruenasClientHandle,
    path: Path,
    uid: int | None = None,
    gid: int | None = None,
    wait: Wait = True,
    confirm: Confirm = False,
) -> WriteResult:
    runtime.require_confirm(confirm, "chown")
    body: dict[str, Any] = {}
    if uid is not None:
        body["uid"] = uid
    if gid is not None:
        body["gid"] = gid
    return job_call(client, "filesystem.chown", path, body, wait=wait)


def _register_chown() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def chown(
        path: Path,
        uid: int | None = None,
        gid: int | None = None,
        wait: Wait = True,
        confirm: Confirm = False,
    ) -> WriteResult:
        """Change file or directory ownership."""
        return do_chown(
            runtime.get_client(), path=path, uid=uid, gid=gid, wait=wait, confirm=confirm
        )


def do_set_permissions(
    client: TruenasClientHandle,
    path: Path,
    mode: int,
    recursive: bool = False,
    wait: Wait = True,
    confirm: Confirm = False,
) -> WriteResult:
    runtime.require_confirm(confirm, "set_permissions")
    return job_call(
        client,
        "filesystem.setperm",
        path,
        {"mode": mode, "recursive": recursive},
        wait=wait,
    )


def _register_set_permissions() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def set_permissions(
        path: Path,
        mode: int,
        recursive: bool = False,
        wait: Wait = True,
        confirm: Confirm = False,
    ) -> WriteResult:
        """Set POSIX permissions on a path."""
        return do_set_permissions(
            runtime.get_client(),
            path=path,
            mode=mode,
            recursive=recursive,
            wait=wait,
            confirm=confirm,
        )


def do_set_acl(
    client: TruenasClientHandle,
    path: Path,
    acl: list[dict[str, Any]],
    options: Options | None = None,
    wait: Wait = True,
    confirm: Confirm = False,
) -> WriteResult:
    runtime.require_confirm(confirm, "set_acl")
    body: dict[str, Any] = {"acl": acl, "options": options or {}}
    return job_call(client, "filesystem.setacl", path, body, wait=wait)


def _register_set_acl() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def set_acl(
        path: Path,
        acl: list[dict[str, Any]],
        options: Options | None = None,
        wait: Wait = True,
        confirm: Confirm = False,
    ) -> WriteResult:
        """Replace the filesystem ACL for a path."""
        return do_set_acl(
            runtime.get_client(), path=path, acl=acl, options=options, wait=wait, confirm=confirm
        )


def do_create_acl_template(
    client: TruenasClientHandle,
    name: Name,
    acl: list[dict[str, Any]],
    description: str | None = None,
    wait: Wait = True,
) -> WriteResult:
    body: dict[str, Any] = {"name": name, "acl": acl}
    if description:
        body["description"] = description
    return job_call(client, "filesystem.acltemplate.create", body, wait=wait)


def _register_create_acl_template() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def create_acl_template(
        name: Name,
        acl: list[dict[str, Any]],
        description: str | None = None,
        wait: Wait = True,
    ) -> WriteResult:
        """Create an ACL template."""
        return do_create_acl_template(
            runtime.get_client(), name=name, acl=acl, description=description, wait=wait
        )


def do_update_acl_template(
    client: TruenasClientHandle,
    name: Name,
    acl: list[dict[str, Any]],
    description: str | None = None,
    wait: Wait = True,
) -> WriteResult:
    body: dict[str, Any] = {"acl": acl}
    if description:
        body["description"] = description
    return job_call(
        client,
        "filesystem.acltemplate.update",
        name,
        body,
        wait=wait,
    )


def _register_update_acl_template() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def update_acl_template(
        name: Name,
        acl: list[dict[str, Any]],
        description: str | None = None,
        wait: Wait = True,
    ) -> WriteResult:
        """Update an ACL template."""
        return do_update_acl_template(
            runtime.get_client(), name=name, acl=acl, description=description, wait=wait
        )


def do_delete_acl_template(
    client: TruenasClientHandle, name: Name, wait: Wait = True, confirm: Confirm = False
) -> WriteResult:
    runtime.require_confirm(confirm, "delete_acl_template")
    return job_call(client, "filesystem.acltemplate.delete", name, wait=wait)


def _register_delete_acl_template() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def delete_acl_template(name: Name, wait: Wait = True, confirm: Confirm = False) -> WriteResult:
        """Delete an ACL template."""
        return do_delete_acl_template(runtime.get_client(), name=name, wait=wait, confirm=confirm)


_WRITE_REGISTRARS = (
    _register_write_file,
    _register_mkdir,
    _register_chown,
    _register_set_permissions,
    _register_set_acl,
    _register_create_acl_template,
    _register_update_acl_template,
    _register_delete_acl_template,
)


def register_writes() -> None:
    """Register this domain's write tools."""
    for register in _WRITE_REGISTRARS:
        register()


__all__ = [
    "do_chown",
    "do_create_acl_template",
    "do_delete_acl_template",
    "do_get_acl",
    "do_get_acl_template",
    "do_get_acl_template_by_path",
    "do_list_acl_templates",
    "do_list_directory",
    "do_mkdir",
    "do_read_file",
    "do_set_acl",
    "do_set_permissions",
    "do_stat",
    "do_update_acl_template",
    "do_write_file",
    "get_acl",
    "get_acl_template",
    "get_acl_template_by_path",
    "list_acl_templates",
    "list_directory",
    "read_file",
    "register_writes",
    "stat",
]
