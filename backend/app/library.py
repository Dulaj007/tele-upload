"""Deleting a file and bringing it back, the same for owners and admins."""

from __future__ import annotations

import asyncpg

from .config import settings


async def delete_file(db, file_id: int) -> bool:
    """The link stops working at once. The janitor removes the file from the channel later."""
    return bool(
        await db.fetchval(
            """UPDATE files SET deleted_at = now(), purge_at = now() + make_interval(days => $2)
               WHERE id = $1 AND deleted_at IS NULL RETURNING 1""",
            file_id,
            settings.deleted_file_grace_days,
        )
    )


async def restore_file(db, file_id: int) -> str | None:
    """Returns what is in the way, or None if the file is back."""
    try:
        restored = await db.fetchval(
            """UPDATE files SET deleted_at = NULL, purge_at = NULL
               WHERE id = $1 AND deleted_at IS NOT NULL AND purged_at IS NULL RETURNING 1""",
            file_id,
        )
    except asyncpg.UniqueViolationError:
        return "The same file was uploaded again in the meantime."
    return None if restored else "This file cannot be brought back any more."
