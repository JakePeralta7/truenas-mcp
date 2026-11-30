"""Shared argument schemas for tool registrations.

Keeping descriptions and constraints in one place means the MCP input schema
and the helper signatures cannot drift apart.
"""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

PoolName = Annotated[
    str,
    Field(description="Pool name (e.g. tank).", min_length=1, max_length=255),
]

DatasetName = Annotated[
    str,
    Field(
        description="Full dataset name (e.g. tank/data).",
        min_length=1,
        max_length=255,
    ),
]

SnapshotName = Annotated[
    str,
    Field(
        description="Full snapshot name (e.g. tank/data@daily-2026-01-01).",
        min_length=1,
        max_length=255,
    ),
]

Username = Annotated[
    str,
    Field(description="Local username.", min_length=1, max_length=64),
]

GroupName = Annotated[
    str,
    Field(description="Local group name.", min_length=1, max_length=64),
]

VmName = Annotated[
    str,
    Field(description="Virtual machine name.", min_length=1, max_length=255),
]

AppName = Annotated[
    str,
    Field(description="Application name.", min_length=1, max_length=255),
]

ShareName = Annotated[
    str,
    Field(description="Share name.", min_length=1, max_length=255),
]

Path = Annotated[
    str,
    Field(
        description="Absolute path on the appliance (e.g. /mnt/tank/data).",
        min_length=1,
    ),
]

Name = Annotated[
    str,
    Field(description="Object name.", min_length=1, max_length=255),
]

Id = Annotated[
    int,
    Field(description="Numeric object id.", ge=1),
]

Limit = Annotated[
    int,
    Field(
        description=(
            "Maximum items to return (default 50). Values above "
            "TRUENAS_MAX_ROWS are clamped to that cap."
        ),
        ge=1,
    ),
]

Offset = Annotated[
    int,
    Field(description="Number of items to skip for pagination.", ge=0),
]

Confirm = Annotated[
    bool,
    Field(
        description=("Must be true to perform this destructive or hard-to-reverse operation."),
    ),
]

Wait = Annotated[
    bool,
    Field(
        description=(
            "Wait for the middleware job to finish and return its result. "
            "When false, return the job id immediately."
        ),
    ),
]

Properties = Annotated[
    dict[str, Any],
    Field(
        description=(
            "Fields to change, passed to the middleware update method. "
            'Example: {"compression": "zstd"}.'
        ),
    ),
]

Options = Annotated[
    dict[str, Any],
    Field(description="Additional TrueNAS middleware options for this call."),
]

Simplified = Annotated[
    bool,
    Field(
        description="Return simplified/basic permission sets instead of advanced ACL entries.",
    ),
]

ResolveIds = Annotated[
    bool,
    Field(description="Resolve user and group ids in the ACL to names."),
]

DiskNames = Annotated[
    list[str] | None,
    Field(
        description=(
            "Disk device names (e.g. sda). Defaults to every physical disk on the appliance."
        ),
    ),
]

__all__ = [
    "AppName",
    "Confirm",
    "DatasetName",
    "DiskNames",
    "GroupName",
    "Id",
    "Limit",
    "Name",
    "Offset",
    "Options",
    "Path",
    "PoolName",
    "Properties",
    "ResolveIds",
    "ShareName",
    "Simplified",
    "SnapshotName",
    "Username",
    "VmName",
    "Wait",
]
