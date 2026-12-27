# Agent Instructions

Guidance for AI agents working on truenas-mcp. This file is fixed context and stays lean; detailed
architecture, pytruenas/TrueNAS 27 call conventions, result/error details, test map and expanded
recipe live in `docs/agent-reference.md`. User-facing docs: `README.md`.

## Purpose

MCP server (stdio) for the TrueNAS middleware JSON-RPC API (pools, VMs, apps, users, filesystems,
disks, system, sharing). Targets **TrueNAS 27**; tool table/config in `README.md`.

## Commands

- Python floor `>=3.14` (CI 3.14/3.15; Docker digest-pinned `python:3.15-slim`).
- Install: `uv sync --group dev`
- Edit loop: `uv run ruff check . && uv run ruff format --check . && uv run mypy src`
- Commit check: above plus `uv run pytest -q`
- Coverage: `uv run pytest -q --cov=truenas_mcp --cov-report=term-missing` (floor 75%).
- Run: `uv run python -m truenas_mcp` with `TRUENAS_URL` + `TRUENAS_API_KEY` (or
  `TRUENAS_LOCAL=true`); logs stderr, stdout MCP stdio only.
- Build image: `docker build -t truenas-mcp:dev .`
- Live read-only: `TRUENAS_INTEGRATION=1` + credentials, `uv run pytest -q -m integration`.

Dev shell is Windows PowerShell; prefer temp `.py` files or here-strings piped to `python -` over
inline `python -c "..."` quoting.

## Layout

- `src/truenas_mcp/runtime.py` — single `MCPServer`, injected client handle, correlation ID
  `ContextVar`, annotations (`READ_ONLY`, `WRITE_SAFE`, `WRITE_DESTRUCTIVE`), `TruenasMcpError`,
  `require_confirm`, `ensure_writes_allowed`, log-safe helpers, `truenas_errors`; imports no helpers.
- `settings.py` — `load_settings(env)` → frozen `Settings`; `api_key` is `field(repr=False)`.
- `server.py` — entrypoint: `load_settings` → `create_client` → stderr logging →
  `register_helpers(read_only)` → `mcp.run(transport="stdio")`.
- `client.py` — ONLY module importing `pytruenas`; owns positional call conventions, job waiting,
  timeout, pagination clamping, download/upload, read-only write gate.
- `schema.py` / `results.py` — shared `Annotated` aliases (`PoolName`, `DatasetName`, `Limit`,
  `Offset`, `Confirm`, `Wait`, `Properties`, ...) and `ListResult`/`WriteResult` TypedDicts + helpers
  (real SDK `outputSchema`).
- `helpers/` — one module per domain (`pool`, `system`, `sharing`, `filesystem`, `user`, `vm`,
  `app`) + `_shared.py` (`paged`, `one`, `job_call`).
- Read tools register when `truenas_mcp.helpers` is imported. Write tools register ONLY through
  `helpers.register_writes()`, called by `server.register_helpers` after settings load and only when
  `TRUENAS_READ_ONLY` is false. **Never** register writes at import time (old code silently ignored
  read-only mode). Helpers never read env (`os.environ`/`TRUENAS_` banned in `helpers/*.py`).

## Non-negotiable rules

- **Calls:** helpers use the client handle (`query`, `call`, `call_write`, `download`, `upload`),
  never `client.driver`. Tools stay `def`, not `async def` (SDK runs sync tools on worker threads).
  pytruenas methods are synchronous positional-only; no keywords except documented call options
  (`job`, `_timeout`, ...), never `await`.
- **Annotations/confirm:** every tool has `READ_ONLY` (reads), `WRITE_SAFE` (non-destructive writes),
  or `WRITE_DESTRUCTIVE` (destructive writes). Destructive tools take `confirm: Confirm = False` and
  call `runtime.require_confirm(confirm, "<tool>")` before touching the client.
- **Inputs:** no tool exposes `**kwargs`; free-form updates use one `properties: Properties` object.
  Tool docstrings one line; parameter descriptions from `schema.py`.
- **Returns:** annotation must match the middleware value (`dict[str, str]` choice maps, `list[int]`
  used ports, `int` available memory); mismatch surfaces as a bare `UnexpectedToolError` that looks
  like a silent failure. Query-backed lists return the `ListResult` envelope (`items`,
  `returned_count`, `has_more`, `next_offset`, `query_id`) by querying `limit + 1` then trimming;
  `limit` defaults 50, clamps to `TRUENAS_MAX_ROWS`; auxiliary choice/catalog lists return plain
  arrays. `get_*` returns the middleware dict, missing row raises `NOT_FOUND`. Writes return
  `WriteResult` (`{"result", "query_id"}` waited; `{"job_id", "state": "SUBMITTED", "query_id"}`
  when `wait=false`).
