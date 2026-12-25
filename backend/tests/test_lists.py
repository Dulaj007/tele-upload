"""The lists in the dashboard and in the admin panel: pages, search, what they contain."""

import pytest

from app.admin_bootstrap import set_admin_password
from app.heartbeat import beat
from app.security import hash_token


@pytest.fixture
async def anna(browser, db, add_user, add_file):
    owner = await add_user("anna", 1000)
    for n in range(5):
        await add_file(
            owner,
            f"slug00000{n}",
            original_name=f"photo_{n}.jpg",
            size_bytes=n,
            download_count=9 - n,
        )
    await db.execute(
        """INSERT INTO sessions (token, user_id, expires_at)
           VALUES ($1, $2, now() + interval '1 day')""",
        hash_token("cookie"),
        owner,
    )
    client = browser()
    client.cookies.set("sluice_session", "cookie")
    return client


@pytest.fixture
async def admin(browser, db):
    await set_admin_password("root", "a long password")
    client = browser()
    await client.post("/admin/login", json={"username": "root", "password": "a long password"})
    return client


async def names(client, **query) -> list[str]:
    answer = (await client.get("/files", params=query)).json()
    return [row["name"] for row in answer["rows"]]


async def test_own_files(anna, db):
    page = (await anna.get("/files", params={"limit": 2, "offset": 2})).json()
    assert page["total"] == 5
    assert [row["name"] for row in page["rows"]] == ["photo_2.jpg", "photo_1.jpg"]
    assert page["rows"][0]["share_url"] == "http://site.test/d/slug000002"
    assert (await names(anna, sort="downloads"))[0] == "photo_0.jpg"
    assert (await names(anna, sort="size"))[0] == "photo_4.jpg"
    assert await names(anna, q="TO_3") == ["photo_3.jpg"]
    assert await names(anna, q="photo%") == []
    assert (await anna.get("/files", params={"sort": "name; --"})).status_code == 422


async def test_deleted_files_have_their_own_list(anna, db):
    await anna.delete("/files/slug000001")
    assert "photo_1.jpg" not in await names(anna)
    row = (await anna.get("/files", params={"deleted": True})).json()["rows"][0]
    assert (row["name"], row["kept_until"] is not None) == ("photo_1.jpg", True)
    await db.execute("UPDATE files SET purged_at = now() WHERE deleted_at IS NOT NULL")
    assert await names(anna, deleted=True) == []


async def test_what_a_file_earned(anna, db):
    await db.execute(
        """INSERT INTO download_events (file_id, owner_id, telegram_id, payable, amount_usd, available_at)
           VALUES (5, 1, 1, true, 0.5, now()), (5, 1, 2, true, 0.25, now()), (5, 1, 3, false, 0, now())"""
    )
    row = (await anna.get("/files")).json()["rows"][0]
    assert float(row["earned_usd"]) == 0.75


async def test_admins_find_files(anna, admin, add_user, add_file):
    await add_file(await add_user("ben", 2000), "bensbensbe", original_name="map.pdf")

    async def find(**query) -> list[str]:
        rows = (await admin.get("/admin/files", params=query)).json()["rows"]
        return [row["slug"] for row in rows]

    assert await find(q="https://files.example/d/bensbensbe") == ["bensbensbe"]
    assert await find(q="BEN") == ["bensbensbe"]
    assert len(await find(owner=1)) == 5
    assert await find(owner=2, q="photo") == []


async def test_messages_and_reports_move_from_open_to_done(anna, admin, browser):
    stranger = browser()
    contact = {"name": "Cleo", "email": "cleo@example.com", "message": "Hello"}
    await stranger.post("/public/contact", json=contact)
    await stranger.post("/public/files/slug000001/report", json={"reason": "Malware"})

    async def totals(path) -> list[int]:
        return [
            (await admin.get(f"/admin/{path}", params={"done": done})).json()["total"]
            for done in (False, True)
        ]

    assert await totals("contact-messages") == await totals("file-reports") == [1, 0]
    assert (await admin.post("/admin/contact-messages/1/resolve")).status_code == 200
    assert (
        await admin.post(
            "/admin/file-reports/1/resolve", json={"delete_file": True, "resolution": "It was"}
        )
    ).status_code == 200
    assert await totals("contact-messages") == await totals("file-reports") == [0, 1]
    report = (await admin.get("/admin/file-reports?done=true")).json()["rows"][0]
    assert (report["file_deleted"], report["resolution"]) == (True, "It was")


async def test_the_overview_knows_what_is_running(admin, db):
    await beat("upload bot")
    await beat("janitor", "Deleted files stay in the channel")
    await db.execute(
        "UPDATE heartbeats SET seen_at = now() - interval '1 hour' WHERE name = 'janitor'"
    )
    processes = (await admin.get("/admin/overview")).json()["processes"]
    assert [(p["name"], p["alive"]) for p in processes] == [
        ("upload bot", True),
        ("delivery bot", False),
        ("janitor", False),
    ]
    assert processes[1]["seen_at"] is None
    assert processes[2]["problem"].startswith("Deleted files")


async def test_a_user_seen_by_an_admin(anna, admin):
    user = (await admin.get("/admin/users/1")).json()
    assert (user["handle"], user["countries"]) == ("anna", [])
    assert (await admin.get("/admin/users/99")).status_code == 404
