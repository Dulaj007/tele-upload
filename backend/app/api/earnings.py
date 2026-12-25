"""Balance, payout requests, and payout destinations.

Payouts are a queue that the operator works through by hand: a request takes the
downloads out of the balance, then an admin pays outside of this system and marks it as
paid, or rejects it, which puts the money back (see admin_money.py). Nothing here sends
money anywhere. That manual step is also the only backstop against fraud.

Which ways to be paid exist is a list the admins keep (payout_method_types), each with
its own fee and minimum. A payment method of a user points at one of them.
"""

from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from ..db import pool
from ..earnings_engine import BALANCE, payout_fee
from .auth import current_user
from .paging import Paging

router = APIRouter(prefix="/earnings", tags=["earnings"])


# --- summary / history --------------------------------------------------------


class Summary(BaseModel):
    available_usd: Decimal
    held_usd: Decimal
    requested_usd: Decimal
    paid_usd: Decimal
    lifetime_usd: Decimal
    downloads_total: int
    downloads_payable: int


@router.get("/summary", response_model=Summary)
async def summary(user: dict = Depends(current_user)) -> Summary:
    db = await pool()
    balance = await db.fetchrow(BALANCE, user["id"])
    payouts = await db.fetchrow(
        """SELECT COALESCE(SUM(amount_net_usd) FILTER (WHERE status = 'pending'), 0) AS requested_usd,
                  COALESCE(SUM(amount_net_usd) FILTER (WHERE status = 'paid'), 0) AS paid_usd
           FROM payouts WHERE user_id = $1""",
        user["id"],
    )
    return Summary(**balance, **payouts)


class Day(BaseModel):
    day: str
    downloads: int
    amount_usd: Decimal


@router.get("/days", response_model=list[Day])
async def days(user: dict = Depends(current_user)) -> list[Day]:
    """The last 30 days, also those on which nothing happened."""
    db = await pool()
    rows = await db.fetch(
        """SELECT to_char(day, 'YYYY-MM-DD') AS day, COUNT(de.id) AS downloads,
                  COALESCE(SUM(de.amount_usd), 0) AS amount_usd
           FROM generate_series(current_date - 29, current_date, interval '1 day') AS day
           LEFT JOIN download_events de
                ON de.owner_id = $1 AND de.created_at >= day AND de.created_at < day + interval '1 day'
           GROUP BY day ORDER BY day""",
        user["id"],
    )
    return [Day(**r) for r in rows]


class HistoryRow(BaseModel):
    file_name: str
    country_code: str | None
    payable: bool
    reason: str | None
    amount_usd: Decimal
    created_at: str


class History(BaseModel):
    rows: list[HistoryRow]
    total: int


@router.get("/history", response_model=History)
async def history(page: Paging, user: dict = Depends(current_user)) -> History:
    db = await pool()
    rows = await db.fetch(
        """SELECT f.original_name AS file_name, de.country_code, de.payable,
                  de.reason, de.amount_usd, de.created_at
           FROM download_events de JOIN files f ON f.id = de.file_id
           WHERE de.owner_id = $1
           ORDER BY de.created_at DESC, de.id DESC LIMIT $2 OFFSET $3""",
        user["id"],
        page.limit,
        page.offset,
    )
    total = await db.fetchval(
        "SELECT COUNT(*) FROM download_events WHERE owner_id = $1", user["id"]
    )
    return History(
        total=total,
        rows=[
            HistoryRow(
                file_name=r["file_name"],
                country_code=r["country_code"],
                payable=r["payable"],
                reason=r["reason"],
                amount_usd=r["amount_usd"],
                created_at=r["created_at"].isoformat(),
            )
            for r in rows
        ],
    )


# --- ways to be paid (admins change them, see admin_money.py) ----------------


class PayoutMethodOption(BaseModel):
    id: int
    name: str
    identifier_label: str
    fee_flat_usd: Decimal
    fee_percent: Decimal
    min_payout_usd: Decimal


