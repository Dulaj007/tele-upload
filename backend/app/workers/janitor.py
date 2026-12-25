"""Deletes delivered files after their ten minutes are up, removes deleted files from
the channel, and prunes dead rows.

This lives in the database rather than in the delivery bot's memory on purpose.
A bot restart would otherwise leave a file sitting in someone's chat forever,
which is exactly the promise the bot just made not to break.
"""

from __future__ import annotations

import asyncio
import logging
import time

from telegram.error import BadRequest, Forbidden, TelegramError
from telegram.ext import AIORateLimiter, ExtBot

from ..config import settings
from ..db import close, pool
from ..heartbeat import beat

log = logging.getLogger("janitor")
TICK_SECONDS = 20
PRUNE_SECONDS = 3600


async def sweep_deletions(delivery_bot: ExtBot) -> None:
    db = await pool()
    due = await db.fetch(
        """SELECT id, chat_id, message_id FROM scheduled_deletions
           WHERE done_at IS NULL AND delete_at <= now() ORDER BY delete_at LIMIT 100"""
    )
    for row in due:
        try:
            await delivery_bot.delete_message(row["chat_id"], row["message_id"])
        except (BadRequest, Forbidden) as exc:
            # Already gone, or the user blocked the bot. Either way, stop retrying.
            log.info("skip %s/%s: %s", row["chat_id"], row["message_id"], exc)
        except TelegramError as exc:
            log.warning("delete failed, will retry: %s", exc)
            continue
        await db.execute("UPDATE scheduled_deletions SET done_at = now() WHERE id = $1", row["id"])


async def purge_files(upload_bot: ExtBot) -> str | None:
    """Removes files from the channel some days after their owner deleted them.
    Returns what the operator has to do if Telegram does not allow it."""
    db = await pool()
    problem = None
    due = await db.fetch(
        """SELECT id, channel_message_id FROM files
           WHERE purge_at <= now() AND purged_at IS NULL ORDER BY purge_at LIMIT 20"""
    )
    for row in due:
        try:
            await upload_bot.delete_message(settings.storage_channel_id, row["channel_message_id"])
        except TelegramError as exc:
            if "not found" not in str(exc).lower():
                log.warning("file %s stays in the channel: %s", row["id"], exc)
                problem = f"Deleted files stay in the channel: {exc}"
                await db.execute(
                    "UPDATE files SET purge_at = now() + interval '1 hour' WHERE id = $1",
                    row["id"],
                )
                continue
        await db.execute("UPDATE files SET purged_at = now() WHERE id = $1", row["id"])
    return problem


async def prune() -> None:
    db = await pool()
    for statement in (
        "DELETE FROM signup_sessions WHERE expires_at < now() - interval '1 day'",
        "DELETE FROM password_links WHERE expires_at < now()",
        "DELETE FROM delivery_tokens WHERE expires_at < now() - interval '1 day'",
        "DELETE FROM sessions WHERE expires_at < now()",
        "DELETE FROM admin_sessions WHERE expires_at < now()",
        "DELETE FROM gate_nonces WHERE expires_at < now()",
        "DELETE FROM rate_limits WHERE expires_at < now()",
        "DELETE FROM scheduled_deletions WHERE done_at < now() - interval '1 day'",
        "DELETE FROM bot_states WHERE expires_at < now() - interval '1 day'",
    ):
        await db.execute(statement)
    # The address was only needed to tell people from scripts.
    await db.execute(
        """UPDATE download_events SET origin_ip = NULL
           WHERE origin_ip IS NOT NULL AND created_at < now() - make_interval(days => $1)""",
        settings.ip_retention_days,
    )


def _bot(token: str) -> ExtBot:
    more = {"base_url": f"{settings.telegram_api_url}/bot"} if settings.telegram_api_url else {}
    return ExtBot(token, rate_limiter=AIORateLimiter(max_retries=3), **more)


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # its lines contain the bot token
    pruned = None
    async with _bot(settings.delivery_bot_token) as delivery, _bot(settings.upload_bot_token) as up:
        try:
            while True:
                try:
                    await sweep_deletions(delivery)
                    problem = await purge_files(up)
                    if pruned is None or time.monotonic() - pruned > PRUNE_SECONDS:
                        await prune()
                        pruned = time.monotonic()
                    await beat("janitor", problem)
                except Exception:
                    log.exception("janitor tick failed")
                await asyncio.sleep(TICK_SECONDS)
        finally:
            await close()


if __name__ == "__main__":
    asyncio.run(main())
