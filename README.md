# truenas-mcp

An MCP server (stdio) for the TrueNAS middleware JSON-RPC API. It exposes
pools, datasets, snapshots, VMs, applications, users, groups, SMB/NFS shares,
filesystem operations, disks, certificates and system configuration as MCP
tools.

Built with the official [`mcp`](https://pypi.org/project/mcp/) SDK v2 and
[`pytruenas`](https://pypi.org/project/pytruenas/). Connection details come
from environment variables; one authenticated client serves the process.

Targets the **TrueNAS 27** middleware API: name-based tools resolve the
numeric ids that v27 methods take, and model-payload methods receive the
dict their schema declares.

> **Safety model:** reads are always available. Write tools are only
> registered when `TRUENAS_READ_ONLY=false`. Destructive tools additionally
> require `confirm=true`, and long-running middleware operations expose
> `wait` (default `true`) so a caller either receives the finished job result
> or an explicit `job_id`. These are defense-in-depth measures, not a
> substitute for access control in TrueNAS: use a dedicated, least-privilege
> API key and never an administrator account for routine automation.

## Configuration

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `TRUENAS_URL` | yes* | — | Middleware WebSocket URL, e.g. `wss://nas.example.com/api/current` |
| `TRUENAS_API_KEY` | yes* | — | API key for the configured user |
| `TRUENAS_USERNAME` | no | — | Username for API-key auth (TrueNAS 26+) |
| `TRUENAS_VERIFY_SSL` | no | `true` | Verify the appliance TLS certificate |
| `TRUENAS_TIMEOUT` | no | `30` | Connect and per-call timeout, seconds |
| `TRUENAS_JOB_TIMEOUT` | no | `300` | Maximum wait for a middleware job, seconds |
| `TRUENAS_MAX_ROWS` | no | `1000` | Hard cap on rows returned by a list tool |
| `TRUENAS_READ_ONLY` | no | `true` | Do not register any write tool (default); set `false` for writes |
| `TRUENAS_LOCAL` | no | `false` | Use the local middleware unix socket (no URL/key) |

\*Either `TRUENAS_URL` + `TRUENAS_API_KEY`, or `TRUENAS_LOCAL=true`, is
required. Booleans accept `true/false/1/0/yes/no/on/off` (case-insensitive);
invalid values abort startup. `.env.example` is the canonical list.

When running on the TrueNAS host itself:

```bash
TRUENAS_LOCAL=true truenas-mcp
```

No URL or API key is needed; the server connects to
`ws+unix:///var/run/middleware/middlewared.sock`.

## Installation

With `uvx` from git:

```json
{
  "mcpServers": {
    "truenas": {
      "command": "uvx",
      "args": [
        "--from",
        "git+https://github.com/JakePeralta7/truenas-mcp.git",
        "truenas-mcp"
      ],
      "env": {
        "TRUENAS_URL": "wss://nas.example.com/api/current",
        "TRUENAS_API_KEY": "your-api-key",
        "TRUENAS_USERNAME": "admin"
      }
    }
  }
}
```

Docker:

```bash
docker run -i --rm \
  -e TRUENAS_URL=wss://nas.example.com/api/current \
  -e TRUENAS_API_KEY=your-api-key \
  ghcr.io/jakeperalta7/truenas-mcp:latest
```

Build locally:

```bash
docker build -t truenas-mcp .
docker run -i --rm -e TRUENAS_URL=... -e TRUENAS_API_KEY=... truenas-mcp
```

## Result shapes

List tools backed by a middleware `query` method (`list_pools`,
`list_datasets`, `list_users`, ...) are paginated and return a uniform
envelope:

```json
{
  "items": [{"name": "tank", "status": "ONLINE"}],
  "returned_count": 1,
  "has_more": false,
  "next_offset": null,
  "query_id": "abc123def456"
}
```

`limit` defaults to 50; values above `TRUENAS_MAX_ROWS` are clamped. When
`has_more` is true, pass `next_offset` as the next call's `offset`. The
`query_id` is the same correlation ID written to stderr, so a tool call can be
lined up with appliance-side logs.

`get_*` tools return the middleware object directly. Write tools return:

```json
{"result": {"id": 3}, "query_id": "abc123def456"}
```

or, with `wait=false` for a job:

```json
{"job_id": 42, "state": "SUBMITTED", "query_id": "abc123def456"}
```

Failures are MCP tool errors with a code prefix: `INVALID_INPUT`,
`CONFIRMATION_REQUIRED`, `NOT_FOUND`, `FILE_TOO_LARGE`, `READ_ONLY`,
`CONFIG_ERROR` or `API_FAILED`. Driver messages are redacted before they reach
the model; passwords, API keys, SSH keys and file contents are never logged.

## Tools

| Tool | Description |
| --- | --- |
| `activate_boot_environment` | Activate a boot environment, optionally rebooting afterwards. |
| `app_image_delete` | Delete a Docker image. |
| `app_image_pull` | Pull a Docker image. |
| `app_ix_volume_create` | Create an IX volume for app storage. |
| `app_registry_create` | Create a container registry configuration. |
| `app_registry_delete` | Delete a container registry configuration. |
| `chown` | Change file or directory ownership. |
| `clone_vm` | Clone a virtual machine. |
| `create_acl_template` | Create an ACL template. |
| `create_boot_environment` | Create a boot environment, optionally cloned from a source. |
| `create_certificate` | Create a certificate or CSR. |
| `create_dataset` | Create a dataset; properties accepts any ZFS user property. |
| `create_group` | Create a local group. |
| `create_nfs_share` | Create an NFS share for explicit paths and allowed networks. |
| `create_ntp_server` | Create an NTP server configuration. |
| `create_pool` | Create a pool from a vdev topology (wipes the selected disks). |
| `create_scrub` | Create a scheduled scrub task. |
| `create_smb_share` | Create an SMB share. |
| `create_snapshot` | Create a ZFS snapshot. |
| `create_snapshot_task` | Create a periodic snapshot task. |
| `create_user` | Create a local user. |
| `create_vm` | Create a virtual machine. |
| `delete_acl_template` | Delete an ACL template. |
| `delete_app` | Delete an application. |
| `delete_certificate` | Delete a certificate. |
| `delete_dataset` | Delete a dataset. |
| `delete_group` | Delete a local group. |
| `delete_nfs_share` | Delete an NFS share. |
| `delete_ntp_server` | Delete an NTP server configuration. |
| `delete_pool` | Destroy a storage pool. |
| `delete_smb_share` | Delete an SMB share. |
| `delete_snapshot` | Delete a ZFS snapshot. |
| `delete_snapshot_task` | Delete a periodic snapshot task. |
| `delete_user` | Delete a local user. |
| `delete_vm` | Delete a virtual machine. |
| `export_pool` | Export a pool, optionally cascading to busy datasets. |
| `get_acl` | Get the filesystem ACL for a path. |
| `get_acl_template` | Get one ACL template by name. |
| `get_acl_template_by_path` | List the ACL templates compatible with a path. |
| `get_app` | Get one installed application by name. |
| `get_app_latest` | Get the latest catalog version for an application. |
| `get_boot_environment` | Get one boot environment. |
| `get_dataset` | Get one dataset by full name. |
| `get_disk_info` | Get detailed hardware information for one disk. |
| `get_disk_temperature_alerts` | Get disk temperature alerts (all disks by default). |
| `get_fips_available` | Report whether FIPS mode is available. |
| `get_fips_enabled` | Report whether FIPS mode is enabled. |
| `get_group` | Get one group by name. |
| `get_ipmi_status` | Report whether IPMI is loaded. |
| `get_next_gid` | Get the next available GID. |
| `get_next_uid` | Get the next available UID. |
| `get_nfs_config` | Get global NFS configuration. |
| `get_nfs_share` | Get one NFS share by id. |
| `get_pool` | Get one pool by name. |
| `get_pool_status` | Get pool health and vdev topology. |
| `get_scrub` | Get the scrub task for one pool. |
| `get_smb_acl` | Get the SMB share ACL for a share. |
| `get_smb_config` | Get global SMB configuration. |
| `get_smb_presets` | Get SMB share presets. |
| `get_smb_share` | Get one SMB share by name. |
| `get_system_general_config` | Get general system configuration. |
| `get_system_info` | Get general system information. |
| `get_system_security_config` | Get security configuration. |
| `get_system_security_info` | Get security information (including FIPS state). |
| `get_user` | Get one user by username. |
| `get_vm` | Get one virtual machine by name. |
| `get_vm_available_memory` | Get memory available for VM allocation. |
| `get_vm_console` | Get the console connection string for a virtual machine. |
| `get_vm_display_web_uri` | Get the web display URI for a VM's VNC/SPICE console. |
| `get_vm_status` | Get the power state of a virtual machine. |
| `group_has_password_enabled_user` | Report whether a group has at least one password-enabled user. |
| `has_local_administrator_set_up` | Report whether a local administrator exists. |
| `import_pool` | Import an existing pool. |
| `list_acl_templates` | List filesystem ACL templates. |
| `list_app_categories` | List application categories. |
| `list_app_certificate_choices` | List certificate choices for applications. |
| `list_app_gpu_choices` | List GPU choices for applications. |
| `list_app_images` | List Docker images known to the appliance. |
| `list_app_ip_choices` | List IP choices for applications. |
| `list_app_ix_volumes` | List IX volumes used for app storage. |
| `list_app_registries` | List configured container registries. |
| `list_app_used_ports` | List ports currently used by applications. |
| `list_apps` | List installed applications (paginated). |
| `list_available_apps` | List applications available in the catalog. |
| `list_boot_environments` | List boot environments. |
| `list_certificate_acme_server_choices` | List ACME server choices. |
| `list_certificate_country_choices` | List country choices for certificates. |
| `list_certificate_ec_curve_choices` | List elliptic-curve choices. |
| `list_certificate_extended_key_usage_choices` | List extended key usage choices. |
| `list_certificates` | List SSL certificates (paginated). |
| `list_datasets` | List datasets (paginated). |
| `list_directory` | List directory entries; pass options.select for non-ZFS paths. |
| `list_disks` | List physical disks (paginated). |
| `list_groups` | List local groups (paginated). |
| `list_interfaces` | List network interfaces (paginated). |
| `list_nfs_bindip_choices` | List bind-IP choices for NFS. |
| `list_nfs_shares` | List NFS shares (paginated). |
| `list_ntp_servers` | List NTP servers (paginated). |
| `list_outdated_app_images` | List Docker images used by apps that are outdated (optionally one app). |
| `list_pools` | List storage pools (paginated). |
| `list_scrubs` | List scrub tasks (paginated). |
| `list_smb_bindip_choices` | List bind-IP choices for SMB. |
| `list_smb_shares` | List SMB shares (paginated). |
| `list_smb_unixcharset_choices` | List Unix charset choices for SMB. |
| `list_snapshot_tasks` | List periodic snapshot tasks (paginated). |
| `list_snapshots` | List ZFS snapshots (paginated). |
| `list_system_country_choices` | List country choices accepted by system and certificate tools. |
| `list_user_shell_choices` | List login shells accepted by user tools. |
| `list_users` | List local users (paginated). |
| `list_vm_bootloader_ovmf_choices` | List OVMF bootloader choices. |
| `list_vm_cpu_model_choices` | List CPU model choices for VMs. |
| `list_vm_devices` | List devices attached to a virtual machine. |
| `list_vm_guest_architecture_choices` | List guest architecture and machine choices. |
| `list_vm_resolution_choices` | List display resolution choices. |
| `list_vms` | List virtual machines (paginated). |
| `mkdir` | Create a directory. |
| `poweroff_vm` | Hard power off a virtual machine. |
| `read_file` | Read a UTF-8 text file through the download side channel. |
| `reboot` | Reboot the appliance after an optional delay in seconds. |
| `redeploy_app` | Redeploy an application, optionally forcing it. |
| `renew_user_2fa_secret` | Renew a user's 2FA secret. |
| `restart_app` | Restart an application. |
| `restart_vm` | Restart a virtual machine. |
| `resume_vm` | Resume a suspended virtual machine. |
| `rollback_snapshot` | Roll a dataset back to one of its snapshots (discards newer data). |
| `run_pool_scrub` | Start a scrub on a pool. |
| `set_acl` | Replace the filesystem ACL for a path. |
| `set_permissions` | Set POSIX permissions on a path. |
| `set_smb_acl` | Replace the SMB ACL for a path. |
| `set_user_password` | Set a user's password. |
| `shutdown` | Shut the appliance down after an optional delay in seconds. |
| `start_app` | Start an application. |
| `start_vm` | Start a virtual machine. |
| `stat` | Get file or directory status. |
| `stop_app` | Stop an application. |
| `stop_vm` | Stop a virtual machine, optionally forcing a power off. |
| `suspend_vm` | Suspend a virtual machine. |
| `unset_user_2fa_secret` | Remove a user's 2FA secret. |
| `update_acl_template` | Update an ACL template. |
| `update_app` | Update an application's configuration. |
| `update_dataset` | Update dataset properties. |
| `update_group` | Update a local group. |
| `update_nfs_config` | Update global NFS configuration. |
| `update_nfs_share` | Update an NFS share. |
| `update_smb_config` | Update global SMB configuration. |
| `update_smb_share` | Update an SMB share. |
| `update_system_general` | Update general system configuration fields. |
| `update_system_security` | Update system security configuration fields. |
| `update_user` | Update a user. |
| `update_vm` | Update a virtual machine configuration. |
| `vm_device_create` | Add a device to a virtual machine. |
| `vm_device_delete` | Remove a device from a virtual machine. |
| `vm_device_update` | Update a virtual machine device. |
| `write_file` | Write text to a file through the upload side channel. |

Update tools that accept free-form middleware fields take a `properties`
object (for example `update_dataset(..., properties={"compression": "zstd"})`).
Destructive tools take `confirm`; job tools take `wait`.

## API key generation

1. In the TrueNAS web UI, open **Settings** > **API Keys**.
2. Click **Add**, choose a dedicated user with only the roles the automation
   needs, and set an expiry.
3. Copy the key (shown once) into `TRUENAS_API_KEY` or your secret store.

`read_file`/`write_file` use the middleware download/upload side channels and
are size-limited (`read_file` defaults to 1 MB). `list_directory` passes
`options.select` through: on non-ZFS paths, request an explicit projection to
avoid the ZFS-attribute failure the middleware raises for unrestricted
listings.

## Development

```bash
uv sync --group dev
uv run ruff check .
uv run ruff format --check .
uv run mypy src
uv run pytest -q
```

Live read-only checks are opt-in and require a reachable appliance:

```bash
$env:TRUENAS_URL = "wss://nas.example.com/api/current"
$env:TRUENAS_API_KEY = "..."
$env:TRUENAS_INTEGRATION = "1"
uv run pytest -q -m integration
```

See `evals/README.md` for the read-only evaluation set and `AGENTS.md` for the
module layout and the add-a-tool recipe.

## License

MIT
