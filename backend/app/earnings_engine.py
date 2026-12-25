"""What a download is worth, and the ledger of downloads.

Used by the API and by the delivery bot, which are separate processes, so nothing
in here knows about FastAPI.

A download counts when the file really arrived in Telegram (see _deliver in
delivery_bot.py), not when somebody finished the steps on the website.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import ROUND_DOWN, ROUND_UP, Decimal

from .config import settings

CENT = Decimal("0.000001")


async def get_cpm_rate(conn, country_code: str | None) -> Decimal:
    """Dollars per thousand downloads. '*' is the rate for every other country."""
    rate = await conn.fetchval(
        """SELECT cpm_usd FROM country_rates WHERE country_code IN ($1, '*')
           ORDER BY country_code = '*' LIMIT 1""",
        country_code,
    )
    return rate if rate is not None else Decimal(0)


async def why_not_payable(
    conn, *, file_id: int, owner_id: int, telegram_id: int, visitor_id: str | None, is_bot: bool
) -> str | None:
    """own:    the owner downloaded their own file
    bot:    the way through the website looked like a script
    repeat: the same person already had this file a short time ago. Known by the Telegram
            account, or by the cookie, so neither a new browser nor a second account helps."""
    if await conn.fetchval(
        "SELECT 1 FROM users WHERE id = $1 AND telegram_id = $2", owner_id, telegram_id
    ):
        return "own"
    if is_bot:
        return "bot"
    repeated = await conn.fetchval(
        """SELECT 1 FROM download_events
           WHERE file_id = $1 AND payable AND (telegram_id = $2 OR visitor_id = $3)
             AND created_at > now() - make_interval(hours => $4) LIMIT 1""",
        file_id,
        telegram_id,
        visitor_id,
        settings.earnings_dedupe_hours,
    )
    return "repeat" if repeated else None


async def record_download_event(
    conn,
    *,
    file_id: int,
    owner_id: int,
    delivery_token: str,
    telegram_id: int,
    origin_ip,
    country_code: str | None,
    visitor_id: str | None,
    is_bot: bool,
) -> None:
    """Writes one delivery into the ledger. The caller holds a lock on the row of the
    file, so two deliveries at the same moment cannot both be the first one."""
    reason = await why_not_payable(
        conn,
        file_id=file_id,
        owner_id=owner_id,
        telegram_id=telegram_id,
        visitor_id=visitor_id,
        is_bot=is_bot,
    )
    amount = Decimal(0)
    if reason is None:
        amount = (await get_cpm_rate(conn, country_code) / 1000).quantize(CENT, ROUND_DOWN)

    await conn.execute(
        """INSERT INTO download_events
               (file_id, owner_id, delivery_token, telegram_id, origin_ip, country_code,
                visitor_id, is_bot, payable, reason, amount_usd, available_at)
           VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12)""",
        file_id,
        owner_id,
        delivery_token,
        telegram_id,
        origin_ip,
        country_code,
        visitor_id,
        is_bot,
        reason is None,
        reason,
        amount,
        datetime.now(UTC) + timedelta(days=settings.earnings_hold_days),
    )


def payout_fee(gross: Decimal, flat: Decimal, percent: Decimal) -> Decimal:
    return (flat + gross * percent / 100).quantize(CENT, ROUND_UP)


BALANCE = """
    SELECT COALESCE(SUM(amount_usd) FILTER (
               WHERE payable AND payout_id IS NULL AND available_at <= now()), 0) AS available_usd,
           COALESCE(SUM(amount_usd) FILTER (
               WHERE payable AND payout_id IS NULL AND available_at > now()), 0) AS held_usd,
           COALESCE(SUM(amount_usd) FILTER (WHERE payable), 0) AS lifetime_usd,
           COUNT(*) AS downloads_total,
           COUNT(*) FILTER (WHERE payable) AS downloads_payable
    FROM download_events WHERE owner_id = $1
"""
