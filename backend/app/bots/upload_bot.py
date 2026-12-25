"""Upload bot.

Onboarding is a strict sequence: terms, then group membership, then the menu.
Handlers verify state rather than trusting the callback they received, so a user
cannot reach the upload state by guessing a callback name.

Files are ingested only inside an explicit upload window. Everything else sent
to the bot is ignored with a nudge, which is what keeps stray chatter and
accidental sends out of the library.
"""

from __future__ import annotations

import logging
import re
from datetime import timedelta

from telegram import CopyTextButton, InlineKeyboardButton, Update
from telegram.constants import ChatMemberStatus
from telegram.error import TelegramError
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)
from telegram.request import BaseRequest

from ..config import settings
from ..db import pool
from ..handles import free_handle
from ..security import hash_code, hash_token, new_nonce, new_signup_code, new_slug
from .common import application, buttons, now, run, site_button

log = logging.getLogger("uploadbot")

COMMANDS = {
    "start": "Menu",
    "upload": "Upload files",
    "files": "My latest files",
    "password": "Set a new password",
}
UNSAFE = re.compile(r"[^\w.\- ]+", re.UNICODE)
JOINED = {ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER}


def _sanitise(name: str) -> str:
    return (UNSAFE.sub("_", name.strip()) or "file")[:120]


def _human(size: int) -> str:
    amount = float(size)
    for unit in ("B", "KB", "MB"):
        if amount < 1024:
            return f"{amount:.0f} {unit}" if unit == "B" else f"{amount:.1f} {unit}"
        amount /= 1024
    return f"{amount:.1f} GB"


def _share_url(slug: str) -> str:
    return f"{settings.site_url}/d/{slug}"


# --- onboarding --------------------------------------------------------------


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    # A deep-link payload means this is a signup handoff from the website.
    if context.args:
        await _link_signup(update, context.args[0])
        return
    user = await _require_ready(update)
    if user:
        await _show_menu(update, user["handle"])


async def _link_signup(update: Update, nonce: str) -> None:
    tg = update.effective_user
    db = await pool()
    if await db.fetchval("SELECT 1 FROM users WHERE telegram_id = $1", tg.id):
        await update.message.reply_text(
            "This Telegram account already has a login. Sign in with your handle, "
            "or send /password to set a new password."
        )
        return

    code = new_signup_code()
    linked = await db.fetchval(
        """UPDATE signup_sessions
           SET telegram_id = $1, tg_username = $2, code_hash = $3, state = 'linked'
           WHERE nonce = $4 AND state IN ('pending', 'linked') AND expires_at > now()
           RETURNING 1""",
        tg.id,
        tg.username,
        hash_code(code),
        nonce,
    )
    if not linked:
        await update.message.reply_text(
            "That signup link expired or was already used. Start again from the website."
        )
        return
    handle = await free_handle(db, tg.username, tg.id)
    await update.message.reply_text(
        f"Your handle will be <b>{handle}</b>. It cannot be changed later.\n\n"
        f"Verification code: <code>{code}</code>\n\n"
        "Type it into the tab you left open. It expires in 15 minutes.\n\n"
        "If somebody sent you here and asks for this code, do not give it to them.",
        parse_mode="HTML",
    )


