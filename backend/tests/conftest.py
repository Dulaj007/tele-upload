"""Every test runs against a real Postgres. TEST_DATABASE_URL names a server on
which the tests may create a database of their own; it is removed afterwards."""

import os

SERVER = os.environ.get("TEST_DATABASE_URL", "postgresql://sluice:sluice@127.0.0.1:5432/postgres")
NAME = f"tele_upload_test_{os.getpid()}"

# Before anything from the app is imported, because it reads its settings then. Whatever
# somebody has in their own .env must not change a result.
os.environ.update(
    DATABASE_URL=f"{SERVER.rsplit('/', 1)[0]}/{NAME}",
    SECRET_KEY="only-for-the-tests-only-for-the-tests",
    SITE_URL="http://site.test",
    UPLOAD_BOT_USERNAME="upload_test_bot",
    DELIVERY_BOT_USERNAME="delivery_test_bot",
    UPLOAD_BOT_TOKEN="1:upload",
    DELIVERY_BOT_TOKEN="2:delivery",
    STORAGE_CHANNEL_ID="-1001234567890",
    GATE_STEPS="3",
    GATE_STEP_SECONDS="10",
    REQUIRED_GROUP_ID="",
    REQUIRED_GROUP_URL="",
    TELEGRAM_API_URL="",
    TRUSTED_PROXIES="",
    EARNINGS_HOLD_DAYS="3",
    EARNINGS_DEDUPE_HOURS="24",
    MIN_PAYOUT_USD="20",
    DELIVERED_MESSAGE_TTL_SECONDS="600",
    UPLOAD_WINDOW_SECONDS="600",
    DELETED_FILE_GRACE_DAYS="7",
    IP_RETENTION_DAYS="30",
    BOT_VELOCITY_LIMIT="20",
    ADMIN_USERNAME="",
    ADMIN_PASSWORD="",
    GEOIP_COUNTRY_DB_PATH="",
    GEOIP_ASN_DB_PATH="",
)

import asyncpg
import httpx
import pytest

from app.db import close, pool
from app.main import app
from app.migrate import migrate

KEEP = {"schema_migrations", "country_rates", "payout_method_types"}


@pytest.fixture(scope="session", autouse=True)
async def database():
    server = await asyncpg.connect(SERVER)
    await server.execute(f"CREATE DATABASE {NAME}")
    db = await pool()
    async with db.acquire() as conn:
        await migrate(conn)
    yield
    await close()
    await server.execute(f"DROP DATABASE {NAME}")
    await server.close()


@pytest.fixture(autouse=True)
async def db(database):
    """The connection pool, with every table that belongs to people empty."""
    db = await pool()
    tables = await db.fetch("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
    names = ", ".join(t["tablename"] for t in tables if t["tablename"] not in KEEP)
    await db.execute(f"TRUNCATE {names} RESTART IDENTITY CASCADE")
    return db


@pytest.fixture
def browser():
    """browser(ip) is a new visitor with cookies of their own."""

    def make(ip: str = "203.0.113.1", **headers: str) -> httpx.AsyncClient:
        transport = httpx.ASGITransport(app=app, client=(ip, 50000))
        agent = {"user-agent": "Mozilla/5.0 (X11; Linux x86_64) Firefox/140.0", **headers}
        return httpx.AsyncClient(transport=transport, base_url="http://site.test", headers=agent)

    return make


@pytest.fixture
def add_user(db):
    async def add(handle: str = "anna", telegram_id: int = 1000, **more) -> int:
        row = {
            "handle": handle,
            "telegram_id": telegram_id,
            "password_hash": "-",
            "status": "active",
            **more,
        }
        columns, marks = ", ".join(row), ", ".join(f"${i + 1}" for i in range(len(row)))
        return await db.fetchval(
            f"""INSERT INTO users ({columns}, tos_accepted_at, group_verified_at)
                VALUES ({marks}, now(), now()) RETURNING id""",
            *row.values(),
        )

    return add


@pytest.fixture
def add_file(db):
    async def add(owner_id: int, slug: str = "abcdefghjk", **more) -> int:
        row = {
            "owner_id": owner_id,
            "slug": slug,
            "channel_message_id": 55,
            "original_name": "holiday.zip",
            "stored_name": "anna__0001__holiday.zip",
            "size_bytes": 1000,
            **more,
        }
        columns, marks = ", ".join(row), ", ".join(f"${i + 1}" for i in range(len(row)))
        return await db.fetchval(
            f"INSERT INTO files ({columns}) VALUES ({marks}) RETURNING id", *row.values()
        )

    return add


@pytest.fixture
def clock(monkeypatch):
    """clock(seconds) lets time pass for the signed tokens of the gate."""
    import time

    real, passed = time.time, [0.0]
    monkeypatch.setattr(time, "time", lambda: real() + passed[0])

    def advance(seconds: float) -> None:
        passed[0] += seconds

    return advance
