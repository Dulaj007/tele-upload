"""Admin panel, the part about money: payouts, rates and the ways to be paid."""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Literal

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel, ConfigDict, Field

from ..config import settings
from ..db import pool
from ..earnings_engine import payout_fee
from .admin import current_admin, note_down
from .paging import Paging

router = APIRouter(prefix="/admin", tags=["admin"])

Money = Annotated[Decimal, Field(ge=0, le=100_000, decimal_places=4)]
Percent = Annotated[Decimal, Field(ge=0, lt=100, decimal_places=4)]


# --- payouts -------------------------------------------------------------------


class PayoutRow(BaseModel):
    id: int
    user_id: int
    handle: str
    user_status: str
    method_name: str
    account_identifier: str
    amount_gross_usd: Decimal
    fee_usd: Decimal
    amount_net_usd: Decimal
    status: str
    requested_at: str
    resolved_at: str | None
    reference: str | None
    note: str | None
    # How believable the request is: many downloads by a handful of people are not
    downloads: int
    people: int


class PayoutList(BaseModel):
    total: int
    rows: list[PayoutRow]


@router.get("/payouts", response_model=PayoutList)
async def list_payouts(
    page: Paging,
    status: Literal["pending", "paid", "rejected"] = "pending",
    admin: dict = Depends(current_admin),
) -> PayoutList:
    db = await pool()
    # The oldest open request first, but the newest finished one
    order = "p.requested_at" if status == "pending" else "p.resolved_at DESC"
    rows = await db.fetch(
        f"""SELECT p.*, u.handle, u.status AS user_status,
                   (SELECT COUNT(*) FROM download_events WHERE payout_id = p.id) AS downloads,
                   (SELECT COUNT(DISTINCT telegram_id) FROM download_events
                        WHERE payout_id = p.id) AS people
            FROM payouts p JOIN users u ON u.id = p.user_id
            WHERE p.status = $1 ORDER BY {order}, p.id LIMIT $2 OFFSET $3""",
        status,
        page.limit,
        page.offset,
    )
    return PayoutList(
        total=await db.fetchval("SELECT COUNT(*) FROM payouts WHERE status = $1", status),
        rows=[
            PayoutRow(
                **{
                    **r,
                    "requested_at": r["requested_at"].isoformat(),
                    "resolved_at": r["resolved_at"] and r["resolved_at"].isoformat(),
                }
            )
            for r in rows
        ],
    )


