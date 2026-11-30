"""System, hardware, disk, network and certificate management tools."""

from __future__ import annotations

from typing import Any

from truenas_mcp import runtime
from truenas_mcp.client import TruenasClientHandle, build_filters
from truenas_mcp.helpers._shared import job_call, one, paged
from truenas_mcp.results import ListResult, WriteResult
from truenas_mcp.schema import (
    Confirm,
    DiskNames,
    Id,
    Limit,
    Name,
    Offset,
    Properties,
    Wait,
)

# --- System information ----------------------------------------------------


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_system_info() -> dict[str, Any]:
    """Get general system information."""
    return runtime.get_client().call("system.info")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_system_general_config() -> dict[str, Any]:
    """Get general system configuration."""
    return runtime.get_client().call("system.general.config")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_system_security_info() -> dict[str, Any]:
    """Get security information (including FIPS state)."""
    client = runtime.get_client()
    return {
        "config": client.call("system.security.config"),
        "fips_available": bool(client.call("system.security.info.fips_available")),
        "fips_enabled": bool(client.call("system.security.info.fips_enabled")),
    }


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_system_security_config() -> dict[str, Any]:
    """Get security configuration."""
    return runtime.get_client().call("system.security.config")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_fips_available() -> bool:
    """Report whether FIPS mode is available."""
    return bool(runtime.get_client().call("system.security.info.fips_available"))


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_fips_enabled() -> bool:
    """Report whether FIPS mode is enabled."""
    return bool(runtime.get_client().call("system.security.info.fips_enabled"))


# --- NTP -------------------------------------------------------------------


def do_list_ntp_servers(
    client: TruenasClientHandle, *, limit: int = 50, offset: int = 0
) -> ListResult:
    return paged(client, "system.ntpserver", limit=limit, offset=offset)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_ntp_servers(limit: Limit = 50, offset: Offset = 0) -> ListResult:
    """List NTP servers (paginated)."""
    return do_list_ntp_servers(runtime.get_client(), limit=limit, offset=offset)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_system_country_choices() -> dict[str, str]:
    """List country choices accepted by system and certificate tools."""
    return runtime.get_client().call("system.general.country_choices")


# --- Disks -----------------------------------------------------------------