- **Errors:** wrap every tool with `@runtime.truenas_errors` inside `@runtime.mcp.tool(...)`;
  anticipated failures raise `runtime.TruenasMcpError(code, message)`. Codes: `INVALID_INPUT`,
  `CONFIRMATION_REQUIRED`, `NOT_FOUND`, `FILE_TOO_LARGE`, `READ_ONLY`, `CONFIG_ERROR`, `API_FAILED`.
  Decorator sets/resets correlation ID, logs safe args, redacts credentials/long literals from
  driver messages.
- **Secrets:** never log passwords, API keys, SSH keys, registry credentials or file contents.
  `runtime._safe_args` redacts by name; add sensitive names to `runtime._SENSITIVE_KEY`.

## TrueNAS 27 gotchas (details in `docs/agent-reference.md`)

- Resolve numeric ids via `_shared.resolve_id`/`do_get_*` for id-taking v27 methods
  (`pool.get_instance`, `vm.status`/`get_console`/`get_display_web_uri`,
  `filesystem.acltemplate.get_instance`, `vm.device.query` `vm` filter); never pass names.
- Pass one model dict, not spread args, to `filesystem.acltemplate.by_path({"path": path})`,
  `sharing.smb.getacl({"share_name": name})`, `device.get_info({"type": "DISK"})`.
- Filesystem arities: `stat(path)`, `listdir(path, filters, options)`,
  `getacl(path, simplified, resolve_ids)`, `get(path)` via download channel; `list_directory`
  forwards `options.select` (non-ZFS paths need a projection).
- `pool.dataset.snapshot_query` is gone (use `pool.snapshot.query`); `system.security.info` is a
  namespace (`fips_available`/`fips_enabled`).

## Config / env conventions

- `.env.example` canonical; never print/commit secrets. `load_settings(env)` accepts a mapping so
  tests don't monkeypatch `os.environ`.
- Required: `TRUENAS_URL` + `TRUENAS_API_KEY`, or `TRUENAS_LOCAL=true`. Optional:
  `TRUENAS_USERNAME`, `TRUENAS_VERIFY_SSL`, `TRUENAS_TIMEOUT`, `TRUENAS_JOB_TIMEOUT`,
  `TRUENAS_MAX_ROWS`, `TRUENAS_READ_ONLY`.
- Booleans `true/false/1/0/yes/no/on/off` (case-insensitive); invalid aborts startup.
  `tests/test_contracts.py` fails on an env var missing from `.env.example`.

## Testing and verification

- No network in unit tests. `tests/fakes.py`: `FakeClient` (`query`/`call`/`call_write`/`download`/
  `upload`, records calls), `make_client(**overrides)`; inject with `runtime.set_client(fake)`
  (autouse `clear_client` clears it).
- `tests/test_contracts.py` checks registry vs README/`EXPECTED_TOOLS`, annotations/`DESTRUCTIVE`,
  one-line descriptions, no `kwargs`, list envelope, read-only write skip, only `client.py` imports
  `pytruenas`, helpers read no env, `.env.example` contract. Core: `test_settings.py`,
  `test_client.py`, `test_runtime.py`; domain tests call `do_*` or `tests.fakes.call_tool`.
- Live: `tests/test_integration.py`, skipped unless `TRUENAS_INTEGRATION=1`, read-only. Evals:
  `evals/truenas.xml` (see `evals/README.md`).
- Update `README.md`/`docs/` on behavior changes; run the commit check.

## Add a new tool (recipe)

1. Add `do_<tool>(client: TruenasClientHandle, ...)` in the domain module (`_shared.paged`/`one`/
   `job_call`); pass database-equivalent ids positionally; validate with `schema.py` aliases and
   `paged`/`validate_page`.
2. Add a thin sync `@runtime.mcp.tool(annotations=...)` wrapper + one-line docstring. Reads
   module-level; writes inside the module's `_register_*` and `_WRITE_REGISTRARS`.
3. Destructive: `confirm: Confirm = False` + `runtime.require_confirm`.
4. Unit test with `FakeClient` or `call_tool`; update `test_contracts.py` `EXPECTED_TOOLS`,
   `DESTRUCTIVE`, README table.
5. Run `uv run pytest tests/test_contracts.py -q`, then full commit check.
