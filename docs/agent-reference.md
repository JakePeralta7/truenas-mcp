# Agent reference: architecture and conventions

Detailed reference moved out of the root `AGENTS.md` so the always-loaded
context stays small. Read this file when working inside `src/truenas_mcp/`,
adding tools, or touching middleware calls. User-facing behavior lives in
`README.md`.

## Architecture details

- `src/truenas_mcp/runtime.py` owns the single `MCPServer`, the injected client
  handle, the `ContextVar` correlation ID, tool annotations (`READ_ONLY`,
  `WRITE_SAFE`, `WRITE_DESTRUCTIVE`), `TruenasMcpError`, `require_confirm`,
  `ensure_writes_allowed`, the log-safe argument/error helpers, and the
  `truenas_errors` decorator. Helpers import this module; it imports no
  helpers, so there is no cycle.
- `src/truenas_mcp/settings.py` exposes `load_settings(env)` returning a frozen
  `Settings`. `api_key` is declared `field(repr=False)`.
- `src/truenas_mcp/server.py` is a thin entrypoint: `load_settings` →
  `create_client` → stderr logging → `register_helpers(read_only)` →
  `mcp.run(transport="stdio")`.
- `src/truenas_mcp/client.py` is the ONLY module that imports `pytruenas`. It
  owns the positional call conventions, job waiting, timeout, pagination
  clamping, download/upload, and the read-only write gate.
- `src/truenas_mcp/schema.py` holds shared `Annotated` argument aliases
  (`PoolName`, `DatasetName`, `Limit`, `Offset`, `Confirm`, `Wait`,
  `Properties`, ...) so descriptions and constraints live in one place.
- `src/truenas_mcp/results.py` defines `ListResult` / `WriteResult` TypedDicts
  and the `list_result` / `write_result` helpers. Returning these gives the SDK
  a real `outputSchema`.
- `src/truenas_mcp/helpers/` has one module per domain (`pool`, `system`,
  `sharing`, `filesystem`, `user`, `vm`, `app`) plus `_shared.py` (`paged`,
  `one`, `resolve_id`, `job_call`, `text`).
- Read tools register when `truenas_mcp.helpers` is imported. Write tools
  register through `helpers.register_writes()`, called by
  `server.register_helpers` only after settings load and only when
  `TRUENAS_READ_ONLY` is false. **Never** call write registration at module
  import time; that is how the old code silently ignored read-only mode.

## pytruenas call conventions

- Import is `from pytruenas import TrueNASClient`. The driver lives only in
  `client.py`; helpers never touch `client.driver` directly.
- Middleware methods are **synchronous and positional-only**:
  `api.pool.query(filters, options)`, `api.pool.create(body)`. Keyword
  arguments other than the documented call options (`job`, `_timeout`, ...)
  raise `TypeError`. Never use `query(filters=..., options=...)` and never
  `await` a middleware call.
- The MCP SDK runs synchronous tools on worker threads, so tools stay `def`,
  not `async def`.
- `job=True` asks pytruenas to wait for the job a method starts and return its
  result. `client.call(..., wait=True)` passes `job=True` and the configured
  `TRUENAS_JOB_TIMEOUT`.
- `client.query(path, filters, options)` resolves a dotted namespace path and
  calls `query` positionally. `client.call(path, *args, wait=...)` does the
  same for any method.
- `client.download(method, *args)` / `client.upload(data, method, *args)` are
  the filesystem side channels; `read_file`/`write_file` use them.
- Writing helpers go through `_shared.job_call`, which calls
  `runtime.ensure_writes_allowed()` and `client.call_write(...)`.

## TrueNAS 27 API conventions

