"""Filesystem operations tools (list, read, write, permissions, ACLs)."""

from __future__ import annotations

from typing import Any

from truenas_mcp import runtime
from truenas_mcp.client import build_filters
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


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_directory(path: Path, options: Options | None = None) -> list[dict[str, Any]]:
    """List directory entries; pass options.select for non-ZFS paths."""
    return runtime.get_client().call("filesystem.listdir", path, [], options or {})


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def read_file(
    path: Path,
    max_bytes: int = _DEFAULT_MAX_READ_BYTES,
) -> str:
    """Read a UTF-8 text file through the download side channel."""
    data = runtime.get_client().download("filesystem.get", path)
    if len(data) > max_bytes:
        raise runtime.TruenasMcpError(
            "FILE_TOO_LARGE",
            f"read_file: {path!r} is {len(data)} bytes, above max_bytes={max_bytes}",
        )
    return data.decode("utf-8", errors="replace")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def stat(path: Path) -> dict[str, Any]:
    """Get file or directory status."""
    return runtime.get_client().call("filesystem.stat", path)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_acl(
    path: Path,
    simplified: Simplified = True,
    resolve_ids: ResolveIds = False,
) -> dict[str, Any]:
    """Get the filesystem ACL for a path."""
    return runtime.get_client().call("filesystem.getacl", path, simplified, resolve_ids)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_acl_templates() -> list[dict[str, Any]]:
    """List filesystem ACL templates."""
    return runtime.get_client().call("filesystem.acltemplate.query")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_acl_template(name: Name) -> dict[str, Any]:
    """Get one ACL template by name."""
    client = runtime.get_client()
    template_id = resolve_id(
        client,
        "filesystem.acltemplate",
        build_filters(name=name),
        f"ACL template {name!r}",
    )
    return client.call("filesystem.acltemplate.get_instance", template_id)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_acl_template_by_path(path: Path) -> list[dict[str, Any]]:
    """List the ACL templates compatible with a path."""
    return runtime.get_client().call("filesystem.acltemplate.by_path", {"path": path})


# --- Writes ----------------------------------------------------------------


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
        runtime.require_confirm(confirm, "write_file")
        runtime.ensure_writes_allowed()
        put_options: dict[str, Any] = {"mode": mode, **(options or {})}
        value = runtime.get_client().upload(
            data.encode("utf-8"), "filesystem.put", path, put_options, wait=wait
        )
        query_id = runtime.current_query_id() or runtime.new_correlation_id()
        return write_result(value, waited=wait, query_id=query_id)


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
        return job_call(
            runtime.get_client(),
            "filesystem.mkdir",
            path,
            {"mode": mode, "parents": parents},
            wait=wait,
        )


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
        runtime.require_confirm(confirm, "chown")
        body: dict[str, Any] = {}
        if uid is not None:
            body["uid"] = uid
        if gid is not None:
            body["gid"] = gid
        return job_call(runtime.get_client(), "filesystem.chown", path, body, wait=wait)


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
        runtime.require_confirm(confirm, "set_permissions")
        return job_call(
            runtime.get_client(),
            "filesystem.setperm",
            path,
            {"mode": mode, "recursive": recursive},
            wait=wait,
        )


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
        runtime.require_confirm(confirm, "set_acl")
        body: dict[str, Any] = {"acl": acl, "options": options or {}}
        return job_call(runtime.get_client(), "filesystem.setacl", path, body, wait=wait)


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
        body: dict[str, Any] = {"name": name, "acl": acl}
        if description:
            body["description"] = description
        return job_call(runtime.get_client(), "filesystem.acltemplate.create", body, wait=wait)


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
        body: dict[str, Any] = {"acl": acl}
        if description:
            body["description"] = description
        return job_call(
            runtime.get_client(),
            "filesystem.acltemplate.update",
            name,
            body,
            wait=wait,
        )


def _register_delete_acl_template() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def delete_acl_template(name: Name, wait: Wait = True, confirm: Confirm = False) -> WriteResult:
        """Delete an ACL template."""
        runtime.require_confirm(confirm, "delete_acl_template")
        return job_call(runtime.get_client(), "filesystem.acltemplate.delete", name, wait=wait)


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
    "get_acl",
    "get_acl_template",
    "get_acl_template_by_path",
    "list_acl_templates",
    "list_directory",
    "read_file",
    "register_writes",
    "stat",
]
