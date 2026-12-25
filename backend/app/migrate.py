"""Applies the numbered files in migrations/, each one once and in order.

Runs whenever the API starts, and by hand with `python -m app.migrate`. The first
file only creates what is missing, so a database from before this existed is
picked up without any extra step.
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path

import asyncpg

from .config import settings

log = logging.getLogger("migrate")
MIGRATIONS = Path(__file__).resolve().parent.parent / "migrations"
LOCK_ID = 5_318_008_110  # any fixed number: two processes must not migrate at once


async def migrate(conn: asyncpg.Connection) -> list[str]:
    """Returns the names of the files that were applied."""
    await conn.execute("SELECT pg_advisory_lock($1)", LOCK_ID)
    try:
        await conn.execute(
            """CREATE TABLE IF NOT EXISTS schema_migrations (
                   name       TEXT        PRIMARY KEY,
                   applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
               )"""
        )
        done = {row["name"] for row in await conn.fetch("SELECT name FROM schema_migrations")}
        applied = []
        for file in sorted(MIGRATIONS.glob("*.sql")):
            if file.name in done:
                continue
            async with conn.transaction():
                await conn.execute(file.read_text(encoding="utf-8"))
                await conn.execute("INSERT INTO schema_migrations (name) VALUES ($1)", file.name)
            log.info("applied %s", file.name)
            applied.append(file.name)
        return applied
    finally:
        await conn.execute("SELECT pg_advisory_unlock($1)", LOCK_ID)


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    conn = await asyncpg.connect(settings.database_url)
    try:
        if not await migrate(conn):
            log.info("nothing to do")
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
