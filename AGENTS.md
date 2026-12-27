# Agent Instructions

Guidance for AI agents working on the truenas-mcp codebase.

## Purpose

An MCP server (stdio) for the TrueNAS middleware JSON-RPC API: pools, VMs, apps, users, filesystems, disks, system, sharing, and more. See `README.md`.

## Commands

- Python floor: `>=3.14` (CI tests 3.14 and 3.15; Docker uses digest-pinned
  `python:3.15-slim`).
- Install: `uv sync --group dev`
- Edit loop: `uv run ruff check . && uv run ruff format --check . && uv run mypy src`
- Commit check: the above plus `uv run pytest -q`
- Coverage: `uv run pytest -q --cov=truenas_mcp --cov-report=term-missing`
- Run: `uv run python -m truenas_mcp` with `TRUENAS_URL` and `TRUENAS_API_KEY`
  (or `TRUENAS_LOCAL=true`). Logs go to stderr; stdout is MCP stdio only.
- Build image: `docker build -t truenas-mcp:dev .`
- Live read-only checks: set `TRUENAS_INTEGRATION=1` plus credentials, then
  `uv run pytest -q -m integration`.

The dev shell is Windows PowerShell; prefer temp `.py` files or a here-string
piped to `python -` over inline `python -c "..."` quoting.

## Layout / architecture

- `src/truenas_mcp/runtime.py` — the single `MCPServer`, injected client
  handle, `ContextVar` correlation ID, tool annotations (`READ_ONLY`,
  `WRITE_SAFE`, `WRITE_DESTRUCTIVE`), `TruenasMcpError`, `require_confirm`,
  `ensure_writes_allowed`, the log-safe argument/error helpers, and the
  `truenas_errors` decorator. Helpers import this module; it imports no
  helpers, so there is no cycle.
- `src/truenas_mcp/settings.py` — `load_settings(env)` → frozen `Settings`.
  `api_key` is `field(repr=False)`.
- `src/truenas_mcp/server.py` — thin entrypoint: `load_settings` →
  `create_client` → stderr logging → `register_helpers(read_only)` →
  `mcp.run(transport="stdio")`.
- `src/truenas_mcp/client.py` — the ONLY module that imports `pytruenas`. It
  owns the positional call conventions, job waiting, timeout, pagination
  clamping, download/upload, and the read-only write gate.
- `src/truenas_mcp/schema.py` — shared `Annotated` argument aliases
  (`PoolName`, `DatasetName`, `Limit`, `Offset`, `Confirm`, `Wait`,
  `Properties`, ...) so descriptions and constraints live in one place.
- `src/truenas_mcp/results.py` — `ListResult` / `WriteResult` TypedDicts and
  the `list_result` / `write_result` helpers. Returning these gives the SDK a
  real `outputSchema`.
- `src/truenas_mcp/helpers/` — one module per domain (`pool`, `system`,
  `sharing`, `filesystem`, `user`, `vm`, `app`) plus `_shared.py`
  (`paged`, `one`, `job_call`).
- Read tools register when `truenas_mcp.helpers` is imported. Write tools
  register through `helpers.register_writes()`, called by
  `server.register_helpers` only after settings load and only when
  `TRUENAS_READ_ONLY` is false. **Never** call write registration at module
  import time; that is how the old code silently ignored read-only mode.

## pytruenas conventions

- Import is `from pytruenas import TrueNASClient`. The driver lives only in
  `client.py`.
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
  same for any method. Helpers never touch `client.driver` directly.
- `client.download(method, *args)` / `client.upload(data, method, *args)` are
  the filesystem side channels; `read_file`/`write_file` use them.

## TrueNAS 27 API conventions

