"""Application/container management tools."""

from __future__ import annotations

from typing import Any

from truenas_mcp import runtime
from truenas_mcp.client import TruenasClientHandle, build_filters
from truenas_mcp.helpers._shared import job_call, one, paged
from truenas_mcp.results import ListResult, WriteResult
from truenas_mcp.schema import AppName, Confirm, Id, Limit, Offset, Properties, Wait

# --- Reads -----------------------------------------------------------------


def do_list_apps(
    client: TruenasClientHandle,
    *,
    name: str | None = None,
    state: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> ListResult:
    return paged(
        client,
        "app",
        filters=build_filters(name=name, state=state),
        limit=limit,
        offset=offset,
    )


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_apps(
    name: AppName | None = None,
    state: str | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> ListResult:
    """List installed applications (paginated)."""
    return do_list_apps(runtime.get_client(), name=name, state=state, limit=limit, offset=offset)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_app(name: AppName) -> dict[str, Any]:
    """Get one installed application by name."""
    return one(runtime.get_client(), "app", build_filters(name=name), f"App {name!r}")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_available_apps() -> list[dict[str, Any]]:
    """List applications available in the catalog."""
    return runtime.get_client().call("app.available")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_app_categories() -> list[str]:
    """List application categories."""
    return runtime.get_client().call("app.categories")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_app_certificate_choices() -> list[dict[str, Any]]:
    """List certificate choices for applications."""
    return runtime.get_client().call("app.certificate_choices")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_app_gpu_choices() -> dict[str, Any]:
    """List GPU choices for applications."""
    return runtime.get_client().call("app.gpu_choices")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_app_ip_choices() -> dict[str, str]:
    """List IP choices for applications."""
    return runtime.get_client().call("app.ip_choices")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_app_latest(name: AppName) -> dict[str, Any]:
    """Get the latest catalog version for an application."""
    client = runtime.get_client()
    rows = client.call("app.latest", build_filters(name=name), {})
    if isinstance(rows, dict):
        return rows
    if not rows:
        raise runtime.TruenasMcpError("NOT_FOUND", f"App {name!r} not found")
    return rows[0]


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_outdated_app_images(app_name: AppName | None = None) -> list[str]:
    """List Docker images used by apps that are outdated."""
    client = runtime.get_client()
    if app_name:
        names = [app_name]
    else:
        names = [row["name"] for row in client.query("app")]
    images: set[str] = set()
    for name in names:
        images.update(client.call("app.outdated_docker_images", name) or [])
    return sorted(images)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_app_used_ports() -> list[int]:
    """List ports currently used by applications."""
    return runtime.get_client().call("app.used_ports")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_app_images() -> list[dict[str, Any]]:
    """List Docker images known to the appliance."""
    return runtime.get_client().call("app.image.query")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_app_registries() -> list[dict[str, Any]]:
    """List configured container registries."""
    return runtime.get_client().call("app.registry.query")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_app_ix_volumes() -> list[dict[str, Any]]:
    """List IX volumes used for app storage."""
    return runtime.get_client().call("app.ix_volume.query")


# --- Writes ----------------------------------------------------------------


def _register_start_app() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def start_app(name: AppName, wait: Wait = True) -> WriteResult:
        """Start an application."""
        return job_call(runtime.get_client(), "app.start", name, wait=wait)


def _register_stop_app() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def stop_app(name: AppName, wait: Wait = True, confirm: Confirm = False) -> WriteResult:
        """Stop an application."""
        runtime.require_confirm(confirm, "stop_app")
        return job_call(runtime.get_client(), "app.stop", name, wait=wait)


def _register_restart_app() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def restart_app(name: AppName, wait: Wait = True, confirm: Confirm = False) -> WriteResult:
        """Restart an application."""
        runtime.require_confirm(confirm, "restart_app")
        return job_call(runtime.get_client(), "app.restart", name, wait=wait)


def _register_redeploy_app() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def redeploy_app(name: AppName, force: bool = False, wait: Wait = True) -> WriteResult:
        """Redeploy an application, optionally forcing it."""
        return job_call(runtime.get_client(), "app.redeploy", name, {"force": force}, wait=wait)


def _register_update_app() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def update_app(name: AppName, properties: Properties, wait: Wait = True) -> WriteResult:
        """Update an application's configuration."""
        return job_call(runtime.get_client(), "app.update", name, properties, wait=wait)


def _register_delete_app() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def delete_app(
        name: AppName,
        remove_data: bool = False,
        wait: Wait = True,
        confirm: Confirm = False,
    ) -> WriteResult:
        """Delete an application."""
        runtime.require_confirm(confirm, "delete_app")
        return job_call(
            runtime.get_client(),
            "app.delete",
            name,
            {"remove_data": remove_data},
            wait=wait,
        )


def _register_app_image_pull() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def app_image_pull(image: str, tag: str = "latest", wait: Wait = True) -> WriteResult:
        """Pull a Docker image."""
        return job_call(runtime.get_client(), "app.image.pull", image, tag, wait=wait)


def _register_app_image_delete() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def app_image_delete(
        image: str,
        tag: str | None = None,
        wait: Wait = True,
        confirm: Confirm = False,
    ) -> WriteResult:
        """Delete a Docker image."""
        runtime.require_confirm(confirm, "app_image_delete")
        args: list[Any] = [image]
        if tag is not None:
            args.append(tag)
        return job_call(runtime.get_client(), "app.image.delete", *args, wait=wait)


def _register_app_registry_create() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def app_registry_create(
        url: str,
        username: str | None = None,
        password: str | None = None,
        description: str | None = None,
        wait: Wait = True,
    ) -> WriteResult:
        """Create a container registry configuration."""
        body: dict[str, Any] = {"url": url}
        if username:
            body["username"] = username
        if password:
            body["password"] = password
        if description:
            body["description"] = description
        return job_call(runtime.get_client(), "app.registry.create", body, wait=wait)


def _register_app_registry_delete() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def app_registry_delete(id: Id, wait: Wait = True, confirm: Confirm = False) -> WriteResult:
        """Delete a container registry configuration."""
        runtime.require_confirm(confirm, "app_registry_delete")
        return job_call(runtime.get_client(), "app.registry.delete", id, wait=wait)


def _register_app_ix_volume_create() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def app_ix_volume_create(
        name: AppName,
        dataset: str,
        description: str | None = None,
        wait: Wait = True,
    ) -> WriteResult:
        """Create an IX volume for app storage."""
        body: dict[str, Any] = {"name": name, "dataset": dataset}
        if description:
            body["description"] = description
        return job_call(runtime.get_client(), "app.ix_volume.create", body, wait=wait)


_WRITE_REGISTRARS = (
    _register_start_app,
    _register_stop_app,
    _register_restart_app,
    _register_redeploy_app,
    _register_update_app,
    _register_delete_app,
    _register_app_image_pull,
    _register_app_image_delete,
    _register_app_registry_create,
    _register_app_registry_delete,
    _register_app_ix_volume_create,
)


def register_writes() -> None:
    """Register this domain's write tools."""
    for register in _WRITE_REGISTRARS:
        register()


__all__ = [
    "do_list_apps",
    "get_app",
    "get_app_latest",
    "list_app_categories",
    "list_app_certificate_choices",
    "list_app_gpu_choices",
    "list_app_images",
    "list_app_ip_choices",
    "list_app_ix_volumes",
    "list_app_registries",
    "list_app_used_ports",
    "list_apps",
    "list_available_apps",
    "list_outdated_app_images",
    "register_writes",
]
