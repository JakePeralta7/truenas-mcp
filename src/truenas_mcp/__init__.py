"""truenas-mcp: an MCP server for the TrueNAS middleware API."""

from __future__ import annotations

from truenas_mcp._version import __version__
from truenas_mcp.server import main

__all__ = ["__version__", "main"]