- The tools target TrueNAS 27. Several v27 methods take a numeric object
  **id** even though the MCP tools are name based (`pool.get_instance`,
  `vm.status`/`get_console`/`get_display_web_uri`, `filesystem.acltemplate
  .get_instance`, `vm.device.query`'s `vm` filter). Resolve it with
  `_shared.resolve_id` / `do_get_*` — never pass a name.
- Some v27 methods take a **single model dict** as their one argument:
  `filesystem.acltemplate.by_path({"path": path})`,
  `sharing.smb.getacl({"share_name": name})`,
  `device.get_info({"type": "DISK"})`. Do not spread the dict into
  positional arguments.
- Filesystem reads use the v27 arities:
  `filesystem.stat(path)`, `filesystem.listdir(path, filters, options)`,
  `filesystem.getacl(path, simplified, resolve_ids)`, and
  `filesystem.get(path)` behind the download side channel.
- `pool.dataset.snapshot_query` no longer exists; snapshots come from
  `pool.snapshot.query`. `system.security.info` is a namespace with
  `fips_available` / `fips_enabled` methods, not a single method.
- A tool's return annotation must match the value the middleware actually
  returns (`dict[str, str]` for choice maps, `list[int]` for used ports, `int`
  for available memory). The MCP SDK rejects a mismatch with a bare
  `UnexpectedToolError` that carries no detail, so a wrong annotation looks
  like a silent failure. Cover new tools in the integration sweep.

## Tool conventions

- Query-backed list tools return the `ListResult` envelope:
  `items`, `returned_count`, `has_more`, `next_offset`, `query_id`. Query
  `limit + 1` rows to detect another page, then trim. `limit` defaults to 50
  and is clamped to `TRUENAS_MAX_ROWS`. Auxiliary catalog/choice lists
  (`list_app_images`, `list_directory`, ...) return plain arrays.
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
  contents. `runtime._safe_args` redacts by parameter name; add sensitive
  names to `runtime._SENSITIVE_KEY` if you introduce one.

## Error handling

- Decorate every tool with `@runtime.truenas_errors` (inside
  `@runtime.mcp.tool(...)`) so failures become coded `ToolError`s.
- Raise `runtime.TruenasMcpError(code, message)` for anticipated failures.
  Codes: `INVALID_INPUT`, `CONFIRMATION_REQUIRED`, `NOT_FOUND`,
  `FILE_TOO_LARGE`, `READ_ONLY`, `CONFIG_ERROR`, `API_FAILED`.
- The decorator sets and resets the correlation ID, logs safe arguments, and
  redacts credentials/long literals from driver messages.

## Config / env conventions

- `.env.example` is the canonical list. `load_settings(env)` accepts a mapping
  so tests do not monkeypatch `os.environ`.
- Required: `TRUENAS_URL` + `TRUENAS_API_KEY`, or `TRUENAS_LOCAL=true`.
  Optional: `TRUENAS_USERNAME`, `TRUENAS_VERIFY_SSL`, `TRUENAS_TIMEOUT`,
  `TRUENAS_JOB_TIMEOUT`, `TRUENAS_MAX_ROWS`, `TRUENAS_READ_ONLY`.
- Booleans accept `true/false/1/0/yes/no/on/off` (case-insensitive); invalid
  values abort startup. `tests/test_contracts.py` fails on an env var missing
  from `.env.example`.

## Testing rules

- No network calls in unit tests. Use `tests/fakes.py`: `FakeClient` implements
  the handle surface (`query`, `call`, `call_write`, `download`, `upload`) and
  records calls; `make_client(**overrides)` builds it with test settings.
- Inject via `runtime.set_client(fake)`; the autouse `clear_client` fixture in
  `tests/conftest.py` clears it after every test.
- `tests/test_contracts.py` introspects `runtime.mcp.list_tools()` and asserts
  the registry matches the README table, every tool has annotations and a
  one-line description, no tool exposes `kwargs`, list output schemas match the
  envelope, read-only mode skips write registration, only `client.py` imports
  `pytruenas`, and helpers do not read the environment.
- `tests/test_settings.py`, `tests/test_client.py` and `tests/test_runtime.py`
  cover config validation, positional call conventions/job routing, error
  codes, redaction and the correlation ID.
- Domain tests (`test_pools.py`, `test_system.py`, ...) call `do_*` helpers
  directly or the registered tool through `tests.fakes.call_tool`.
- Live checks live in `tests/test_integration.py` and are skipped unless
  `TRUENAS_INTEGRATION=1`. They are read-only by design.
- The evaluation set is `evals/truenas.xml`; its answers assume the reference
  appliance in `evals/README.md`.

## Add a new tool (recipe)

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