async def password(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """The way back in after a forgotten password. The link works once."""
    user = await _require_ready(update)
    if user is None:
        return
    token = new_nonce()
    db = await pool()
    await db.execute("DELETE FROM password_links WHERE user_id = $1", user["id"])
    await db.execute(
        "INSERT INTO password_links (token_hash, user_id, expires_at) VALUES ($1, $2, $3)",
        hash_token(token),
        user["id"],
        now() + timedelta(minutes=15),
    )
    await update.message.reply_text(
        f"Set a new password for {user['handle']} here:\n{settings.site_url}/reset/{token}\n\n"
        "The link works once and for 15 minutes. Do not pass it on.",
        disable_web_page_preview=True,
    )


async def _show_terms(update: Update) -> None:
    await update.effective_message.reply_text(
        "Before you upload anything, read the terms and the privacy policy:\n"
        f"{settings.site_url}/terms\n{settings.site_url}/privacy\n\n"
        "You are responsible for what you upload. Only upload files you own or "
        "have permission to share.",
        reply_markup=buttons([InlineKeyboardButton("I agree", callback_data="tos:accept")]),
        disable_web_page_preview=True,
    )


async def _show_group(update: Update) -> None:
    await update.effective_message.reply_text(
        "One more step: join the Tele Upload group, then come back and press check.",
        reply_markup=buttons(
            [InlineKeyboardButton("Join the group", url=settings.required_group_url)],
            [InlineKeyboardButton("I joined, check", callback_data="group:check")],
        ),
    )


async def _show_menu(update: Update, handle: str) -> None:
    await update.effective_message.reply_text(
        f"Signed in as {handle}.\n\nWhat would you like to do?",
        reply_markup=buttons(
            [InlineKeyboardButton("Upload files", callback_data="upload:begin")],
            [InlineKeyboardButton("My latest files", callback_data="files:list")],
            [site_button("Open dashboard", "/dashboard")],
        ),
    )


async def _require_ready(update: Update) -> dict | None:
    """The user, once every step before the first upload is done. Otherwise the
    missing step is shown."""
    db = await pool()
    user = await db.fetchrow("SELECT * FROM users WHERE telegram_id = $1", update.effective_user.id)
    if user is None:
        await update.effective_message.reply_text(
            f"Create your login first at {settings.site_url}/signup, then come back."
        )
    elif user["status"] != "active":
        await update.effective_message.reply_text(
            f"This account is suspended. Questions: {settings.site_url}/contact"
        )
    elif user["tos_accepted_at"] is None:
        await _show_terms(update)
    elif user["group_verified_at"] is None and settings.required_group_id:
        await _show_group(update)
    else:
        return dict(user)
    return None


# --- buttons -----------------------------------------------------------------


async def on_accept(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.callback_query.answer()
    db = await pool()
    await db.execute(
        "UPDATE users SET tos_accepted_at = now() WHERE telegram_id = $1", update.effective_user.id
    )
    await start(update, context)


async def on_group_check(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.callback_query.answer()
    tg, message = update.effective_user, update.effective_message
    try:
        member = await context.bot.get_chat_member(settings.required_group_id, tg.id)
    except TelegramError:
        log.exception("could not look into the group; is the bot a member?")
        await message.reply_text("Could not check the group just now. Try again shortly.")
        return
    if member.status not in JOINED:
        await message.reply_text("You are not in the group yet. Join, then press check again.")
        return
    db = await pool()
    await db.execute("UPDATE users SET group_verified_at = now() WHERE telegram_id = $1", tg.id)
    await start(update, context)


async def on_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.callback_query.answer()
    await (begin_upload if update.callback_query.data == "upload:begin" else my_files)(
        update, context
    )


async def begin_upload(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _require_ready(update):
        return
    db = await pool()
    await db.execute(
        """INSERT INTO bot_states (telegram_id, state, expires_at)
           VALUES ($1, 'awaiting_upload', $2)
           ON CONFLICT (telegram_id) DO UPDATE
           SET state = 'awaiting_upload', expires_at = $2, updated_at = now()""",
        update.effective_user.id,
        now() + timedelta(seconds=settings.upload_window_seconds),
    )
    await update.effective_message.reply_text(
        "Ready. Send your files now, as many as you like.\n\n"
        f"I stop listening {settings.upload_window_seconds // 60} minutes after the last one."
    )


async def my_files(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = await _require_ready(update)
    if user is None:
        return
    db = await pool()
    rows = await db.fetch(
        """SELECT slug, original_name, download_count FROM files
           WHERE owner_id = $1 AND deleted_at IS NULL
           ORDER BY created_at DESC LIMIT 10""",
        user["id"],
    )
    if not rows:
        await update.effective_message.reply_text("Nothing uploaded yet. Send /upload to start.")
        return
    lines = [
        f"{r['original_name']} ({r['download_count']} downloads)\n{_share_url(r['slug'])}"
        for r in rows
    ]
    await update.effective_message.reply_text(
        "Your latest files:\n\n" + "\n\n".join(lines), disable_web_page_preview=True
    )


# --- ingest ------------------------------------------------------------------


async def on_file(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = await _require_ready(update)
    if user is None:
        return

    tg, msg = update.effective_user, update.message
    db = await pool()
    # Compared with the time of the message, not of now: a file may have waited
    # while the bot was restarted. Every file keeps the window open.
    listening = await db.fetchval(
        """UPDATE bot_states SET expires_at = GREATEST(expires_at, $3)
           WHERE telegram_id = $1 AND state = 'awaiting_upload' AND expires_at >= $2
           RETURNING 1""",
        tg.id,
        msg.date,
        now() + timedelta(seconds=settings.upload_window_seconds),
    )
    if not listening:
        await msg.reply_text("Send /upload first, then the file.")
        return

    kind = next(k for k in ("document", "video", "audio", "voice", "photo") if getattr(msg, k))
    media = msg.photo[-1] if kind == "photo" else getattr(msg, kind)
    extension = {"photo": "jpg", "voice": "ogg", "video": "mp4", "audio": "mp3"}.get(kind, "bin")
    original = getattr(media, "file_name", None) or f"{kind}-{msg.message_id}.{extension}"
    size = media.file_size or 0

    slug = await _slug_of(db, user["id"], media.file_unique_id)
    if slug:
        await _answer_with_link(msg, f"{original} is already stored.", slug)
        return

    sequence = await db.fetchval(
        "UPDATE users SET file_counter = file_counter + 1 WHERE id = $1 RETURNING file_counter",
        user["id"],
    )
    stored_name = f"{user['handle']}__{sequence:04d}__{_sanitise(original)}"
    try:
        # copy_message, not forward_message: forwarding stamps a "Forwarded from"
        # header that would expose the storage channel to anyone who sees it.
        # No transaction is open meanwhile, Telegram can take its time.
        copied = await context.bot.copy_message(
            chat_id=settings.storage_channel_id,
            from_chat_id=msg.chat_id,
            message_id=msg.message_id,
            caption=stored_name,
        )
    except TelegramError:
        log.exception("could not store %s", stored_name)
        await msg.reply_text(f"{original} could not be stored just now. Please send it again.")
        return

    slug = await db.fetchval(
        """INSERT INTO files (slug, owner_id, channel_message_id, file_unique_id,
                              original_name, stored_name, size_bytes, mime_type, kind)
           VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9)
           ON CONFLICT (owner_id, file_unique_id)
               WHERE file_unique_id IS NOT NULL AND deleted_at IS NULL DO NOTHING
           RETURNING slug""",
        new_slug(),
        user["id"],
        copied.message_id,
        media.file_unique_id,
        original,
        stored_name,
        size,
        getattr(media, "mime_type", None),
        kind,
    )
    if slug is None:
        # The same file was sent twice in one go. The first one won, this copy is not needed.
        slug = await _slug_of(db, user["id"], media.file_unique_id)
        try:
            await context.bot.delete_message(settings.storage_channel_id, copied.message_id)
        except TelegramError:
            log.warning("message %s in the channel is not needed", copied.message_id)
    await _answer_with_link(msg, f"{original} is stored ({_human(size)}).", slug)


async def _slug_of(db, owner_id: int, file_unique_id: str) -> str | None:
    return await db.fetchval(
        """SELECT slug FROM files
           WHERE owner_id = $1 AND file_unique_id = $2 AND deleted_at IS NULL""",
        owner_id,
        file_unique_id,
    )


async def _answer_with_link(msg, text: str, slug: str) -> None:
    url = _share_url(slug)
    await msg.reply_text(
        f"{text}\n\nShare link:\n{url}",
        reply_markup=buttons(
            [
                InlineKeyboardButton("Copy link", copy_text=CopyTextButton(url)),
                site_button("Open page", f"/d/{slug}"),
            ]
        ),
        disable_web_page_preview=True,
    )


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("Send /start for the menu.")


def build(request: BaseRequest | None = None) -> Application:
    app = application("upload bot", settings.upload_bot_token, COMMANDS, request)
    # In a group the bot only looks up who is a member, it does not take part.
    private = filters.ChatType.PRIVATE & filters.UpdateType.MESSAGE
    app.add_handler(CommandHandler("start", start, private))
    app.add_handler(CommandHandler("upload", begin_upload, private))
    app.add_handler(CommandHandler("files", my_files, private))
    app.add_handler(CommandHandler("password", password, private))
    app.add_handler(CallbackQueryHandler(on_accept, pattern="^tos:accept$"))
    app.add_handler(CallbackQueryHandler(on_group_check, pattern="^group:check$"))
    app.add_handler(CallbackQueryHandler(on_menu, pattern="^(upload:begin|files:list)$"))
    media = filters.Document.ALL | filters.VIDEO | filters.AUDIO | filters.PHOTO | filters.VOICE
    app.add_handler(MessageHandler(private & media, on_file))
    app.add_handler(MessageHandler(private & ~media, on_text))
    return app


if __name__ == "__main__":
    run(build())
