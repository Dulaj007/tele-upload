"""Delivery bot.

Separate token from the upload bot on purpose: trouble on the delivery side does
not stop ingest, and vice versa.

Most people who reach this bot have never heard of Tele Upload. They followed a link
someone sent them. So this bot asks for nothing except a one-time terms
acknowledgement: no account, no password, no group. Requiring any of those
would break every share link sent to anyone outside the system, which is the
whole point of a share link.
"""

from __future__ import annotations

import logging
from datetime import timedelta

from telegram import InlineKeyboardButton, Update
from telegram.error import BadRequest, Forbidden, TelegramError
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)
from telegram.request import BaseRequest

from .. import earnings_engine
from ..config import settings
from ..db import pool
from .common import application, buttons, now, run

log = logging.getLogger("deliverybot")

COMMANDS = {"start": "How this works"}
# What Telegram says when the message in the storage channel no longer exists.
GONE = ("message to copy not found", "message_id_invalid", "message can't be copied")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args:
        await update.message.reply_text(
            "This bot delivers files from Tele Upload.\n\n"
            f"Open a share link on {settings.site_url}, finish the steps, and it "
            "will send you back here with your file.",
            disable_web_page_preview=True,
        )
        return

    token, tg = context.args[0], update.effective_user
    db = await pool()
    known = await db.fetchval(
        """SELECT 1 FROM recipients WHERE telegram_id = $1
           UNION ALL SELECT 1 FROM users WHERE telegram_id = $1""",
        tg.id,
    )
    if known:
        await _deliver(update, context, token)
        return

    # The button carries the token, so nothing has to be remembered in between and a
    # restart of the bot does not matter. 64 bytes fit in there.
    await update.message.reply_text(
        "First time here. Tele Upload delivers files that other people shared with you.\n\n"
        f"Terms: {settings.site_url}/terms\nPrivacy: {settings.site_url}/privacy\n\n"
        "Agree once and your file follows immediately.",
        reply_markup=buttons(
            [InlineKeyboardButton("I agree, send the file", callback_data=f"accept:{token}"[:64])]
        ),
        disable_web_page_preview=True,
    )