@router.get("/payout-methods", response_model=list[PayoutMethodOption])
async def list_payout_method_options() -> list[PayoutMethodOption]:
    db = await pool()
    rows = await db.fetch(
        """SELECT id, name, identifier_label, fee_flat_usd, fee_percent, min_payout_usd
           FROM payout_method_types WHERE is_active ORDER BY name"""
    )
    return [PayoutMethodOption(**dict(r)) for r in rows]


# --- payment methods -----------------------------------------------------------


class PaymentMethodIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    method_type_id: int
    account_identifier: str = Field(min_length=4, max_length=128)


class PaymentMethodOut(BaseModel):
    id: int
    method_name: str
    identifier_label: str
    account_identifier: str
    is_default: bool
    is_active: bool
    fee_flat_usd: Decimal
    fee_percent: Decimal
    min_payout_usd: Decimal


MAX_PAYMENT_METHODS = 10
_PAYMENT_METHOD_SELECT = """
    SELECT pm.id, pmt.name AS method_name, pmt.identifier_label, pm.account_identifier,
           pm.is_default, pmt.is_active, pmt.fee_flat_usd, pmt.fee_percent, pmt.min_payout_usd
    FROM payment_methods pm JOIN payout_method_types pmt ON pmt.id = pm.method_type_id
"""


async def _lock(conn, user: dict) -> None:
    """One change to the money of a user at a time."""
    await conn.execute("SELECT 1 FROM users WHERE id = $1 FOR NO KEY UPDATE", user["id"])


@router.get("/payment-methods", response_model=list[PaymentMethodOut])
async def list_payment_methods(user: dict = Depends(current_user)) -> list[PaymentMethodOut]:
    db = await pool()
    rows = await db.fetch(
        _PAYMENT_METHOD_SELECT + " WHERE pm.user_id = $1 AND pm.removed_at IS NULL"
        " ORDER BY pm.is_default DESC, pm.created_at DESC",
        user["id"],
    )
    return [PaymentMethodOut(**dict(r)) for r in rows]


@router.post("/payment-methods", response_model=PaymentMethodOut)
async def add_payment_method(
    body: PaymentMethodIn, user: dict = Depends(current_user)
) -> PaymentMethodOut:
    db = await pool()
    async with db.acquire() as conn, conn.transaction():
        await _lock(conn, user)
        method_type = await conn.fetchval(
            "SELECT id FROM payout_method_types WHERE id = $1 AND is_active", body.method_type_id
        )
        if method_type is None:
            raise HTTPException(400, "That payout method isn't available.")

        existing = await conn.fetchval(
            "SELECT COUNT(*) FROM payment_methods WHERE user_id = $1 AND removed_at IS NULL",
            user["id"],
        )
        if existing >= MAX_PAYMENT_METHODS:
            raise HTTPException(400, "That is enough. Remove a payment method first.")
        is_default = existing == 0
        new_id = await conn.fetchval(
            """INSERT INTO payment_methods (user_id, method_type_id, account_identifier, is_default)
               VALUES ($1,$2,$3,$4) RETURNING id""",
            user["id"],
            body.method_type_id,
            body.account_identifier,
            is_default,
        )
        row = await conn.fetchrow(_PAYMENT_METHOD_SELECT + " WHERE pm.id = $1", new_id)
    return PaymentMethodOut(**dict(row))


@router.delete("/payment-methods/{method_id}")
async def remove_payment_method(method_id: int, user: dict = Depends(current_user)) -> dict:
    db = await pool()
    async with db.acquire() as conn, conn.transaction():
        await _lock(conn, user)
        removed = await conn.fetchval(
            """UPDATE payment_methods SET removed_at = now(), is_default = false
               WHERE id = $1 AND user_id = $2 AND removed_at IS NULL RETURNING 1""",
            method_id,
            user["id"],
        )
        if removed is None:
            raise HTTPException(404, "No such payment method.")
        # The newest one that is left takes over, so there is always one to pay to
        await conn.execute(
            """UPDATE payment_methods SET is_default = true
               WHERE id = (SELECT id FROM payment_methods
                           WHERE user_id = $1 AND removed_at IS NULL
                           ORDER BY is_default DESC, created_at DESC LIMIT 1)""",
            user["id"],
        )
    return {"ok": True}


