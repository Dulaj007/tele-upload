"""FastAPI entrypoint. Serves the API only; Next.js is a separate process.

The browser reaches it as /api on the address of the website, so there is no CORS:
no other site has a reason to call it.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from . import admin_bootstrap, geoip
from .api import admin, admin_money, auth, download, earnings, files, public
from .db import close, pool
from .migrate import migrate


@asynccontextmanager
async def lifespan(app: FastAPI):
    db = await pool()
    async with db.acquire() as conn:
        await migrate(conn)
    await admin_bootstrap.ensure_admin_account()
    yield
    await geoip.close()
    await close()


app = FastAPI(title="Tele Upload API", version="1.0", lifespan=lifespan)

app.include_router(auth.router)
app.include_router(files.router)
app.include_router(download.router)
app.include_router(earnings.router)
app.include_router(public.router)
app.include_router(admin.router)
app.include_router(admin_money.router)


@app.get("/healthz")
async def healthz() -> dict:
    db = await pool()
    await db.fetchval("SELECT 1")
    return {"ok": True}
