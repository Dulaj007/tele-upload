"""The one admin account.

It is created from ADMIN_USERNAME and ADMIN_PASSWORD when the API starts for the
first time. Changing those values later does nothing. A forgotten password is
replaced on the server:

    python -m app.admin_bootstrap
"""

from __future__ import annotations

import asyncio
import getpass
import sys

from .config import settings
from .db import close, pool
from .security import hash_password

MIN_ADMIN_PASSWORD = 12


async def ensure_admin_account() -> None:
    if not settings.admin_username or not settings.admin_password:
        return
    db = await pool()
    if await db.fetchval("SELECT 1 FROM admins"):
        return
    if len(settings.admin_password) < MIN_ADMIN_PASSWORD:
        raise RuntimeError(f"ADMIN_PASSWORD needs at least {MIN_ADMIN_PASSWORD} characters.")
    await db.execute(
        """INSERT INTO admins (username, password_hash) VALUES ($1, $2)
           ON CONFLICT (username) DO NOTHING""",
        settings.admin_username,
        await hash_password(settings.admin_password),
    )


async def set_admin_password(username: str, password: str) -> None:
    """Creates the account if needed, and signs it out everywhere."""
    if len(password) < MIN_ADMIN_PASSWORD:
        raise ValueError(f"Use at least {MIN_ADMIN_PASSWORD} characters.")
    password_hash = await hash_password(password)
    db = await pool()
    async with db.acquire() as conn, conn.transaction():
        admin_id = await conn.fetchval(
            """INSERT INTO admins (username, password_hash) VALUES ($1, $2)
               ON CONFLICT (username) DO UPDATE SET password_hash = $2 RETURNING id""",
            username,
            password_hash,
        )
        await conn.execute("DELETE FROM admin_sessions WHERE admin_id = $1", admin_id)


async def _ask(username: str, password: str) -> None:
    try:
        await set_admin_password(username, password)
    finally:
        await close()


def main() -> None:
    username = input(f"Admin name [{settings.admin_username}]: ").strip() or settings.admin_username
    password = getpass.getpass("New password: ")
    if not username or password != getpass.getpass("Once more: "):
        sys.exit("The name is missing, or the two passwords differ.")
    try:
        asyncio.run(_ask(username, password))
    except ValueError as exc:
        sys.exit(str(exc))
    print(f"Saved. {username} is signed out everywhere.")


if __name__ == "__main__":
    main()
