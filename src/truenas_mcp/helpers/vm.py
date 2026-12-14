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


def do_get_vm(client: TruenasClientHandle, name: VmName) -> dict[str, Any]:
    return one(client, "vm", build_filters(name=name), f"VM {name!r}")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_vm(name: VmName) -> dict[str, Any]:
    """Get one virtual machine by name."""
    return do_get_vm(runtime.get_client(), name=name)


def do_get_vm_status(client: TruenasClientHandle, name: VmName) -> dict[str, Any]:
    return client.call("vm.status", _vm_id(client, name))


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_vm_status(name: VmName) -> dict[str, Any]:
    """Get the power state of a virtual machine."""
    return do_get_vm_status(runtime.get_client(), name=name)


def do_get_vm_console(client: TruenasClientHandle, name: VmName) -> str:
    return client.call("vm.get_console", _vm_id(client, name))


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_vm_console(name: VmName) -> str:
    """Get the console connection string for a virtual machine."""
    return do_get_vm_console(runtime.get_client(), name=name)


def do_get_vm_display_web_uri(client: TruenasClientHandle, name: VmName) -> dict[str, Any]:
    return client.call("vm.get_display_web_uri", _vm_id(client, name))


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_vm_display_web_uri(name: VmName) -> dict[str, Any]:
    """Get the web display URI for a VM's VNC/SPICE console."""
    return do_get_vm_display_web_uri(runtime.get_client(), name=name)


def do_list_vm_devices(client: TruenasClientHandle, name: VmName) -> list[dict[str, Any]]:
    return client.call("vm.device.query", build_filters(vm=_vm_id(client, name)))


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_vm_devices(name: VmName) -> list[dict[str, Any]]:
    """List devices attached to a virtual machine."""
    return do_list_vm_devices(runtime.get_client(), name=name)


def do_get_vm_available_memory(client: TruenasClientHandle) -> int:
    return client.call("vm.get_available_memory")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_vm_available_memory() -> int:
    """Get memory available for VM allocation."""
    return do_get_vm_available_memory(runtime.get_client())


def do_list_vm_cpu_model_choices(client: TruenasClientHandle) -> dict[str, str]:
    return client.call("vm.cpu_model_choices")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_vm_cpu_model_choices() -> dict[str, str]:
    """List CPU model choices for VMs."""
    return do_list_vm_cpu_model_choices(runtime.get_client())


def do_list_vm_guest_architecture_choices(client: TruenasClientHandle) -> dict[str, list[str]]:
    return client.call("vm.guest_architecture_and_machine_choices")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_vm_guest_architecture_choices() -> dict[str, list[str]]:
    """List guest architecture and machine choices."""
    return do_list_vm_guest_architecture_choices(runtime.get_client())


def do_list_vm_bootloader_ovmf_choices(client: TruenasClientHandle) -> dict[str, str]:
    return client.call("vm.bootloader_ovmf_choices")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_vm_bootloader_ovmf_choices() -> dict[str, str]:
    """List OVMF bootloader choices."""
    return do_list_vm_bootloader_ovmf_choices(runtime.get_client())


def do_list_vm_resolution_choices(client: TruenasClientHandle) -> dict[str, str]:
    return client.call("vm.resolution_choices")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_vm_resolution_choices() -> dict[str, str]:
    """List display resolution choices."""
    return do_list_vm_resolution_choices(runtime.get_client())


# --- Writes ----------------------------------------------------------------


def do_start_vm(client: TruenasClientHandle, name: VmName, wait: Wait = True) -> WriteResult:
    return job_call(client, "vm.start", name, wait=wait)


def _register_start_vm() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def start_vm(name: VmName, wait: Wait = True) -> WriteResult:
        """Start a virtual machine."""
        return do_start_vm(runtime.get_client(), name=name, wait=wait)


def do_stop_vm(
    client: TruenasClientHandle,
    name: VmName,
    force: bool = False,
    wait: Wait = True,
    confirm: Confirm = False,
) -> WriteResult:
    runtime.require_confirm(confirm, "stop_vm")
    return job_call(client, "vm.stop", name, {"force": force}, wait=wait)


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
        return do_stop_vm(runtime.get_client(), name=name, force=force, wait=wait, confirm=confirm)


def do_restart_vm(
    client: TruenasClientHandle,
    name: VmName,
    force: bool = False,
    wait: Wait = True,
    confirm: Confirm = False,
) -> WriteResult:
    runtime.require_confirm(confirm, "restart_vm")
    return job_call(client, "vm.restart", name, {"force": force}, wait=wait)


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
        return do_restart_vm(
            runtime.get_client(), name=name, force=force, wait=wait, confirm=confirm
        )


def do_poweroff_vm(
    client: TruenasClientHandle, name: VmName, wait: Wait = True, confirm: Confirm = False
) -> WriteResult:
    runtime.require_confirm(confirm, "poweroff_vm")
    return job_call(client, "vm.poweroff", name, wait=wait)


def _register_poweroff_vm() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def poweroff_vm(name: VmName, wait: Wait = True, confirm: Confirm = False) -> WriteResult:
        """Hard power off a virtual machine."""
        return do_poweroff_vm(runtime.get_client(), name=name, wait=wait, confirm=confirm)


