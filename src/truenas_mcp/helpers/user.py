"""User and group management tools."""

from __future__ import annotations

from typing import Any

from truenas_mcp import runtime
from truenas_mcp.client import TruenasClientHandle, build_filters
from truenas_mcp.helpers._shared import job_call, one, paged
from truenas_mcp.results import ListResult, WriteResult
from truenas_mcp.schema import (
    Confirm,
    GroupName,
    Limit,
    Offset,
    Properties,
    Username,
    Wait,
)

# --- Users -----------------------------------------------------------------


def do_list_users(
    client: TruenasClientHandle,
    *,
    username: str | None = None,
    uid: int | None = None,
    builtin: bool | None = None,
    enabled: bool | None = None,
    limit: int = 50,
    offset: int = 0,
) -> ListResult:
    return paged(
        client,
        "user",
        filters=build_filters(username=username, uid=uid, builtin=builtin, enabled=enabled),
        limit=limit,
        offset=offset,
    )


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_users(
    username: Username | None = None,
    uid: int | None = None,
    builtin: bool | None = None,
    enabled: bool | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> ListResult:
    """List local users (paginated)."""
    return do_list_users(
        runtime.get_client(),
        username=username,
        uid=uid,
        builtin=builtin,
        enabled=enabled,
        limit=limit,
        offset=offset,
    )


def do_get_user(client: TruenasClientHandle, username: Username) -> dict[str, Any]:
    return one(
        client,
        "user",
        build_filters(username=username),
        f"User {username!r}",
    )


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_user(username: Username) -> dict[str, Any]:
    """Get one user by username."""
    return do_get_user(runtime.get_client(), username=username)


def do_get_next_uid(client: TruenasClientHandle) -> int:
    return client.call("user.get_next_uid")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_next_uid() -> int:
    """Get the next available UID."""
    return do_get_next_uid(runtime.get_client())


def do_list_user_shell_choices(client: TruenasClientHandle) -> dict[str, str]:
    return client.call("user.shell_choices")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_user_shell_choices() -> dict[str, str]:
    """List login shells accepted by user tools."""
    return do_list_user_shell_choices(runtime.get_client())


def do_has_local_administrator_set_up(client: TruenasClientHandle) -> bool:
    return bool(client.call("user.has_local_administrator_set_up"))


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def has_local_administrator_set_up() -> bool:
    """Report whether a local administrator exists."""
    return do_has_local_administrator_set_up(runtime.get_client())


# --- Groups ----------------------------------------------------------------


def do_list_groups(
    client: TruenasClientHandle,
    *,
    name: str | None = None,
    gid: int | None = None,
    builtin: bool | None = None,
    limit: int = 50,
    offset: int = 0,
) -> ListResult:
    return paged(
        client,
        "group",
        filters=build_filters(name=name, gid=gid, builtin=builtin),
        limit=limit,
        offset=offset,
    )


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_groups(
    name: GroupName | None = None,
    gid: int | None = None,
    builtin: bool | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> ListResult:
    """List local groups (paginated)."""
    return do_list_groups(
        runtime.get_client(),
        name=name,
        gid=gid,
        builtin=builtin,
        limit=limit,
        offset=offset,
    )


def do_get_group(client: TruenasClientHandle, name: GroupName) -> dict[str, Any]:
    return one(
        client,
        "group",
        build_filters(name=name),
        f"Group {name!r}",
    )


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_group(name: GroupName) -> dict[str, Any]:
    """Get one group by name."""
    return do_get_group(runtime.get_client(), name=name)


def do_get_next_gid(client: TruenasClientHandle) -> int:
    return client.call("group.get_next_gid")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_next_gid() -> int:
    """Get the next available GID."""
    return do_get_next_gid(runtime.get_client())


def do_group_has_password_enabled_user(client: TruenasClientHandle, name: GroupName) -> bool:
    group = one(client, "group", build_filters(name=name), f"Group {name!r}")
    gid = group.get("gid")
    if not isinstance(gid, int) or isinstance(gid, bool):
        raise runtime.TruenasMcpError("NOT_FOUND", f"Group {name!r} has no numeric gid")
    return bool(client.call("group.has_password_enabled_user", [gid]))


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def group_has_password_enabled_user(name: GroupName) -> bool:
    """Report whether a group has at least one password-enabled user."""
    return do_group_has_password_enabled_user(runtime.get_client(), name=name)


# --- User writes -----------------------------------------------------------


def do_create_user(
    client: TruenasClientHandle,
    username: Username,
    full_name: str,
    password: str,
    group_create: bool = True,
    uid: int | None = None,
    shell: str = "/bin/sh",
    home: str | None = None,
    email: str | None = None,
    sshpubkey: str | None = None,
    locked: bool = False,
    sudo: bool = False,
    group: str | None = None,
    groups: list[str] | None = None,
    wait: Wait = True,
) -> WriteResult:
    body: dict[str, Any] = {
        "username": username,
        "full_name": full_name,
        "password": password,
        "group_create": group_create,
        "shell": shell,
        "locked": locked,
        "sudo": sudo,
    }
    if uid is not None:
        body["uid"] = uid
    if home:
        body["home"] = home
    if email:
        body["email"] = email
    if sshpubkey:
        body["sshpubkey"] = sshpubkey
    if group:
        body["group"] = group
    if groups:
        body["groups"] = groups
    return job_call(client, "user.create", body, wait=wait)


def _register_create_user() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def create_user(
        username: Username,
        full_name: str,
        password: str,
        group_create: bool = True,
        uid: int | None = None,
        shell: str = "/bin/sh",
        home: str | None = None,
        email: str | None = None,
        sshpubkey: str | None = None,
        locked: bool = False,
        sudo: bool = False,
        group: str | None = None,
        groups: list[str] | None = None,
        wait: Wait = True,
    ) -> WriteResult:
        """Create a local user."""
        return do_create_user(
            runtime.get_client(),
            username=username,
            full_name=full_name,
            password=password,
            group_create=group_create,
            uid=uid,
            shell=shell,
            home=home,
            email=email,
            sshpubkey=sshpubkey,
            locked=locked,
            sudo=sudo,
            group=group,
            groups=groups,
            wait=wait,
        )


def do_update_user(
    client: TruenasClientHandle, username: Username, properties: Properties, wait: Wait = True
) -> WriteResult:
    return job_call(client, "user.update", username, properties, wait=wait)


def _register_update_user() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def update_user(username: Username, properties: Properties, wait: Wait = True) -> WriteResult:
        """Update a user."""
        return do_update_user(
            runtime.get_client(), username=username, properties=properties, wait=wait
        )


def do_delete_user(
    client: TruenasClientHandle,
    username: Username,
    remove_home: bool = False,
    wait: Wait = True,
    confirm: Confirm = False,
) -> WriteResult:
    runtime.require_confirm(confirm, "delete_user")
    return job_call(
        client,
        "user.delete",
        username,
        {"delete_group": False, "remove_home": remove_home},
        wait=wait,
    )


def _register_delete_user() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def delete_user(
        username: Username,
        remove_home: bool = False,
        wait: Wait = True,
        confirm: Confirm = False,
    ) -> WriteResult:
        """Delete a local user."""
        return do_delete_user(
            runtime.get_client(),
            username=username,
            remove_home=remove_home,
            wait=wait,
            confirm=confirm,
        )


def do_set_user_password(
    client: TruenasClientHandle,
    username: Username,
    password: str,
    wait: Wait = True,
    confirm: Confirm = False,
) -> WriteResult:
    runtime.require_confirm(confirm, "set_user_password")
    return job_call(client, "user.set_password", username, password, wait=wait)


def _register_set_password() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def set_user_password(
        username: Username,
        password: str,
        wait: Wait = True,
        confirm: Confirm = False,
    ) -> WriteResult:
        """Set a user's password."""
        return do_set_user_password(
            runtime.get_client(), username=username, password=password, wait=wait, confirm=confirm
        )


def do_renew_user_2fa_secret(
    client: TruenasClientHandle, username: Username, wait: Wait = True
) -> WriteResult:
    return job_call(client, "user.renew_2fa_secret", username, wait=wait)


def _register_renew_2fa_secret() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def renew_user_2fa_secret(username: Username, wait: Wait = True) -> WriteResult:
        """Renew a user's 2FA secret."""
        return do_renew_user_2fa_secret(runtime.get_client(), username=username, wait=wait)


def do_unset_user_2fa_secret(
    client: TruenasClientHandle, username: Username, wait: Wait = True, confirm: Confirm = False
) -> WriteResult:
    runtime.require_confirm(confirm, "unset_user_2fa_secret")
    return job_call(client, "user.unset_2fa_secret", username, wait=wait)


def _register_unset_2fa_secret() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def unset_user_2fa_secret(
        username: Username, wait: Wait = True, confirm: Confirm = False
    ) -> WriteResult:
        """Remove a user's 2FA secret."""
        return do_unset_user_2fa_secret(
            runtime.get_client(), username=username, wait=wait, confirm=confirm
        )


# --- Group writes ----------------------------------------------------------


def do_create_group(
    client: TruenasClientHandle,
    name: GroupName,
    gid: int | None = None,
    sudo: bool = False,
    users: list[str] | None = None,
    wait: Wait = True,
) -> WriteResult:
    body: dict[str, Any] = {"name": name, "sudo": sudo}
    if gid is not None:
        body["gid"] = gid
    if users:
        body["users"] = users
    return job_call(client, "group.create", body, wait=wait)


def _register_create_group() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def create_group(
        name: GroupName,
        gid: int | None = None,
        sudo: bool = False,
        users: list[str] | None = None,
        wait: Wait = True,
    ) -> WriteResult:
        """Create a local group."""
        return do_create_group(
            runtime.get_client(), name=name, gid=gid, sudo=sudo, users=users, wait=wait
        )


def do_update_group(
    client: TruenasClientHandle, name: GroupName, properties: Properties, wait: Wait = True
) -> WriteResult:
    return job_call(client, "group.update", name, properties, wait=wait)


def _register_update_group() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def update_group(name: GroupName, properties: Properties, wait: Wait = True) -> WriteResult:
        """Update a local group."""
        return do_update_group(runtime.get_client(), name=name, properties=properties, wait=wait)


def do_delete_group(
    client: TruenasClientHandle, name: GroupName, wait: Wait = True, confirm: Confirm = False
) -> WriteResult:
    runtime.require_confirm(confirm, "delete_group")
    return job_call(client, "group.delete", name, wait=wait)


def _register_delete_group() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def delete_group(name: GroupName, wait: Wait = True, confirm: Confirm = False) -> WriteResult:
        """Delete a local group."""
        return do_delete_group(runtime.get_client(), name=name, wait=wait, confirm=confirm)


_WRITE_REGISTRARS = (
    _register_create_user,
    _register_update_user,
    _register_delete_user,
    _register_set_password,
    _register_renew_2fa_secret,
    _register_unset_2fa_secret,
    _register_create_group,
    _register_update_group,
    _register_delete_group,
)


def register_writes() -> None:
    """Register this domain's write tools."""
    for register in _WRITE_REGISTRARS:
        register()


__all__ = [
    "do_create_group",
    "do_create_user",
    "do_delete_group",
    "do_delete_user",
    "do_get_group",
    "do_get_next_gid",
    "do_get_next_uid",
    "do_get_user",
    "do_group_has_password_enabled_user",
    "do_has_local_administrator_set_up",
    "do_list_groups",
    "do_list_user_shell_choices",
    "do_list_users",
    "do_renew_user_2fa_secret",
    "do_set_user_password",
    "do_unset_user_2fa_secret",
    "do_update_group",
    "do_update_user",
    "get_group",
    "get_next_gid",
    "get_next_uid",
    "get_user",
    "group_has_password_enabled_user",
    "has_local_administrator_set_up",
    "list_groups",
    "list_user_shell_choices",
    "list_users",
    "register_writes",
]