async def on_accept(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.callback_query.answer()
    db = await pool()
    await db.execute(
        "INSERT INTO recipients (telegram_id) VALUES ($1) ON CONFLICT (telegram_id) DO NOTHING",
        update.effective_user.id,
    )
    await _deliver(update, context, update.callback_query.data.partition(":")[2])


async def on_again(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.callback_query.answer()
    await _deliver(update, context, update.callback_query.data.partition(":")[2])


async def _deliver(update: Update, context: ContextTypes.DEFAULT_TYPE, token: str) -> None:
    tg, chat_id = update.effective_user, update.effective_chat.id
    message = update.effective_message
    db = await pool()

    # Claimed in a single statement, so of two taps only one goes through. A claim
    # that was never finished, because the bot was stopped, lapses after a minute.
    row = await db.fetchrow(
        """UPDATE delivery_tokens dt SET claimed_at = now()
             FROM files f JOIN users u ON u.id = f.owner_id
            WHERE dt.token = $1 AND f.id = dt.file_id
              AND dt.consumed_at IS NULL AND dt.expires_at > now()
              AND (dt.claimed_at IS NULL OR dt.claimed_at < now() - interval '1 minute')
              AND f.deleted_at IS NULL AND f.lost_at IS NULL AND u.status = 'active'
        RETURNING dt.*, f.owner_id, f.channel_message_id, f.original_name""",
        token,
    )
    if row is None:
        await message.reply_text(await _why_not(db, token))
        return

    minutes = settings.delivered_message_ttl_seconds // 60
    try:
        sent = await context.bot.copy_message(
            chat_id=chat_id,
            from_chat_id=settings.storage_channel_id,
            message_id=row["channel_message_id"],
            caption=(
                f"{row['original_name'][:200]}\n\nThis message is deleted in {minutes} minutes. "
                "Save the file if you want to keep it."
            ),
        )
    except TelegramError as exc:
        # Nothing arrived, so the link stays good, with a little extra time to try again.
        await db.execute(
            """UPDATE delivery_tokens
               SET claimed_at = NULL, expires_at = GREATEST(expires_at, $2) WHERE token = $1""",
            token,
            now() + timedelta(seconds=settings.delivery_token_ttl_seconds),
        )
        await _explain_failure(message, db, row, exc)
        return

    async with db.acquire() as conn, conn.transaction():
        await conn.execute(
            """UPDATE delivery_tokens
               SET consumed_at = now(), consumed_by_telegram_id = $2 WHERE token = $1""",
            token,
            tg.id,
        )
        await conn.execute(
            "INSERT INTO scheduled_deletions (chat_id, message_id, delete_at) VALUES ($1, $2, $3)",
            chat_id,
            sent.message_id,
            now() + timedelta(seconds=settings.delivered_message_ttl_seconds),
        )
        await conn.execute(
            "UPDATE files SET download_count = download_count + 1 WHERE id = $1", row["file_id"]
        )
        # This is the only point a "download" is real: the file actually reached
        # someone. IP/country/bot-flag were captured earlier, at the web gate's
        # last step, and ride along on the delivery_tokens row read above.
        await earnings_engine.record_download_event(
            conn,
            file_id=row["file_id"],
            owner_id=row["owner_id"],
            delivery_token=token,
            telegram_id=tg.id,
            origin_ip=row["origin_ip"],
            country_code=row["country_code"],
            visitor_id=row["visitor_id"],
            is_bot=row["is_bot"],
        )


async def _why_not(db, token: str) -> str:
    row = await db.fetchrow(
        """SELECT dt.*, dt.expires_at < now() AS expired,
                  f.deleted_at IS NOT NULL OR f.lost_at IS NOT NULL OR u.status <> 'active' AS gone
           FROM delivery_tokens dt JOIN files f ON f.id = dt.file_id
                                   JOIN users u ON u.id = f.owner_id
           WHERE dt.token = $1""",
        token,
    )
    if row is None:
        return "That link is not valid. Start the download again on the website."
    if row["consumed_at"]:
        return "That link was already used. Each one works once, so go back and repeat the steps."
    if row["gone"]:
        return "This file was removed."
    if row["expired"]:
        return "That link expired. Go back and repeat the steps."
    return "Your file is on its way."


async def _explain_failure(message, db, row, exc: TelegramError) -> None:
    if isinstance(exc, Forbidden):
        log.info("%s blocked the bot", message.chat_id)
        return
    if isinstance(exc, BadRequest) and any(text in str(exc).lower() for text in GONE):
        log.error("file %s is missing in the channel: %s", row["file_id"], exc)
        await db.execute("UPDATE files SET lost_at = now() WHERE id = $1", row["file_id"])
        await message.reply_text("This file no longer exists. We have made a note for its owner.")
        return
    log.error("delivery of file %s failed: %s", row["file_id"], exc)
    await message.reply_text(
        f"Telegram did not let {row['original_name'][:200]} through just now. "
        "Your link is still good.",
        reply_markup=buttons(
            [InlineKeyboardButton("Try again", callback_data=f"again:{row['token']}")]
        ),
    )


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Files come here from a share link on the website. Open the link and follow the steps."
    )


def build(request: BaseRequest | None = None) -> Application:
    app = application("delivery bot", settings.delivery_bot_token, COMMANDS, request)
    private = filters.ChatType.PRIVATE & filters.UpdateType.MESSAGE
    app.add_handler(CommandHandler("start", start, private))
    app.add_handler(CallbackQueryHandler(on_accept, pattern="^accept:"))
    app.add_handler(CallbackQueryHandler(on_again, pattern="^again:"))
    app.add_handler(MessageHandler(private, on_text))
    return app


if __name__ == "__main__":
    run(build())