def do_suspend_vm(client: TruenasClientHandle, name: VmName, wait: Wait = True) -> WriteResult:
    return job_call(client, "vm.suspend", name, wait=wait)


def _register_suspend_vm() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def suspend_vm(name: VmName, wait: Wait = True) -> WriteResult:
        """Suspend a virtual machine."""
        return do_suspend_vm(runtime.get_client(), name=name, wait=wait)


def do_resume_vm(client: TruenasClientHandle, name: VmName, wait: Wait = True) -> WriteResult:
    return job_call(client, "vm.resume", name, wait=wait)


def _register_resume_vm() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def resume_vm(name: VmName, wait: Wait = True) -> WriteResult:
        """Resume a suspended virtual machine."""
        return do_resume_vm(runtime.get_client(), name=name, wait=wait)


def do_create_vm(
    client: TruenasClientHandle,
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
    return job_call(client, "vm.create", body, wait=wait)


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
        return do_create_vm(
            runtime.get_client(),
            name=name,
            description=description,
            vcpus=vcpus,
            memory=memory,
            bootloader=bootloader,
            cpu_model=cpu_model,
            machine=machine,
            autostart=autostart,
            timezone=timezone,
            shutdown_timeout=shutdown_timeout,
            devices=devices,
            wait=wait,
        )


def do_delete_vm(
    client: TruenasClientHandle,
    name: VmName,
    force: bool = False,
    wait: Wait = True,
    confirm: Confirm = False,
) -> WriteResult:
    runtime.require_confirm(confirm, "delete_vm")
    return job_call(client, "vm.delete", name, {"force": force}, wait=wait)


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
        return do_delete_vm(
            runtime.get_client(), name=name, force=force, wait=wait, confirm=confirm
        )


def do_update_vm(
    client: TruenasClientHandle, name: VmName, properties: Properties, wait: Wait = True
) -> WriteResult:
    return job_call(client, "vm.update", name, properties, wait=wait)


def _register_update_vm() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def update_vm(name: VmName, properties: Properties, wait: Wait = True) -> WriteResult:
        """Update a virtual machine configuration."""
        return do_update_vm(runtime.get_client(), name=name, properties=properties, wait=wait)


def do_clone_vm(
    client: TruenasClientHandle,
    name: VmName,
    new_name: VmName,
    description: str | None = None,
    wait: Wait = True,
) -> WriteResult:
    body: dict[str, Any] = {"new_name": new_name}
    if description:
        body["description"] = description
    return job_call(client, "vm.clone", name, body, wait=wait)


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
        return do_clone_vm(
            runtime.get_client(), name=name, new_name=new_name, description=description, wait=wait
        )


def do_vm_device_create(
    client: TruenasClientHandle,
    vm: VmName,
    dtype: str,
    attributes: dict[str, Any],
    wait: Wait = True,
) -> WriteResult:
    body = {"vm": vm, "dtype": dtype, "attributes": attributes}
    return job_call(client, "vm.device.create", body, wait=wait)


def _register_vm_device_create() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def vm_device_create(
        vm: VmName, dtype: str, attributes: dict[str, Any], wait: Wait = True
    ) -> WriteResult:
        """Add a device to a virtual machine."""
        return do_vm_device_create(
            runtime.get_client(), vm=vm, dtype=dtype, attributes=attributes, wait=wait
        )


def do_vm_device_delete(
    client: TruenasClientHandle,
    vm: VmName,
    device_id: Id,
    wait: Wait = True,
    confirm: Confirm = False,
) -> WriteResult:
    runtime.require_confirm(confirm, "vm_device_delete")
    return job_call(client, "vm.device.delete", vm, device_id, wait=wait)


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
        return do_vm_device_delete(
            runtime.get_client(), vm=vm, device_id=device_id, wait=wait, confirm=confirm
        )


def do_vm_device_update(
    client: TruenasClientHandle,
    vm: VmName,
    device_id: Id,
    attributes: dict[str, Any],
    wait: Wait = True,
) -> WriteResult:
    return job_call(
        client,
        "vm.device.update",
        vm,
        device_id,
        attributes,
        wait=wait,
    )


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
        return do_vm_device_update(
            runtime.get_client(), vm=vm, device_id=device_id, attributes=attributes, wait=wait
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
    "do_clone_vm",
    "do_create_vm",
    "do_delete_vm",
    "do_get_vm",
    "do_get_vm_available_memory",
    "do_get_vm_console",
    "do_get_vm_display_web_uri",
    "do_get_vm_status",
    "do_list_vm_bootloader_ovmf_choices",
    "do_list_vm_cpu_model_choices",
    "do_list_vm_devices",
    "do_list_vm_guest_architecture_choices",
    "do_list_vm_resolution_choices",
    "do_list_vms",
    "do_poweroff_vm",
    "do_restart_vm",
    "do_resume_vm",
    "do_start_vm",
    "do_stop_vm",
    "do_suspend_vm",
    "do_update_vm",
    "do_vm_device_create",
    "do_vm_device_delete",
    "do_vm_device_update",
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
