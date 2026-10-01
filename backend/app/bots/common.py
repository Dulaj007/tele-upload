"""What both bots have in common."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime
from urllib.parse import urlsplit

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import AIORateLimiter, Application, ContextTypes
from telegram.request import BaseRequest

from ..config import settings
from ..db import close
from ..heartbeat import keep_beating

log = logging.getLogger("bot")


def now() -> datetime:
    return datetime.now(UTC)


def application(name: str, token: str, commands: dict[str, str], request: BaseRequest | None):
    """An Application that survives what Telegram does to bots.

    Updates are handled side by side, so one slow upload does not hold up everybody.
    The rate limiter waits when Telegram asks for a pause instead of giving up."""

    async def started(app: Application) -> None:
        await app.bot.set_my_commands(list(commands.items()))
        app.bot_data["heartbeat"] = asyncio.create_task(keep_beating(name))

    async def stopped(app: Application) -> None:
        app.bot_data["heartbeat"].cancel()
        await close()

    builder = (
        Application.builder()
        .token(token)
        .concurrent_updates(True)
        .rate_limiter(AIORateLimiter(max_retries=3))
        .post_init(started)
        .post_shutdown(stopped)
    )
    if settings.telegram_api_url:
        builder = builder.base_url(f"{settings.telegram_api_url}/bot")
    if request:
        builder = builder.request(request).get_updates_request(request)
    app = builder.build()
    app.add_error_handler(_on_error)
    return app


def run(app: Application) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # its lines contain the bot token
    # Everything that was sent while the bot was away is answered afterwards.
    # Telegram keeps the last allowed_updates for all callers, so it is always sent,
    # or a single manual getUpdates call could silence the buttons for good.
    app.run_polling(drop_pending_updates=False, allowed_updates=Update.ALL_TYPES)


async def _on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    log.error("could not handle an update", exc_info=context.error)
    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "Something went wrong here. Please try again in a moment."
            )
        except Exception:
            log.exception("could not say so either")


def buttons(*rows: list[InlineKeyboardButton | None]) -> InlineKeyboardMarkup | None:
    """A keyboard without the buttons that are None."""
    filled = [[button for button in row if button] for row in rows]
    return InlineKeyboardMarkup([row for row in filled if row]) if any(filled) else None


def site_button(text: str, path: str) -> InlineKeyboardButton | None:
    """Telegram refuses a whole message if one of its buttons leads to an address like
    http://localhost:3000, so while developing there is no button."""
    if "." not in (urlsplit(settings.site_url).hostname or ""):
        return None
    return InlineKeyboardButton(text, url=f"{settings.site_url}{path}")
