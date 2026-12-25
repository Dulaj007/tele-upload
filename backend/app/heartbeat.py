"""Signs of life from the processes that nobody can call: both bots and the janitor."""

from __future__ import annotations

import asyncio
import logging

from .db import pool

log = logging.getLogger("heartbeat")
BEAT_SECONDS = 30


async def beat(name: str, problem: str | None = None) -> None:
    db = await pool()
    await db.execute(
        """INSERT INTO heartbeats (name, seen_at, problem) VALUES ($1, now(), $2)
           ON CONFLICT (name) DO UPDATE SET seen_at = now(), problem = $2""",
        name,
        problem,
    )


async def keep_beating(name: str) -> None:
    while True:
        try:
            await beat(name)
        except Exception:
            log.exception("no heartbeat")
        await asyncio.sleep(BEAT_SECONDS)
