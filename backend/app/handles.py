"""The public name of an uploader."""

from __future__ import annotations

import re

HANDLE = re.compile(r"^[A-Za-z0-9_]{3,32}$")


async def free_handle(conn, username: str | None, telegram_id: int) -> str:
    """The Telegram username if nobody has it here, otherwise a name made from the ID.

    Usernames can change hands on Telegram, handles cannot, so the username of a new
    user may well belong to somebody who signed up earlier. Capital letters make no
    difference, because they make none at the login either."""
    fallback = f"u{telegram_id}"
    candidates = [username] if username and HANDLE.match(username) else []
    candidates += [fallback, *(f"{fallback}_{n}" for n in range(2, 100))]
    for handle in candidates:
        if not await conn.fetchval("SELECT 1 FROM users WHERE lower(handle) = lower($1)", handle):
            return handle
    raise RuntimeError(f"no free handle for {telegram_id}")