class Paid(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    reference: str = Field(min_length=1, max_length=200)


@router.post("/payouts/{payout_id}/paid")
async def mark_paid(payout_id: int, body: Paid, admin: dict = Depends(current_admin)) -> dict:
    db = await pool()
    async with db.acquire() as conn, conn.transaction():
        amount = await conn.fetchval(
            """UPDATE payouts SET status = 'paid', resolved_at = now(), reference = $2
               WHERE id = $1 AND status = 'pending' RETURNING amount_net_usd""",
            payout_id,
            body.reference,
        )
        if amount is None:
            raise HTTPException(404, "No such open payout.")
        await note_down(conn, admin, "payout paid", f"#{payout_id}, ${amount:.2f}", body.reference)
    return {"ok": True}


class Rejected(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    note: str = Field(min_length=1, max_length=500)
    # Without this the money goes back into the balance, for example after a wrong
    # address. With it the downloads stop counting, for example after a fraud.
    void: bool = False


@router.post("/payouts/{payout_id}/reject")
async def reject(payout_id: int, body: Rejected, admin: dict = Depends(current_admin)) -> dict:
    db = await pool()
    async with db.acquire() as conn, conn.transaction():
        amount = await conn.fetchval(
            """UPDATE payouts SET status = 'rejected', resolved_at = now(), note = $2
               WHERE id = $1 AND status = 'pending' RETURNING amount_net_usd""",
            payout_id,
            body.note,
        )
        if amount is None:
            raise HTTPException(404, "No such open payout.")
        if body.void:
            await conn.execute(
                """UPDATE download_events
                   SET payable = false, reason = 'void', amount_usd = 0, payout_id = NULL
                   WHERE payout_id = $1""",
                payout_id,
            )
        else:
            await conn.execute(
                "UPDATE download_events SET payout_id = NULL WHERE payout_id = $1", payout_id
            )
        action = "payout rejected, downloads void" if body.void else "payout rejected"
        await note_down(conn, admin, action, f"#{payout_id}, ${amount:.2f}", body.note)
    return {"ok": True}


# --- rates -----------------------------------------------------------------------


class Rate(BaseModel):
    country_code: str
    cpm_usd: Decimal
    updated_at: str


class RateIn(BaseModel):
    cpm_usd: Money


# '*' stands for every country without a rate of its own
CountryCode = Annotated[str, Path(pattern=r"^([A-Z]{2}|\*)$")]


@router.get("/rates", response_model=list[Rate])
async def list_rates(admin: dict = Depends(current_admin)) -> list[Rate]:
    db = await pool()
    rows = await db.fetch(
        "SELECT * FROM country_rates ORDER BY country_code <> '*', cpm_usd DESC, country_code"
    )
    return [Rate(**{**r, "updated_at": r["updated_at"].isoformat()}) for r in rows]


@router.put("/rates/{country_code}")
async def set_rate(
    country_code: CountryCode, body: RateIn, admin: dict = Depends(current_admin)
) -> dict:
    """For downloads from now on. What is in the ledger keeps its amount."""
    db = await pool()
    async with db.acquire() as conn, conn.transaction():
        await conn.execute(
            """INSERT INTO country_rates (country_code, cpm_usd) VALUES ($1, $2)
               ON CONFLICT (country_code) DO UPDATE SET cpm_usd = $2, updated_at = now()""",
            country_code,
            body.cpm_usd,
        )
        await note_down(conn, admin, "rate changed", country_code, f"${body.cpm_usd}")
    return {"ok": True}


@router.delete("/rates/{country_code}")
async def remove_rate(country_code: CountryCode, admin: dict = Depends(current_admin)) -> dict:
    if country_code == "*":
        raise HTTPException(400, "The rate for all other countries can only be changed.")
    db = await pool()
    async with db.acquire() as conn, conn.transaction():
        if not await conn.fetchval(
            "DELETE FROM country_rates WHERE country_code = $1 RETURNING 1", country_code
        ):
            raise HTTPException(404, "No such rate.")
        await note_down(conn, admin, "rate removed", country_code)
    return {"ok": True}


# --- ways to be paid -----------------------------------------------------------------


class MethodOut(BaseModel):
    id: int
    name: str
    identifier_label: str
    fee_flat_usd: Decimal
    fee_percent: Decimal
    min_payout_usd: Decimal
    is_active: bool


class MethodIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=60)
    identifier_label: str = Field(default="Account details", min_length=1, max_length=60)
    fee_flat_usd: Money = Decimal(0)
    fee_percent: Percent = Decimal(0)
    min_payout_usd: Money = settings.min_payout_usd
    is_active: bool = True


@router.get("/payout-methods", response_model=list[MethodOut])
async def list_methods(admin: dict = Depends(current_admin)) -> list[MethodOut]:
    db = await pool()
    rows = await db.fetch("SELECT * FROM payout_method_types ORDER BY is_active DESC, name")
    return [MethodOut(**dict(r)) for r in rows]


@router.post("/payout-methods", response_model=MethodOut)
async def add_method(body: MethodIn, admin: dict = Depends(current_admin)) -> MethodOut:
    return await _save_method(admin, body, None)


@router.put("/payout-methods/{method_id}", response_model=MethodOut)
async def change_method(
    method_id: int, body: MethodIn, admin: dict = Depends(current_admin)
) -> MethodOut:
    return await _save_method(admin, body, method_id)


async def _save_method(admin: dict, body: MethodIn, method_id: int | None) -> MethodOut:
    smallest = body.min_payout_usd
    if payout_fee(smallest, body.fee_flat_usd, body.fee_percent) >= smallest:
        raise HTTPException(400, "The smallest payout has to be larger than its fees.")

    values = list(body.model_dump().values())
    db = await pool()
    async with db.acquire() as conn, conn.transaction():
        try:
            if method_id is None:
                row = await conn.fetchrow(
                    """INSERT INTO payout_method_types
                           (name, identifier_label, fee_flat_usd, fee_percent, min_payout_usd, is_active)
                       VALUES ($1,$2,$3,$4,$5,$6) RETURNING *""",
                    *values,
                )
            else:
                row = await conn.fetchrow(
                    """UPDATE payout_method_types
                       SET name = $1, identifier_label = $2, fee_flat_usd = $3, fee_percent = $4,
                           min_payout_usd = $5, is_active = $6, updated_at = now()
                       WHERE id = $7 RETURNING *""",
                    *values,
                    method_id,
                )
        except asyncpg.UniqueViolationError as exc:
            raise HTTPException(409, "A payout method with that name already exists.") from exc
        if row is None:
            raise HTTPException(404, "No such payout method.")
        await note_down(
            conn,
            admin,
            "payout method changed" if method_id else "payout method added",
            row["name"],
            f"${row['fee_flat_usd']:.2f} + {row['fee_percent']:.2f} %, from ${row['min_payout_usd']:.2f}"
            + ("" if row["is_active"] else ", off"),
        )
    return MethodOut(**dict(row))
