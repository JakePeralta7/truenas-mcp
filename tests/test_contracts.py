"""Structural contracts: registry, docs, env, and module boundaries."""

from __future__ import annotations

import asyncio
import re
from pathlib import Path

import pytest

from truenas_mcp import helpers, runtime, server
from truenas_mcp.settings import load_settings

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "truenas_mcp"
README = (ROOT / "README.md").read_text(encoding="utf-8", errors="replace")
ENV_EXAMPLE = (ROOT / ".env.example").read_text(encoding="utf-8")

EXPECTED_TOOLS = set(
    """
    activate_boot_environment
    app_image_delete
    app_image_pull
    app_ix_volume_create
    app_registry_create
    app_registry_delete
    chown
    clone_vm
    create_acl_template
    create_boot_environment
    create_certificate
    create_dataset
    create_group
    create_nfs_share
    create_ntp_server
    create_pool
    create_scrub
    create_smb_share
    create_snapshot
    create_snapshot_task
    create_user
    create_vm
    delete_acl_template
    delete_app
    delete_certificate
    delete_dataset
    delete_group
    delete_nfs_share
    delete_ntp_server
    delete_pool
    delete_smb_share
    delete_snapshot
    delete_snapshot_task
    delete_user
    delete_vm
    export_pool
    get_acl
    get_acl_template
    get_acl_template_by_path
    get_app
    get_app_latest
    get_boot_environment
    get_dataset
    get_disk_info
    get_disk_temperature_alerts
    get_fips_available
    get_fips_enabled
    get_group
    get_ipmi_status
    get_next_gid
    get_next_uid
    get_nfs_config
    get_nfs_share
    get_pool
    get_pool_status
    get_scrub
    get_smb_acl
    get_smb_config
    get_smb_presets
    get_smb_share
    get_system_general_config
    get_system_info
    get_system_security_config
    get_system_security_info
    get_user
    get_vm
    get_vm_available_memory
    get_vm_console
    get_vm_display_web_uri
    get_vm_status
    group_has_password_enabled_user
    has_local_administrator_set_up
    import_pool
    list_acl_templates
    list_app_categories
    list_app_certificate_choices
    list_app_gpu_choices
    list_app_images
    list_app_ip_choices
    list_app_ix_volumes
    list_app_registries
    list_app_used_ports
    list_apps
    list_available_apps
    list_boot_environments
    list_certificate_acme_server_choices
    list_certificate_country_choices
    list_certificate_ec_curve_choices
    list_certificate_extended_key_usage_choices
    list_certificates
    list_datasets
    list_directory
    list_disks
    list_groups
    list_interfaces
    list_nfs_bindip_choices
    list_nfs_shares
    list_ntp_servers
    list_outdated_app_images
    list_pools
    list_scrubs
    list_smb_bindip_choices
    list_smb_shares
    list_smb_unixcharset_choices
    list_snapshot_tasks
    list_snapshots
    list_system_country_choices
    list_user_shell_choices
    list_users
    list_vm_bootloader_ovmf_choices
    list_vm_cpu_model_choices
    list_vm_devices
    list_vm_guest_architecture_choices
    list_vm_resolution_choices
    list_vms
    mkdir
    poweroff_vm
    read_file
    reboot
    redeploy_app
    renew_user_2fa_secret
    restart_app
    restart_vm
    resume_vm
    rollback_snapshot
    run_pool_scrub
    set_acl
    set_permissions
    set_smb_acl
    set_user_password
    shutdown
    start_app
    start_vm
    stat
    stop_app
    stop_vm
    suspend_vm
    unset_user_2fa_secret
    update_acl_template
    update_app
    update_dataset
    update_group
    update_nfs_config
    update_nfs_share
    update_smb_config
    update_smb_share
    update_system_general
    update_system_security
    update_user
    update_vm
    vm_device_create
    vm_device_delete
    vm_device_update
    write_file
    """.split()
)

DESTRUCTIVE = {
    name
    for name in EXPECTED_TOOLS
    if name.startswith(
        (
            "delete_",
            "set_",
            "write_",
            "rollback_",
            "chown",
            "reboot",
            "shutdown",
            "poweroff_",
            "stop_",
            "restart_",
        )
    )
} | {
    "activate_boot_environment",
    "app_image_delete",
    "app_registry_delete",
    "create_pool",
    "export_pool",
    "unset_user_2fa_secret",
    "vm_device_delete",
}

_ENV_LITERAL = re.compile(r"TRUENAS_[A-Z0-9_]+")
_ENV_READ = re.compile(
    r"""(?:os\.environ|env)(?:\[\s*["']([A-Za-z_][A-Za-z0-9_]*)["']|\.get\(\s*["']([A-Za-z_][A-Za-z0-9_]*)["'])"""
)


