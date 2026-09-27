"""Both bots, talking to a Telegram made for the tests."""

import asyncio

import pytest

from app.bots import delivery_bot, upload_bot
from app.config import settings
from app.workers import janitor

from .telegram import Line, Person, Telegram

CHANNEL = settings.storage_channel_id


@pytest.fixture
def telegram():
    return Telegram()


@pytest.fixture
async def uploads(telegram, db):
    async with upload_bot.build(Line(telegram)) as app:
        yield app


@pytest.fixture
async def deliveries(telegram, db):
    async with delivery_bot.build(Line(telegram)) as app:
        yield app


@pytest.fixture
async def anna(telegram, uploads, add_user):
    await add_user("anna", 1000)
    return Person(telegram, uploads, 1000)


@pytest.fixture
def ticket(db, telegram, add_user, add_file):
    """ticket() is the payload of the link at the end of the gate, for a file that exists."""

    async def make(token: str = "ticket", **file) -> str:
        if not await db.fetchval("SELECT 1 FROM files"):
            owner = await add_user("owner", 999)
            telegram.messages[CHANNEL, 55] = {"document": {"file_name": "holiday.zip"}}
            await add_file(owner, **file)
        await db.execute(
            """INSERT INTO delivery_tokens (token, file_id, expires_at, country_code)
               VALUES ($1, 1, now() + interval '5 minutes', 'LK')""",
            token,
        )
        return token

    return make


@pytest.fixture
async def ben(telegram, deliveries, db):
    await db.execute("INSERT INTO recipients (telegram_id) VALUES (2000)")
    return Person(telegram, deliveries, 2000)


# --- uploads -----------------------------------------------------------------


async def test_the_way_to_the_first_upload(telegram, uploads, db, monkeypatch):
    monkeypatch.setattr(settings, "required_group_id", "@group")
    monkeypatch.setattr(settings, "required_group_url", "https://t.me/group")
    await db.execute(
        """INSERT INTO signup_sessions (nonce, expires_at)
           VALUES ('n1', now() + interval '5 minutes')"""
    )
    new = Person(telegram, uploads, 1000, "Anna")
    await new.says("/start")
    assert "Create your login first" in new.last
    await new.says("/start n1")
    assert "Verification code" in new.last and "<b>Anna</b>" in new.last

    await db.execute(
        "INSERT INTO users (handle, telegram_id, password_hash) VALUES ('anna', 1000, '-')"
    )
    await new.says("/start")
    assert "/terms" in new.last
    await new.presses("I agree")
    assert "join the Tele Upload group" in new.last
    await new.presses("I joined, check")
    assert "not in the group yet" in new.last
    telegram.members.add(1000)
    await new.presses("I joined, check")
    assert "Signed in as anna" in new.last
    await new.presses("Upload files")
    assert "Send your files now" in new.last


async def test_an_upload_is_copied_and_answered_with_its_link(telegram, anna, db):
    await anna.sends()
    assert "/upload first" in anna.last
    await anna.says("/upload")
    await anna.sends("My holiday?.zip")
    file = await db.fetchrow("SELECT * FROM files")
    assert file["original_name"] == "My holiday?.zip"
    assert telegram.messages[CHANNEL, file["channel_message_id"]]["caption"] == (
        "anna__0001__My holiday_.zip"
    )
    assert f"http://site.test/d/{file['slug']}" in anna.last and "2.0 KB" in anna.last


async def test_the_same_file_twice_is_stored_once(telegram, anna, db):
    await anna.says("/upload")
    await anna.sends(unique="same")
    await anna.sends(unique="same")
    assert "already stored" in anna.last
    await asyncio.gather(*(anna.sends(unique="other") for _ in range(4)))
    assert await db.fetchval("SELECT count(*) FROM files") == 2
    assert len([key for key in telegram.messages if key[0] == CHANNEL]) == 2


async def test_a_deleted_file_can_be_uploaded_again(anna, db):
    await anna.says("/upload")
    await anna.sends()
    await db.execute("UPDATE files SET deleted_at = now()")
    await anna.sends()
    assert "is stored" in anna.last
    assert await db.fetchval("SELECT count(*) FROM files WHERE deleted_at IS NULL") == 1


async def test_files_that_waited_for_the_bot_still_count(anna, db):
    await anna.says("/upload")
    await db.execute("UPDATE bot_states SET expires_at = now() - interval '1 minute'")
    await anna.sends(ago=300)
    assert "is stored" in anna.last
    await db.execute("UPDATE bot_states SET expires_at = now() - interval '1 minute'")
    await anna.sends(unique="late")
    assert "/upload first" in anna.last


async def test_a_suspended_account_cannot_upload(anna, db):
    await anna.says("/upload")
    await db.execute("UPDATE users SET status = 'suspended'")
    await anna.sends()
    assert "suspended" in anna.last
    assert not await db.fetchval("SELECT count(*) FROM files")


async def test_a_failed_copy_is_reported(telegram, anna, db):
    await anna.says("/upload")
    telegram.failures["copyMessage"] = (400, "Bad Request: chat not found")
    await anna.sends()
    assert "send it again" in anna.last
    assert not await db.fetchval("SELECT count(*) FROM files")


async def test_buttons_with_the_link(telegram, anna, monkeypatch):
    monkeypatch.setattr(settings, "site_url", "https://files.example")
    await anna.says("/upload")
    await anna.sends()
    first, second = telegram.buttons(telegram.inbox(anna.id)[-1])
    assert first["copy_text"]["text"] == second["url"]
    # Telegram refuses the whole message if a button leads to localhost
    monkeypatch.setattr(settings, "site_url", "http://localhost:3000")
    await anna.says("/start")
    assert [b["text"] for b in telegram.buttons(telegram.inbox(anna.id)[-1])] == [
        "Upload files",
        "My latest files",
    ]