@router.post("/payment-methods/{method_id}/default")
async def set_default_payment_method(method_id: int, user: dict = Depends(current_user)) -> dict:
    db = await pool()
    async with db.acquire() as conn, conn.transaction():
        await _lock(conn, user)
        target = await conn.fetchval(
            "SELECT id FROM payment_methods WHERE id = $1 AND user_id = $2 AND removed_at IS NULL",
            method_id,
            user["id"],
        )
        if target is None:
            raise HTTPException(404, "No such payment method.")
        await conn.execute(
            "UPDATE payment_methods SET is_default = false WHERE user_id = $1", user["id"]
        )
        await conn.execute("UPDATE payment_methods SET is_default = true WHERE id = $1", method_id)
    return {"ok": True}


# --- payouts ---------------------------------------------------------------


class PayoutOut(BaseModel):
    id: int
    method_name: str
    account_identifier: str
    amount_gross_usd: Decimal
    fee_usd: Decimal
    amount_net_usd: Decimal
    status: str
    requested_at: str
    resolved_at: str | None
    reference: str | None  # of the transaction it was paid with
    note: str | None  # why it was rejected


def _payout_out(row) -> PayoutOut:
    times = {
        name: row[name].isoformat() if row[name] else None
        for name in ("requested_at", "resolved_at")
    }
    return PayoutOut(**{**row, **times})


@router.get("/payouts", response_model=list[PayoutOut])
async def list_payouts(user: dict = Depends(current_user)) -> list[PayoutOut]:
    db = await pool()
    rows = await db.fetch(
        "SELECT * FROM payouts WHERE user_id = $1 ORDER BY requested_at DESC", user["id"]
    )
    return [_payout_out(r) for r in rows]


@router.post("/payouts", response_model=PayoutOut)
async def request_payout(user: dict = Depends(current_user)) -> PayoutOut:
    db = await pool()
    async with db.acquire() as conn, conn.transaction():
        await _lock(conn, user)
        method = await conn.fetchrow(
            _PAYMENT_METHOD_SELECT
            + " WHERE pm.user_id = $1 AND pm.is_default AND pm.removed_at IS NULL",
            user["id"],
        )
        if method is None:
            raise HTTPException(400, "Add a payment method first.")
        if not method["is_active"]:
            raise HTTPException(
                400, f"{method['method_name']} is not offered any more. Add another payment method."
            )

        rows = await conn.fetch(
            """SELECT id, amount_usd FROM download_events
               WHERE owner_id = $1 AND payable AND payout_id IS NULL AND available_at <= now()""",
            user["id"],
        )
        gross = sum((r["amount_usd"] for r in rows), Decimal(0))
        fee = payout_fee(gross, method["fee_flat_usd"], method["fee_percent"])
        if gross < method["min_payout_usd"] or gross <= fee:
            raise HTTPException(
                400,
                f"{method['method_name']} needs a balance of at least "
                f"${method['min_payout_usd']:.2f}.",
            )

        payout = await conn.fetchrow(
            """INSERT INTO payouts (user_id, payment_method_id, method_name, account_identifier,
                                    amount_gross_usd, fee_usd, amount_net_usd)
               VALUES ($1,$2,$3,$4,$5,$6,$7) RETURNING *""",
            user["id"],
            method["id"],
            method["method_name"],
            method["account_identifier"],
            gross,
            fee,
            gross - fee,
        )
        await conn.execute(
            "UPDATE download_events SET payout_id = $1 WHERE id = ANY($2::bigint[])",
            payout["id"],
            [r["id"] for r in rows],
        )
    return _payout_out(payout)
