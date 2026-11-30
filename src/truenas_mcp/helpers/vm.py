"""Virtual machine management tools."""

from __future__ import annotations

from typing import Any

from truenas_mcp import runtime
from truenas_mcp.client import TruenasClientHandle, build_filters
from truenas_mcp.helpers._shared import job_call, one, paged, resolve_id
from truenas_mcp.results import ListResult, WriteResult
from truenas_mcp.schema import Confirm, Id, Limit, Offset, Properties, VmName, Wait

# --- Reads -----------------------------------------------------------------


def _vm_id(client: TruenasClientHandle, name: str) -> int:
    """Resolve a VM name to the numeric id v27 methods take."""
    return resolve_id(client, "vm", build_filters(name=name), f"VM {name!r}")


def do_list_vms(
    client: TruenasClientHandle,
    *,
    name: str | None = None,
    status: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> ListResult:
    return paged(
        client,
        "vm",
        filters=build_filters(name=name, status=status),
        limit=limit,
        offset=offset,
    )


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_vms(
    name: VmName | None = None,
    status: str | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> ListResult:
    """List virtual machines (paginated)."""
    return do_list_vms(runtime.get_client(), name=name, status=status, limit=limit, offset=offset)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_vm(name: VmName) -> dict[str, Any]:
    """Get one virtual machine by name."""
    return one(runtime.get_client(), "vm", build_filters(name=name), f"VM {name!r}")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_vm_status(name: VmName) -> dict[str, Any]:
    """Get the power state of a virtual machine."""
    client = runtime.get_client()
    return client.call("vm.status", _vm_id(client, name))


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_vm_console(name: VmName) -> dict[str, Any]:
    """Get console connection information for a virtual machine."""
    client = runtime.get_client()
    return client.call("vm.get_console", _vm_id(client, name))


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_vm_display_web_uri(name: VmName) -> dict[str, Any]:
    """Get the web display URI for a VM's VNC/SPICE console."""
    client = runtime.get_client()
    return client.call("vm.get_display_web_uri", _vm_id(client, name))


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_vm_devices(name: VmName) -> list[dict[str, Any]]:
    """List devices attached to a virtual machine."""
    client = runtime.get_client()
    return client.call("vm.device.query", build_filters(vm=_vm_id(client, name)))


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_vm_available_memory() -> int:
    """Get memory available for VM allocation."""
    return runtime.get_client().call("vm.get_available_memory")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_vm_cpu_model_choices() -> dict[str, str]:
    """List CPU model choices for VMs."""
    return runtime.get_client().call("vm.cpu_model_choices")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_vm_guest_architecture_choices() -> dict[str, list[str]]:
    """List guest architecture and machine choices."""
    return runtime.get_client().call("vm.guest_architecture_and_machine_choices")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_vm_bootloader_ovmf_choices() -> dict[str, str]:
    """List OVMF bootloader choices."""
    return runtime.get_client().call("vm.bootloader_ovmf_choices")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_vm_resolution_choices() -> dict[str, str]:
    """List display resolution choices."""
    return runtime.get_client().call("vm.resolution_choices")


# --- Writes ----------------------------------------------------------------


def _register_start_vm() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def start_vm(name: VmName, wait: Wait = True) -> WriteResult:
        """Start a virtual machine."""
        return job_call(runtime.get_client(), "vm.start", name, wait=wait)


def _register_stop_vm() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def stop_vm(
        name: VmName,
        force: bool = False,
        wait: Wait = True,
        confirm: Confirm = False,
    ) -> WriteResult:
        """Stop a virtual machine, optionally forcing a power off."""
        runtime.require_confirm(confirm, "stop_vm")
        return job_call(runtime.get_client(), "vm.stop", name, {"force": force}, wait=wait)


def _register_restart_vm() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def restart_vm(
        name: VmName,
        force: bool = False,
        wait: Wait = True,
        confirm: Confirm = False,
    ) -> WriteResult:
        """Restart a virtual machine."""
        runtime.require_confirm(confirm, "restart_vm")
        return job_call(runtime.get_client(), "vm.restart", name, {"force": force}, wait=wait)


def _register_poweroff_vm() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def poweroff_vm(name: VmName, wait: Wait = True, confirm: Confirm = False) -> WriteResult:
        """Hard power off a virtual machine."""
        runtime.require_confirm(confirm, "poweroff_vm")
        return job_call(runtime.get_client(), "vm.poweroff", name, wait=wait)


def _register_suspend_vm() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def suspend_vm(name: VmName, wait: Wait = True) -> WriteResult:
        """Suspend a virtual machine."""
        return job_call(runtime.get_client(), "vm.suspend", name, wait=wait)


def _register_resume_vm() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def resume_vm(name: VmName, wait: Wait = True) -> WriteResult:
        """Resume a suspended virtual machine."""
        return job_call(runtime.get_client(), "vm.resume", name, wait=wait)


def _register_create_vm() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def create_vm(
        name: VmName,
        description: str | None = None,
        vcpus: int = 2,
        memory: int = 2048,
        bootloader: str = "UEFI",
        cpu_model: str = "host-passthrough",
        machine: str = "q35",
        autostart: bool = False,
        timezone: str = "UTC",
        shutdown_timeout: int = 90,
        devices: list[dict[str, Any]] | None = None,
        wait: Wait = True,
    ) -> WriteResult:
        """Create a virtual machine."""
        body: dict[str, Any] = {
            "name": name,
            "vcpus": vcpus,
            "memory": memory,
            "bootloader": bootloader,
            "cpu_model": cpu_model,
            "machine": machine,
            "autostart": autostart,
            "timezone": timezone,
            "shutdown_timeout": shutdown_timeout,
        }
        if description:
            body["description"] = description
        if devices:
            body["devices"] = devices
        return job_call(runtime.get_client(), "vm.create", body, wait=wait)


def _register_delete_vm() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def delete_vm(
        name: VmName,
        force: bool = False,
        wait: Wait = True,
        confirm: Confirm = False,
    ) -> WriteResult:
        """Delete a virtual machine."""
        runtime.require_confirm(confirm, "delete_vm")
        return job_call(runtime.get_client(), "vm.delete", name, {"force": force}, wait=wait)


def _register_update_vm() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def update_vm(name: VmName, properties: Properties, wait: Wait = True) -> WriteResult:
        """Update a virtual machine configuration."""
        return job_call(runtime.get_client(), "vm.update", name, properties, wait=wait)


def _register_clone_vm() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def clone_vm(
        name: VmName,
        new_name: VmName,
        description: str | None = None,
        wait: Wait = True,
    ) -> WriteResult:
        """Clone a virtual machine."""
        body: dict[str, Any] = {"new_name": new_name}
        if description:
            body["description"] = description
        return job_call(runtime.get_client(), "vm.clone", name, body, wait=wait)


def _register_vm_device_create() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def vm_device_create(
        vm: VmName, dtype: str, attributes: dict[str, Any], wait: Wait = True
    ) -> WriteResult:
        """Add a device to a virtual machine."""
        body = {"vm": vm, "dtype": dtype, "attributes": attributes}
        return job_call(runtime.get_client(), "vm.device.create", body, wait=wait)


def _register_vm_device_delete() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def vm_device_delete(
        vm: VmName,
        device_id: Id,
        wait: Wait = True,
        confirm: Confirm = False,
    ) -> WriteResult:
        """Remove a device from a virtual machine."""
        runtime.require_confirm(confirm, "vm_device_delete")
        return job_call(runtime.get_client(), "vm.device.delete", vm, device_id, wait=wait)


def _register_vm_device_update() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def vm_device_update(
        vm: VmName,
        device_id: Id,
        attributes: dict[str, Any],
        wait: Wait = True,
    ) -> WriteResult:
        """Update a virtual machine device."""
        return job_call(
            runtime.get_client(),
            "vm.device.update",
            vm,
            device_id,
            attributes,
            wait=wait,
        )


_WRITE_REGISTRARS = (
    _register_start_vm,
    _register_stop_vm,
    _register_restart_vm,
    _register_poweroff_vm,
    _register_suspend_vm,
    _register_resume_vm,
    _register_create_vm,
    _register_delete_vm,
    _register_update_vm,
    _register_clone_vm,
    _register_vm_device_create,
    _register_vm_device_delete,
    _register_vm_device_update,
)


def register_writes() -> None:
    """Register this domain's write tools."""
    for register in _WRITE_REGISTRARS:
        register()


__all__ = [
    "do_list_vms",
    "get_vm",
    "get_vm_available_memory",
    "get_vm_console",
    "get_vm_display_web_uri",
    "get_vm_status",
    "list_vm_bootloader_ovmf_choices",
    "list_vm_cpu_model_choices",
    "list_vm_devices",
    "list_vm_guest_architecture_choices",
    "list_vm_resolution_choices",
    "list_vms",
    "register_writes",
]