def do_list_disks(
    client: TruenasClientHandle,
    *,
    name: str | None = None,
    serial: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> ListResult:
    return paged(
        client,
        "disk",
        filters=build_filters(name=name, serial=serial),
        limit=limit,
        offset=offset,
    )


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_disks(
    name: Name | None = None,
    serial: str | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> ListResult:
    """List physical disks (paginated)."""
    return do_list_disks(runtime.get_client(), name=name, serial=serial, limit=limit, offset=offset)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_disk_temperature_alerts(names: DiskNames = None) -> list[dict[str, Any]]:
    """Get current disk temperature alerts."""
    client = runtime.get_client()
    if not names:
        names = [row["name"] for row in client.query("disk")]
    return client.call("disk.temperature_alerts", names)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_disk_info(name: Name) -> dict[str, Any]:
    """Get detailed hardware information for one disk."""
    client = runtime.get_client()
    disks = client.call("device.get_info", {"type": "DISK"})
    info = disks.get(name) if isinstance(disks, dict) else None
    if not isinstance(info, dict):
        raise runtime.TruenasMcpError("NOT_FOUND", f"Disk {name!r} not found")
    return info


# --- Network ---------------------------------------------------------------


def do_list_interfaces(
    client: TruenasClientHandle,
    *,
    name: str | None = None,
    type: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> ListResult:
    return paged(
        client,
        "interface",
        filters=build_filters(name=name, type=type),
        limit=limit,
        offset=offset,
    )


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_interfaces(
    name: Name | None = None,
    type: str | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> ListResult:
    """List network interfaces (paginated)."""
    return do_list_interfaces(
        runtime.get_client(), name=name, type=type, limit=limit, offset=offset
    )


# --- Certificates ----------------------------------------------------------


def do_list_certificates(
    client: TruenasClientHandle,
    *,
    name: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> ListResult:
    return paged(
        client,
        "certificate",
        filters=build_filters(name=name),
        limit=limit,
        offset=offset,
    )


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_certificates(
    name: Name | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> ListResult:
    """List SSL certificates (paginated)."""
    return do_list_certificates(runtime.get_client(), name=name, limit=limit, offset=offset)


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_certificate_acme_server_choices() -> dict[str, str]:
    """List ACME server choices."""
    return runtime.get_client().call("certificate.acme_server_choices")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_certificate_country_choices() -> dict[str, str]:
    """List country choices for certificates."""
    return runtime.get_client().call("certificate.country_choices")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_certificate_ec_curve_choices() -> dict[str, str]:
    """List elliptic-curve choices."""
    return runtime.get_client().call("certificate.ec_curve_choices")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_certificate_extended_key_usage_choices() -> dict[str, str]:
    """List extended key usage choices."""
    return runtime.get_client().call("certificate.extended_key_usage_choices")


# --- IPMI and boot environments -------------------------------------------


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_ipmi_status() -> bool:
    """Report whether IPMI is loaded."""
    return bool(runtime.get_client().call("ipmi.is_loaded"))


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def list_boot_environments() -> list[dict[str, Any]]:
    """List boot environments."""
    return runtime.get_client().call("boot.environment.query")


@runtime.mcp.tool(annotations=runtime.READ_ONLY)
@runtime.truenas_errors
def get_boot_environment(name: Name) -> dict[str, Any]:
    """Get one boot environment."""
    return one(
        runtime.get_client(),
        "boot.environment",
        build_filters(id=name),
        f"Boot environment {name!r}",
    )


# --- System writes ---------------------------------------------------------


def _register_reboot() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def reboot(delay: int = 0, confirm: Confirm = False) -> WriteResult:
        """Reboot the appliance after an optional delay in seconds."""
        runtime.require_confirm(confirm, "reboot")
        return job_call(runtime.get_client(), "system.reboot", delay, wait=True)


def _register_shutdown() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def shutdown(delay: int = 0, confirm: Confirm = False) -> WriteResult:
        """Shut the appliance down after an optional delay in seconds."""
        runtime.require_confirm(confirm, "shutdown")
        return job_call(runtime.get_client(), "system.shutdown", delay, wait=True)


def _register_update_general() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def update_system_general(properties: Properties) -> WriteResult:
        """Update general system configuration fields."""
        return job_call(runtime.get_client(), "system.general.update", properties, wait=True)


def _register_update_security() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def update_system_security(properties: Properties) -> WriteResult:
        """Update system security configuration fields."""
        return job_call(runtime.get_client(), "system.security.update", properties, wait=True)


def _register_create_ntp_server() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def create_ntp_server(
        address: str,
        burst: bool = False,
        iburst: bool = True,
        prefer: bool = False,
        minpoll: int = 6,
        maxpoll: int = 10,
        wait: Wait = True,
    ) -> WriteResult:
        """Create an NTP server configuration."""
        body = {
            "address": address,
            "burst": burst,
            "iburst": iburst,
            "prefer": prefer,
            "minpoll": minpoll,
            "maxpoll": maxpoll,
        }
        return job_call(runtime.get_client(), "system.ntpserver.create", body, wait=wait)


def _register_delete_ntp_server() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def delete_ntp_server(id: Id, wait: Wait = True, confirm: Confirm = False) -> WriteResult:
        """Delete an NTP server configuration."""
        runtime.require_confirm(confirm, "delete_ntp_server")
        return job_call(runtime.get_client(), "system.ntpserver.delete", id, wait=wait)


def _register_create_certificate() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def create_certificate(
        name: Name,
        type: str,
        country: str,
        state: str,
        city: str,
        organization: str,
        organizational_unit: str | None = None,
        common_name: str | None = None,
        email: str | None = None,
        key_type: str = "RSA",
        key_length: int = 2048,
        ec_curve: str | None = None,
        san: list[str] | None = None,
        extended_key_usage: list[str] | None = None,
        lifetime: int = 365,
        wait: Wait = True,
    ) -> WriteResult:
        """Create a certificate or CSR."""
        body: dict[str, Any] = {
            "name": name,
            "type": type,
            "country": country,
            "state": state,
            "city": city,
            "organization": organization,
            "key_type": key_type,
            "key_length": key_length,
            "lifetime": lifetime,
        }
        if organizational_unit:
            body["organizational_unit"] = organizational_unit
        if common_name:
            body["common_name"] = common_name
        if email:
            body["email"] = email
        if ec_curve:
            body["ec_curve"] = ec_curve
        if san:
            body["san"] = san
        if extended_key_usage:
            body["extended_key_usage"] = extended_key_usage
        return job_call(runtime.get_client(), "certificate.create", body, wait=wait)


def _register_delete_certificate() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def delete_certificate(id: Id, wait: Wait = True, confirm: Confirm = False) -> WriteResult:
        """Delete a certificate."""
        runtime.require_confirm(confirm, "delete_certificate")
        return job_call(runtime.get_client(), "certificate.delete", id, wait=wait)


def _register_activate_boot_environment() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_DESTRUCTIVE)
    @runtime.truenas_errors
    def activate_boot_environment(
        name: Name,
        reboot: bool = False,
        confirm: Confirm = False,
    ) -> WriteResult:
        """Activate a boot environment, optionally rebooting afterwards."""
        runtime.require_confirm(confirm, "activate_boot_environment")
        client = runtime.get_client()
        result = job_call(client, "boot.environment.activate", name, wait=True)
        if reboot:
            job_call(client, "system.reboot", 0, wait=False)
        return result


def _register_create_boot_environment() -> None:
    @runtime.mcp.tool(annotations=runtime.WRITE_SAFE)
    @runtime.truenas_errors
    def create_boot_environment(
        name: Name,
        source: str | None = None,
        wait: Wait = True,
    ) -> WriteResult:
        """Create a boot environment, optionally cloned from a source."""
        body: dict[str, Any] = {"name": name}
        if source:
            body["source"] = source
        return job_call(runtime.get_client(), "boot.environment.create", body, wait=wait)


_WRITE_REGISTRARS = (
    _register_reboot,
    _register_shutdown,
    _register_update_general,
    _register_update_security,
    _register_create_ntp_server,
    _register_delete_ntp_server,
    _register_create_certificate,
    _register_delete_certificate,
    _register_activate_boot_environment,
    _register_create_boot_environment,
)


def register_writes() -> None:
    """Register this domain's write tools."""
    for register in _WRITE_REGISTRARS:
        register()


__all__ = [
    "do_list_certificates",
    "do_list_disks",
    "do_list_interfaces",
    "do_list_ntp_servers",
    "get_boot_environment",
    "get_disk_info",
    "get_disk_temperature_alerts",
    "get_fips_available",
    "get_fips_enabled",
    "get_ipmi_status",
    "get_system_general_config",
    "get_system_info",
    "get_system_security_config",
    "get_system_security_info",
    "list_boot_environments",
    "list_certificate_acme_server_choices",
    "list_certificate_country_choices",
    "list_certificate_ec_curve_choices",
    "list_certificate_extended_key_usage_choices",
    "list_certificates",
    "list_disks",
    "list_interfaces",
    "list_ntp_servers",
    "list_system_country_choices",
    "register_writes",
]