READ_TOOLS = {
    name
    for name in EXPECTED_TOOLS
    if name.startswith(("list_", "get_", "read_", "stat", "has_", "group_has_"))
}


def _tools() -> list[object]:
    return asyncio.run(runtime.mcp.list_tools())


def test_registered_tool_names_match_the_plan() -> None:
    names = {tool.name for tool in _tools()}
    assert names == EXPECTED_TOOLS


def test_readme_documents_every_tool() -> None:
    documented = set(re.findall(r"^\|\s+`([a-z0-9_]+)`", README, re.MULTILINE))
    assert documented == EXPECTED_TOOLS


def test_tool_annotations_match_their_category() -> None:
    for tool in _tools():
        annotations = tool.annotations
        assert annotations is not None, tool.name
        if tool.name in READ_TOOLS:
            assert annotations.read_only_hint is True, tool.name
            assert annotations.destructive_hint is False, tool.name
        else:
            assert annotations.read_only_hint is False, tool.name
            assert annotations.open_world_hint is True, tool.name


def test_destructive_tools_are_marked_destructive() -> None:
    for tool in _tools():
        assert tool.annotations is not None, tool.name
        if tool.name in DESTRUCTIVE:
            assert tool.annotations.destructive_hint is True, tool.name
        else:
            assert tool.annotations.destructive_hint is False, tool.name


def test_tool_descriptions_are_one_line() -> None:
    for tool in _tools():
        assert tool.description, tool.name
        assert "\n" not in tool.description, tool.name


def test_no_tool_exposes_a_kwargs_string() -> None:
    for tool in _tools():
        properties = (tool.input_schema or {}).get("properties", {})
        assert "kwargs" not in properties, tool.name


def _has_description(schema: dict) -> bool:
    if schema.get("description"):
        return True
    return any(branch.get("description") for branch in schema.get("anyOf", []))


def test_key_parameters_have_descriptions() -> None:
    described = {"name", "limit", "offset", "confirm", "properties", "path", "sel"}
    for tool in _tools():
        for name, schema in (tool.input_schema or {}).get("properties", {}).items():
            if name in described:
                assert _has_description(schema), f"{tool.name}.{name}"


def test_list_output_schema_is_the_envelope() -> None:
    tool = next(tool for tool in _tools() if tool.name == "list_pools")
    assert tool.output_schema is not None
    assert set(tool.output_schema["properties"]) == {
        "items",
        "returned_count",
        "has_more",
        "next_offset",
        "query_id",
    }


def test_read_only_mode_skips_write_registration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    called: list[bool] = []
    monkeypatch.setattr(helpers, "register_writes", lambda: called.append(True))

    server.register_helpers(read_only=True)
    assert called == []

    server.register_helpers(read_only=False)
    assert called == [True]


def test_only_client_imports_the_driver() -> None:
    importers = {
        path.name for path in SRC.rglob("*.py") if "pytruenas" in path.read_text(encoding="utf-8")
    }
    assert importers == {"client.py"}, importers


def test_helpers_do_not_read_the_environment() -> None:
    for path in (SRC / "helpers").glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "os.environ" not in text, path.name
        assert "TRUENAS_" not in text, path.name


def test_env_contract() -> None:
    documented = set(re.findall(r"^([A-Z][A-Z0-9_]*)=", ENV_EXAMPLE, re.MULTILINE))
    used: set[str] = set()
    for path in SRC.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        used.update(_ENV_LITERAL.findall(text))
        for match in _ENV_READ.finditer(text):
            key = match.group(1) or match.group(2)
            if key:
                used.add(key)
    assert used <= documented, f"undocumented env vars: {sorted(used - documented)}"


def test_boot_check_with_env_example() -> None:
    env = dict(re.findall(r"^([A-Z][A-Z0-9_]*)=(.*)$", ENV_EXAMPLE, re.MULTILINE))
    settings = load_settings(env)
    assert settings.url == "wss://nas.example.com/api/current"
    assert settings.read_only is True
    assert settings.max_rows == 1000
    assert {tool.name for tool in _tools()} == EXPECTED_TOOLS


def test_every_tool_has_a_do_layer_function() -> None:
    from truenas_mcp.helpers import app, filesystem, pool, sharing, system, user, vm

    modules = (app, filesystem, pool, sharing, system, user, vm)
    do_names = {name for module in modules for name in vars(module) if name.startswith("do_")}
    assert do_names == {f"do_{name}" for name in EXPECTED_TOOLS}
