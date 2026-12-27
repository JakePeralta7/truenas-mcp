"""truenas-mcp entrypoint: wiring, logging and stdio startup.

Configuration comes exclusively from environment variables; a single
``TruenasClientHandle`` serves the process. Read tools register at import;
write tools register only after settings are loaded and only when the process
is not read-only.
"""

from __future__ import annotations

import logging
import sys

from truenas_mcp import runtime
from truenas_mcp._version import __version__
from truenas_mcp.client import create_client
from truenas_mcp.settings import load_settings

logger = logging.getLogger(__name__)


def register_helpers(read_only: bool) -> None:
    """Register write tools unless the process is read-only.

    Read tools register when ``truenas_mcp.helpers`` is imported. This function
    is deliberately separate from module import so ``TRUENAS_READ_ONLY`` takes
    effect before any write tool reaches the MCP registry.
    """

    if not read_only:
        helpers.register_writes()


def _configure_logging() -> None:
    handler = logging.StreamHandler(sys.stderr)
    handler.addFilter(runtime._CorrelationFilter())
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s [%(correlation_id)s] %(message)s",
        handlers=[handler],
    )


def main() -> None:
    """Wire the client and run the stdio MCP server."""
    settings = load_settings()
    runtime.set_read_only(settings.read_only)
    _configure_logging()

    runtime.set_client(create_client(settings))
    register_helpers(settings.read_only)

    logger.info(
        "server_start",
        extra={
            "correlation_id": "init",
            "version": __version__,
            "read_only": settings.read_only,
            "local": settings.local,
            "max_rows": settings.max_rows,
        },
    )
    runtime.mcp.run(transport="stdio")


# Importing the helper package registers every read tool (and defines the
# write-tool registration functions). It imports ``runtime``, not this module,
# so there is no import cycle.
from truenas_mcp import helpers  # noqa: E402,F401

if __name__ == "__main__":
    main()
