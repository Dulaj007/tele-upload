"""The files of the signed-in user. Uploads happen in the bot, by design."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..config import settings
from ..db import pool
from ..library import delete_file, restore_file
from .auth import current_user

router = APIRouter(prefix="/files", tags=["files"])


class FileRow(BaseModel):
    slug: str
    name: str
    stored_name: str
    size_bytes: int
    kind: str
    download_count: int
    created_at: str
    share_url: str


class FileList(BaseModel):
    handle: str
    total: int
    files: list[FileRow]


@router.get("", response_model=FileList)
async def list_files(user: dict = Depends(current_user)) -> FileList:
    db = await pool()
    rows = await db.fetch(
        """SELECT slug, original_name, stored_name, size_bytes, kind,
                  download_count, created_at
           FROM files WHERE owner_id = $1 AND deleted_at IS NULL
           ORDER BY created_at DESC LIMIT 200""",
        user["id"],
    )
    return FileList(
        handle=user["handle"],
        total=len(rows),
        files=[
            FileRow(
                slug=r["slug"],
                name=r["original_name"],
                stored_name=r["stored_name"],
                size_bytes=r["size_bytes"],
                kind=r["kind"],
                download_count=r["download_count"],
                created_at=r["created_at"].isoformat(),
                share_url=f"{settings.site_url}/d/{r['slug']}",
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