- The tools target TrueNAS 27. Several v27 methods take a numeric object
  **id** even though the MCP tools are name based (`pool.get_instance`,
  `vm.status`/`get_console`/`get_display_web_uri`, `filesystem.acltemplate
  .get_instance`, `vm.device.query`'s `vm` filter). Resolve it with
  `_shared.resolve_id` / `do_get_*` — never pass a name.
- Some v27 methods take a **single model dict** as their one argument:
  `filesystem.acltemplate.by_path({"path": path})`,
  `sharing.smb.getacl({"share_name": name})`,
  `device.get_info({"type": "DISK"})`. Do not spread the dict into positional
  arguments.
- Filesystem reads use the v27 arities:
  `filesystem.stat(path)`, `filesystem.listdir(path, filters, options)`,
  `filesystem.getacl(path, simplified, resolve_ids)`, and
  `filesystem.get(path)` behind the download side channel.
  `list_directory` passes `options.select` through: on non-ZFS paths, request
  an explicit projection to avoid the ZFS-attribute failure the middleware
  raises for unrestricted listings.
- `pool.dataset.snapshot_query` no longer exists; snapshots come from
  `pool.snapshot.query`. `system.security.info` is a namespace with
  `fips_available` / `fips_enabled` methods, not a single method.
- A tool's return annotation must match the value the middleware actually
  returns (`dict[str, str]` for choice maps, `list[int]` for used ports, `int`
  for available memory). The MCP SDK rejects a mismatch with a bare
  `UnexpectedToolError` that carries no detail, so a wrong annotation looks
  like a silent failure. Cover new tools in the integration sweep.

## Tool and result details

- Query-backed list tools return the `ListResult` envelope: `items`,
  `returned_count`, `has_more`, `next_offset`, `query_id`. Query `limit + 1`
  rows to detect another page, then trim. `limit` defaults to 50 and is clamped
  to `TRUENAS_MAX_ROWS`. Auxiliary catalog/choice lists (`list_app_images`,
  `list_directory`, ...) return plain arrays.
- `get_*` tools return the middleware dict; a missing row raises
  `TruenasMcpError("NOT_FOUND", ...)`.
- Write tools return `WriteResult`: `{"result": ..., "query_id": ...}` when
  waited, or `{"job_id": ..., "state": "SUBMITTED", "query_id": ...}` when
  `wait=false`.
- Every tool has annotations: `READ_ONLY` for reads, `WRITE_SAFE` for
  non-destructive writes, `WRITE_DESTRUCTIVE` for destructive writes.
- Destructive tools require `confirm: bool = False` and call
  `runtime.require_confirm(confirm, "<tool>")` before touching the client.
- Free-form update payloads use a single `properties: Properties` object, not
  `**kwargs` (which the SDK renders as one unusable string parameter).
- Tool docstrings are one line; parameter descriptions come from `schema.py`.
- Never log passwords, API keys, SSH keys, registry credentials or file
  contents. `runtime._safe_args` redacts by parameter name; add sensitive names
  to `runtime._SENSITIVE_KEY` if you introduce one.

## Error handling details

- Decorate every tool with `@runtime.truenas_errors` (inside
  `@runtime.mcp.tool(...)`) so failures become coded `ToolError`s.
- Raise `runtime.TruenasMcpError(code, message)` for anticipated failures.
  Codes: `INVALID_INPUT`, `CONFIRMATION_REQUIRED`, `NOT_FOUND`,
  `FILE_TOO_LARGE`, `READ_ONLY`, `CONFIG_ERROR`, `API_FAILED`.
- The decorator sets and resets the correlation ID, logs safe arguments, and
  redacts credentials/long literals from driver messages.

## Testing details

- No network calls in unit tests. Use `tests/fakes.py`: `FakeClient` implements
  the handle surface (`query`, `call`, `call_write`, `download`, `upload`) and
  records calls; `make_client(**overrides)` builds it with test settings.
- Inject via `runtime.set_client(fake)`; the autouse `clear_client` fixture in
  `tests/conftest.py` clears it after every test.
- `tests/test_contracts.py` introspects `runtime.mcp.list_tools()` and asserts
  the registry matches the README table (`EXPECTED_TOOLS`) and
  `DESTRUCTIVE`, every tool has annotations and a one-line description, no tool
  exposes `kwargs`, list output schemas match the envelope, read-only mode skips
  write registration, only `client.py` imports `pytruenas`, helpers do not
  read the environment, and every env var is documented in `.env.example`.
  `test_boot_check_with_env_example` also boots settings from `.env.example`.
- `tests/test_settings.py`, `tests/test_client.py` and `tests/test_runtime.py`
  cover config validation, positional call conventions/job routing, error
  codes, redaction and the correlation ID.
- Domain tests (`test_pools.py`, `test_system.py`, ...) call `do_*` helpers
  directly or the registered tool through `tests.fakes.call_tool`.
- Live checks live in `tests/test_integration.py` and are skipped unless
  `TRUENAS_INTEGRATION=1`. They are read-only by design.
- The evaluation set is `evals/truenas.xml`; its answers assume the reference
  appliance in `evals/README.md`.

## Add a new tool recipe (expanded)

1. Add a `do_<tool>(client: TruenasClientHandle, ...)` helper in the right
   domain module; for lists use `_shared.paged`, for one row `_shared.one`,
   for mutations `_shared.job_call`.
2. Pass `database`-equivalent identifiers positionally. Validate names with
   the `schema.py` aliases and page bounds through `paged`/`validate_page`.
3. Add a thin synchronous `@runtime.mcp.tool(annotations=...)` wrapper with a
   one-line docstring. Reads are module-level; writes go inside the module's
   `_register_*` function and its `_WRITE_REGISTRARS` tuple.
4. Destructive tools take `confirm: Confirm = False` and call
   `runtime.require_confirm`.
5. Add a unit test with `FakeClient` (or `call_tool`) and update
   `tests/test_contracts.py`'s `EXPECTED_TOOLS`, `DESTRUCTIVE`, and the README
   tool table.
6. Run `uv run pytest tests/test_contracts.py -q`, then the full commit check.
