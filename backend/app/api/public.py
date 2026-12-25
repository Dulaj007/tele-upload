"""What anybody may read, the contact form, and file reports.

Contact and report submissions are both unauthenticated by design -- the
homepage's whole audience for contact is people without an account yet, and
recipients on the download gate are strangers by design throughout this app.
Both are rate-limited per IP since nothing else stops someone from spamming
either one.
"""

from __future__ import annotations

import re
from decimal import Decimal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from ..client import client_key
from ..config import settings
from ..db import pool
from ..earnings_engine import get_cpm_rate
from ..rate_limits import rate_limit
from .download import load_file

router = APIRouter(prefix="/public", tags=["public"])

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class Rate(BaseModel):
    country_code: str
    cpm_usd: Decimal


class Facts(BaseModel):
    rates: list[Rate]
    other_countries_usd: Decimal
    hold_days: int
    repeat_hours: int
    min_payout_usd: Decimal | None
    payout_methods: list[str]
    delete_after_minutes: int
    gate_steps: int
    gate_step_seconds: int


@router.get("/facts", response_model=Facts)
async def facts() -> Facts:
    """Every number the public pages talk about, so none of them is written down twice."""
    db = await pool()
    rates = await db.fetch(
        "SELECT country_code, cpm_usd FROM country_rates ORDER BY cpm_usd DESC, country_code"
    )
    methods = await db.fetch(
        "SELECT name, min_payout_usd FROM payout_method_types WHERE is_active ORDER BY name"
    )
    return Facts(
        rates=[Rate(**r) for r in rates if r["country_code"] != "*"],
        other_countries_usd=await get_cpm_rate(db, None),
        hold_days=settings.earnings_hold_days,
        repeat_hours=settings.earnings_dedupe_hours,
        min_payout_usd=min((m["min_payout_usd"] for m in methods), default=None),
        payout_methods=[m["name"] for m in methods],
        delete_after_minutes=max(1, settings.delivered_message_ttl_seconds // 60),
        gate_steps=settings.gate_steps,
        gate_step_seconds=settings.gate_step_seconds,
    )


class SharedFile(BaseModel):
    slug: str
    name: str
    size_bytes: int
    kind: str
    owner: str


@router.get("/files/{slug}", response_model=SharedFile)
async def shared_file(slug: str) -> SharedFile:
    """For the page and the preview of a link. Asked by the website, not by the visitor,
    so there is no limit here: it would count all visitors as one."""
    file = await load_file(slug)
    return SharedFile(
        slug=slug,
        name=file["original_name"],
        size_bytes=file["size_bytes"],
        kind=file["kind"],
        owner=file["handle"],
    )


# --- contact -----------------------------------------------------------------


class ContactIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=254)
    message: str = Field(min_length=1, max_length=4000)


@router.post("/contact")
async def submit_contact(body: ContactIn, request: Request) -> dict:
    await rate_limit(f"rl:contact:{client_key(request)}", 5, 3600)
    if not EMAIL_RE.match(body.email):
        raise HTTPException(400, "That doesn't look like a valid email address.")

    db = await pool()
    await db.execute(
        "INSERT INTO contact_messages (name, email, message) VALUES ($1, $2, $3)",
        body.name.strip(),
        body.email.strip(),
        body.message.strip(),
    )
    return {"ok": True}


# --- file reports --------------------------------------------------------------


class ReportIn(BaseModel):
    reason: str = Field(min_length=1, max_length=40)
    message: str | None = Field(default=None, max_length=2000)


@router.post("/files/{slug}/report")
async def report_file(slug: str, body: ReportIn, request: Request) -> dict:
    await rate_limit(f"rl:report:{client_key(request)}", 5, 3600)

    db = await pool()
    file_id = await db.fetchval("SELECT id FROM files WHERE slug = $1 AND deleted_at IS NULL", slug)
    if file_id is None:
        raise HTTPException(404, "That file is not here. It may have been removed.")

    await db.execute(
        "INSERT INTO file_reports (file_id, reason, message) VALUES ($1, $2, $3)",
        file_id,
        body.reason,
        body.message.strip() if body.message else None,
    )
    return {"ok": True}
