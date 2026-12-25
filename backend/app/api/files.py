"""The files of the signed-in user. Uploads happen in the bot, by design."""

from __future__ import annotations

from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..config import settings
from ..db import pool
from ..library import delete_file, restore_file
from .auth import current_user
from .paging import Paging, contains

router = APIRouter(prefix="/files", tags=["files"])


class FileRow(BaseModel):
    slug: str
    name: str
    size_bytes: int
    kind: str
    download_count: int
    earned_usd: Decimal
    created_at: str
    share_url: str
    lost: bool  # The channel does not have it any more, the link is dead
    kept_until: str | None  # Only of deleted files that can still be brought back


class FileList(BaseModel):
    total: int
    rows: list[FileRow]


SORTS = {
    "newest": "f.id DESC",
    "downloads": "f.download_count DESC, f.id DESC",
    "size": "f.size_bytes DESC, f.id DESC",
}


@router.get("", response_model=FileList)
async def list_files(
    page: Paging,
    q: str = "",
    sort: Literal["newest", "downloads", "size"] = "newest",
    deleted: bool = False,
    user: dict = Depends(current_user),
) -> FileList:
    db = await pool()
    state = (
        "f.deleted_at IS NOT NULL AND f.purged_at IS NULL" if deleted else "f.deleted_at IS NULL"
    )
    found = f"FROM files f WHERE f.owner_id = $1 AND f.original_name ILIKE $2 AND {state}"
    rows = await db.fetch(
        f"""SELECT f.*, (SELECT COALESCE(SUM(amount_usd), 0) FROM download_events
                         WHERE file_id = f.id AND payable) AS earned_usd
            {found} ORDER BY {SORTS[sort]} LIMIT $3 OFFSET $4""",
        user["id"],
        contains(q),
        page.limit,
        page.offset,
    )
    return FileList(
        total=await db.fetchval(f"SELECT COUNT(*) {found}", user["id"], contains(q)),
        rows=[
            FileRow(
                slug=r["slug"],
                name=r["original_name"],
                size_bytes=r["size_bytes"],
                kind=r["kind"],
                download_count=r["download_count"],
                earned_usd=r["earned_usd"],
                created_at=r["created_at"].isoformat(),
                share_url=f"{settings.site_url}/d/{r['slug']}",
                lost=r["lost_at"] is not None,
                kept_until=r["purge_at"].isoformat() if r["purge_at"] else None,
            )
            for r in rows
        ],
    )


async def _own_file(db, slug: str, user: dict) -> int:
    file_id = await db.fetchval(
        "SELECT id FROM files WHERE slug = $1 AND owner_id = $2", slug, user["id"]
    )
    if file_id is None:
        raise HTTPException(404, "No such file.")
    return file_id


@router.delete("/{slug}")
async def delete(slug: str, user: dict = Depends(current_user)) -> dict:
    db = await pool()
    if not await delete_file(db, await _own_file(db, slug, user)):
        raise HTTPException(404, "No such file.")
    return {"ok": True}


@router.post("/{slug}/restore")
async def restore(slug: str, user: dict = Depends(current_user)) -> dict:
    db = await pool()
    if problem := await restore_file(db, await _own_file(db, slug, user)):
        raise HTTPException(409, problem)
    return {"ok": True}


@router.get("/me")
async def me(user: dict = Depends(current_user)) -> dict:
    return {
        "handle": user["handle"],
        "telegram_username": user["telegram_username"],
        "upload_bot": settings.upload_bot_username,
    }
