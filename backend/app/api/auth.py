"""Signup, login, session, password.

Signup crosses a gap: a browser tab and a Telegram chat with no shared channel.
The deep link carries a nonce into Telegram; the six-digit code carries proof
back out. Without the code, anyone who saw the nonce could finish signup against
someone else's Telegram identity from their own browser.

A forgotten password goes the same way: whoever holds the Telegram account gets a
link from the upload bot. There is no email address anywhere in this service.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import asyncpg
from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from ..client import client_key
from ..config import settings
from ..db import pool
from ..handles import free_handle
from ..rate_limits import forgive, rate_limit
from ..security import (
    MAX_PASSWORD,
    MIN_PASSWORD,
    hash_password,
    hash_token,
    new_nonce,
    same_code,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])

SIGNUP_TTL = timedelta(minutes=15)
MAX_CODE_ATTEMPTS = 5
QUARTER_HOUR = 900


def _now() -> datetime:
    return datetime.now(UTC)


# --- signup ------------------------------------------------------------------


class SignupStart(BaseModel):
    deep_link: str
    nonce: str


@router.post("/signup/start", response_model=SignupStart)
async def signup_start(request: Request) -> SignupStart:
    await rate_limit(f"rl:signup:{client_key(request)}", 10, 3600)

    nonce = new_nonce()
    db = await pool()
    await db.execute(
        "INSERT INTO signup_sessions (nonce, expires_at) VALUES ($1, $2)",
        nonce,
        _now() + SIGNUP_TTL,
    )
    return SignupStart(
        deep_link=f"https://t.me/{settings.upload_bot_username}?start={nonce}", nonce=nonce
    )


class SignupStatus(BaseModel):
    state: str
    handle: str | None = None


@router.get("/signup/{nonce}", response_model=SignupStatus)
async def signup_status(nonce: str) -> SignupStatus:
    """Polled by the browser every two seconds while the user is in Telegram."""
    db = await pool()
    row = await db.fetchrow("SELECT * FROM signup_sessions WHERE nonce = $1", nonce)
    if row is None:
        raise HTTPException(404, "Unknown signup session.")
    if row["expires_at"] < _now():
        return SignupStatus(state="expired")
    handle = None
    if row["telegram_id"]:
        handle = await free_handle(db, row["tg_username"], row["telegram_id"])
    return SignupStatus(state=row["state"], handle=handle)


class CodeSubmit(BaseModel):
    code: str = Field(min_length=6, max_length=6)


@router.post("/signup/{nonce}/code", response_model=SignupStatus)
async def signup_code(nonce: str, body: CodeSubmit, request: Request) -> SignupStatus:
    await rate_limit(f"rl:code:{client_key(request)}", 30, QUARTER_HOUR)

    db = await pool()
    # Counted in a statement of its own, before the code is looked at. Counting it
    # in a transaction that ends with an exception would take the count back.
    row = await db.fetchrow(
        """UPDATE signup_sessions SET attempts = attempts + 1
           WHERE nonce = $1 AND state = 'linked' AND expires_at > now()
           RETURNING *""",
        nonce,
    )
    if row is None:
        state = await db.fetchval(
            "SELECT state FROM signup_sessions WHERE nonce = $1 AND expires_at > now()", nonce
        )
        if state == "pending":
            raise HTTPException(400, "Open the Telegram link first.")
        if state == "burned":
            raise HTTPException(429, "Too many wrong codes. Start again.")
        raise HTTPException(404, "This signup expired. Start again.")

    correct = row["attempts"] <= MAX_CODE_ATTEMPTS and same_code(body.code, row["code_hash"])
    left = MAX_CODE_ATTEMPTS - row["attempts"]
    if correct or left <= 0:
        await db.execute(
            "UPDATE signup_sessions SET state = $2 WHERE nonce = $1",
            nonce,
            "verified" if correct else "burned",
        )
    if not correct:
        if left <= 0:
            raise HTTPException(429, "Too many wrong codes. Start again.")
        tries = "1 attempt" if left == 1 else f"{left} attempts"
        raise HTTPException(400, f"Wrong code. {tries} left.")

    handle = await free_handle(db, row["tg_username"], row["telegram_id"])
    return SignupStatus(state="verified", handle=handle)


class PasswordSubmit(BaseModel):
    password: str = Field(min_length=MIN_PASSWORD, max_length=MAX_PASSWORD)


@router.post("/signup/{nonce}/password")
async def signup_password(nonce: str, body: PasswordSubmit, response: Response) -> dict:
    password_hash = await hash_password(body.password)
    db = await pool()
    try:
        async with db.acquire() as conn, conn.transaction():
            row = await conn.fetchrow(
                """UPDATE signup_sessions SET state = 'consumed'
                   WHERE nonce = $1 AND state = 'verified' AND expires_at > now()
                   RETURNING *""",
                nonce,
            )
            if row is None:
                raise HTTPException(400, "This signup expired. Start again.")
            handle = await free_handle(conn, row["tg_username"], row["telegram_id"])
            user_id = await conn.fetchval(
                """INSERT INTO users (telegram_id, telegram_username, handle, password_hash,
                                      tos_accepted_at)
                   VALUES ($1, $2, $3, $4, now()) RETURNING id""",
                row["telegram_id"],
                row["tg_username"],
                handle,
                password_hash,
            )
            token = await _open_session(conn, user_id)
    except asyncpg.UniqueViolationError as exc:
        if exc.constraint_name == "users_telegram_id_key":
            raise HTTPException(409, "That Telegram account already has a login.") from exc
        # Somebody took the name in the same moment. The signup is still open.
        raise HTTPException(409, "That name was just taken. Try again.") from exc

    _set_cookie(response, token)
    return {"handle": handle}


# --- login -------------------------------------------------------------------


class Login(BaseModel):
    handle: str = Field(max_length=64)
    password: str = Field(max_length=MAX_PASSWORD)


@router.post("/login")
async def login(body: Login, request: Request, response: Response) -> dict:
    # Only failures count, and only against the place they come from. A limit on the
    # name alone would let any stranger lock its owner out.
    client = client_key(request)
    limits = {
        f"rl:login:ip:{client}": 30,
        f"rl:login:{client}:{body.handle.strip().lower()}": 5,
    }
    for key, limit in limits.items():
        await rate_limit(key, limit, QUARTER_HOUR)

    db = await pool()
    row = await db.fetchrow(
        "SELECT id, handle, password_hash, status FROM users WHERE lower(handle) = lower($1)",
        body.handle.strip().removeprefix("@"),
    )
    # Same message and same time either way, so the answer does not tell who has an account.
    if not await verify_password(body.password, row and row["password_hash"]):
        raise HTTPException(401, "That handle and password do not match.")
    for key in limits:
        await forgive(key)
    if row["status"] != "active":
        raise HTTPException(403, "This account is suspended.")

    _set_cookie(response, await _open_session(db, row["id"]))
    return {"handle": row["handle"]}


@router.post("/logout")
async def logout(response: Response, sluice_session: str | None = Cookie(None)) -> dict:
    if sluice_session:
        db = await pool()
        await db.execute("DELETE FROM sessions WHERE token = $1", hash_token(sluice_session))
    response.delete_cookie("sluice_session", path="/")
    return {"ok": True}


async def _open_session(conn, user_id: int) -> str:
    token = new_nonce()
    await conn.execute(
        "INSERT INTO sessions (token, user_id, expires_at) VALUES ($1, $2, $3)",
        hash_token(token),
        user_id,
        _now() + timedelta(days=settings.session_ttl_days),
    )
    return token


def _set_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        "sluice_session",
        token,
        httponly=True,
        samesite="lax",
        secure=settings.site_url.startswith("https"),
        max_age=settings.session_ttl_days * 86400,
        path="/",
    )


# --- dependency --------------------------------------------------------------


async def current_user(sluice_session: str | None = Cookie(None)) -> dict:
    if not sluice_session:
        raise HTTPException(401, "Sign in to continue.")
    db = await pool()
    row = await db.fetchrow(
        """SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id
           WHERE s.token = $1 AND s.expires_at > now() AND u.status = 'active'""",
        hash_token(sluice_session),
    )
    if row is None:
        raise HTTPException(401, "Your session expired. Sign in again.")
    return dict(row)


# --- password ----------------------------------------------------------------


async def _replace_password(conn, user_id: int, password_hash: str) -> str:
    """Whoever knew the old password is signed out everywhere. Returns a new session."""
    await conn.execute("UPDATE users SET password_hash = $2 WHERE id = $1", user_id, password_hash)
    await conn.execute("DELETE FROM sessions WHERE user_id = $1", user_id)
    await conn.execute("DELETE FROM password_links WHERE user_id = $1", user_id)
    return await _open_session(conn, user_id)


class PasswordChange(BaseModel):
    current: str = Field(max_length=MAX_PASSWORD)
    password: str = Field(min_length=MIN_PASSWORD, max_length=MAX_PASSWORD)


@router.post("/password")
async def change_password(
    body: PasswordChange, response: Response, user: dict = Depends(current_user)
) -> dict:
    key = f"rl:password:{user['id']}"
    await rate_limit(key, 5, QUARTER_HOUR)
    if not await verify_password(body.current, user["password_hash"]):
        raise HTTPException(400, "The current password is not right.")
    await forgive(key)

    password_hash = await hash_password(body.password)
    db = await pool()
    async with db.acquire() as conn, conn.transaction():
        token = await _replace_password(conn, user["id"], password_hash)
    _set_cookie(response, token)
    return {"ok": True}


@router.get("/reset/{token}")
async def reset_link(token: str) -> dict:
    db = await pool()
    handle = await db.fetchval(
        """SELECT u.handle FROM password_links l JOIN users u ON u.id = l.user_id
           WHERE l.token_hash = $1 AND l.expires_at > now() AND u.status = 'active'""",
        hash_token(token),
    )
    if handle is None:
        raise HTTPException(404, "This link expired or was already used.")
    return {"handle": handle}


@router.post("/reset/{token}")
async def reset_password(token: str, body: PasswordSubmit, response: Response) -> dict:
    await reset_link(token)  # says no before the slow part
    password_hash = await hash_password(body.password)
    db = await pool()
    async with db.acquire() as conn, conn.transaction():
        user_id = await conn.fetchval(
            """DELETE FROM password_links WHERE token_hash = $1 AND expires_at > now()
               RETURNING user_id""",
            hash_token(token),
        )
        if user_id is None:
            raise HTTPException(404, "This link expired or was already used.")
        session = await _replace_password(conn, user_id, password_hash)
    _set_cookie(response, session)
    return {"ok": True}
