from app.migrate import MIGRATIONS, migrate


async def test_every_file_is_applied_once(db):
    async with db.acquire() as conn:
        assert await migrate(conn) == []
        names = {r["name"] for r in await conn.fetch("SELECT name FROM schema_migrations")}
    assert names == {file.name for file in MIGRATIONS.glob("*.sql")}


async def test_an_older_database_is_picked_up(db):
    """Before migrations, schema.sql was loaded by hand and nothing was noted."""
    async with db.acquire() as conn:
        await conn.execute("DELETE FROM schema_migrations WHERE name LIKE '0001%'")
        assert await migrate(conn) == ["0001_initial.sql"]