async def test_the_bot_says_so_when_something_breaks(anna, monkeypatch):
    async def broken():
        raise RuntimeError("no database")

    monkeypatch.setattr(upload_bot, "pool", broken)
    await anna.says("/files")
    assert "Something went wrong" in anna.last


# --- deliveries --------------------------------------------------------------


async def test_a_new_person_agrees_once_and_gets_the_file(telegram, deliveries, db, ticket):
    new = Person(telegram, deliveries, 3000)
    await new.says(f"/start {await ticket()}")
    assert "First time here" in new.last
    await new.presses("I agree, send the file")
    assert new.last.startswith("holiday.zip")
    assert await db.fetchval("SELECT download_count FROM files") == 1
    event = await db.fetchrow("SELECT * FROM download_events")
    assert (event["telegram_id"], event["country_code"]) == (3000, "LK")

    await new.says(f"/start {await ticket('second')}")
    assert new.last.startswith("holiday.zip")


async def test_agreeing_works_after_a_restart_of_the_bot(telegram, db, ticket):
    token = await ticket()
    async with delivery_bot.build(Line(telegram)) as app:
        await Person(telegram, app, 3000).says(f"/start {token}")
    async with delivery_bot.build(Line(telegram)) as app:
        again = Person(telegram, app, 3000)
        await again.presses("I agree, send the file")
        assert again.last.startswith("holiday.zip")


async def test_a_link_works_once(ben, db, ticket):
    token = await ticket()
    await asyncio.gather(*(ben.says(f"/start {token}") for _ in range(5)))
    assert await db.fetchval("SELECT count(*) FROM download_events") == 1
    await ben.says(f"/start {token}")
    assert "already used" in ben.last


async def test_a_failed_delivery_does_not_use_up_the_link(telegram, ben, db, ticket):
    token = await ticket()
    telegram.failures["copyMessage"] = (500, "Internal Server Error")
    await ben.says(f"/start {token}")
    assert "still good" in ben.last
    assert not await db.fetchval("SELECT count(*) FROM download_events")
    telegram.failures.clear()
    await ben.presses("Try again")
    assert ben.last.startswith("holiday.zip")


async def test_somebody_who_blocked_the_bot_keeps_the_link(telegram, ben, db, ticket):
    token = await ticket()
    telegram.failures["copyMessage"] = (403, "Forbidden: bot was blocked by the user")
    await ben.says(f"/start {token}")
    telegram.failures.clear()
    await ben.says(f"/start {token}")
    assert ben.last.startswith("holiday.zip")


async def test_a_file_that_is_gone_from_the_channel(browser, telegram, ben, db, ticket):
    token = await ticket()
    del telegram.messages[CHANNEL, 55]
    await ben.says(f"/start {token}")
    assert "no longer exists" in ben.last
    assert (await browser().get("/d/abcdefghjk")).status_code == 404


@pytest.mark.parametrize(
    ("change", "answer"),
    [
        ("UPDATE delivery_tokens SET expires_at = now() - interval '1 minute'", "expired"),
        ("UPDATE files SET deleted_at = now()", "was removed"),
        ("UPDATE users SET status = 'suspended'", "was removed"),
        ("DELETE FROM delivery_tokens", "not valid"),
    ],
)
async def test_the_answer_says_what_is_wrong(ben, db, ticket, change, answer):
    token = await ticket()
    await db.execute(change)
    await ben.says(f"/start {token}")
    assert answer in ben.last
    assert not await db.fetchval("SELECT count(*) FROM download_events")


# --- janitor -----------------------------------------------------------------


async def test_delivered_files_disappear_from_the_chat(telegram, ben, deliveries, db, ticket):
    await ben.says(f"/start {await ticket()}")
    await janitor.sweep_deletions(deliveries.bot)
    assert telegram.inbox(ben.id)
    await db.execute("UPDATE scheduled_deletions SET delete_at = now()")
    telegram.failures["deleteMessage"] = (500, "Internal Server Error")
    await janitor.sweep_deletions(deliveries.bot)
    telegram.failures.clear()
    await janitor.sweep_deletions(deliveries.bot)
    assert not telegram.inbox(ben.id)


async def test_deleted_files_leave_the_channel_after_some_days(telegram, uploads, anna, db):
    await anna.says("/upload")
    await anna.sends()
    file = await db.fetchrow("SELECT * FROM files")
    await db.execute("UPDATE files SET deleted_at = now(), purge_at = now() + interval '1 day'")
    assert await janitor.purge_files(uploads.bot) is None
    assert (CHANNEL, file["channel_message_id"]) in telegram.messages

    await db.execute("UPDATE files SET purge_at = now()")
    telegram.failures["deleteMessage"] = (400, "Bad Request: message can't be deleted")
    assert "can't be deleted" in (await janitor.purge_files(uploads.bot)).lower()
    telegram.failures.clear()
    await db.execute("UPDATE files SET purge_at = now()")
    assert await janitor.purge_files(uploads.bot) is None
    assert (CHANNEL, file["channel_message_id"]) not in telegram.messages
    assert await db.fetchval("SELECT purged_at IS NOT NULL FROM files")


async def test_addresses_are_forgotten(db, ben, ticket):
    await ben.says(f"/start {await ticket()}")
    await db.execute("UPDATE download_events SET origin_ip = '203.0.113.9'")
    await janitor.prune()
    assert await db.fetchval("SELECT origin_ip FROM download_events")
    await db.execute("UPDATE download_events SET created_at = now() - interval '31 days'")
    await janitor.prune()
    assert await db.fetchval("SELECT origin_ip FROM download_events") is None
