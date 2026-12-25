import pytest


@pytest.fixture
async def anna(browser, db, add_user, add_file):
    from app.security import hash_token

    owner = await add_user()
    await add_file(owner, file_unique_id="u1")
    await db.execute(
        """INSERT INTO sessions (token, user_id, expires_at)
           VALUES ($1, $2, now() + interval '1 day')""",
        hash_token("cookie"),
        owner,
    )
    client = browser()
    client.cookies.set("sluice_session", "cookie")
    return client


async def test_a_deleted_file_can_be_brought_back(browser, db, anna):
    assert (await anna.delete("/files/abcdefghjk")).status_code == 200
    assert (await browser().get("/d/abcdefghjk")).status_code == 404
    assert (await anna.delete("/files/abcdefghjk")).status_code == 404
    assert (await anna.post("/files/abcdefghjk/restore")).status_code == 200
    assert (await browser().get("/d/abcdefghjk")).status_code == 200


async def test_not_after_it_left_the_channel_or_came_again(db, anna, add_file):
    await anna.delete("/files/abcdefghjk")
    await add_file(1, "kjhgfedcba", file_unique_id="u1")
    answer = await anna.post("/files/abcdefghjk/restore")
    assert (answer.status_code, "again" in answer.json()["detail"]) == (409, True)
    await db.execute("DELETE FROM files WHERE slug = 'kjhgfedcba'")
    await db.execute("UPDATE files SET purged_at = now()")
    assert (await anna.post("/files/abcdefghjk/restore")).status_code == 409


async def test_only_the_own_files(browser, db, anna, add_user, add_file):
    await add_file(await add_user("ben", 2000), "kjhgfedcba")
    assert (await anna.delete("/files/kjhgfedcba")).status_code == 404
    assert (await browser().delete("/files/abcdefghjk")).status_code == 401
