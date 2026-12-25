import asyncio

import pytest

from app.security import hash_code, hash_password, hash_token


@pytest.fixture
async def start(browser, db):
    """start(...) is a signup that has been opened in Telegram; the code is 123456."""

    async def begin(username="anna", telegram_id=1000, ip="203.0.113.1", state="linked"):
        tab = browser(ip)
        nonce = (await tab.post("/auth/signup/start")).json()["nonce"]
        await db.execute(
            """UPDATE signup_sessions SET telegram_id = $2, tg_username = $3, code_hash = $4,
                      state = $5 WHERE nonce = $1""",
            nonce,
            telegram_id,
            username,
            hash_code("123456"),
            state,
        )
        return tab, f"/auth/signup/{nonce}"

    return begin


async def test_signup(start):
    tab, url = await start()
    assert (await tab.get(url)).json() == {"state": "linked", "handle": "anna"}
    assert (await tab.post(f"{url}/code", json={"code": "123456"})).json()["state"] == "verified"
    short = await tab.post(f"{url}/password", json={"password": "123456789"})
    assert short.status_code == 422
    done = await tab.post(f"{url}/password", json={"password": "correct horse"})
    assert done.json() == {"handle": "anna"}
    assert (await tab.get("/files")).status_code == 200
    again = await tab.post(f"{url}/password", json={"password": "correct horse"})
    assert again.status_code == 400


async def test_the_code_can_be_guessed_five_times(start, db):
    tab, url = await start()
    answers = [await tab.post(f"{url}/code", json={"code": f"{n:06d}"}) for n in range(6)]
    assert [a.status_code for a in answers] == [400, 400, 400, 400, 429, 429]
    assert answers[3].json()["detail"] == "Wrong code. 1 attempt left."
    assert (await tab.post(f"{url}/code", json={"code": "123456"})).status_code == 429


async def test_guesses_at_the_same_time_count_too(start):
    tab, url = await start()
    codes = [f"{n:06d}" for n in range(20)]
    answers = await asyncio.gather(*(tab.post(f"{url}/code", json={"code": c}) for c in codes))
    assert sum(a.status_code == 400 for a in answers) == 4
    assert (await tab.post(f"{url}/code", json={"code": "123456"})).status_code == 429


@pytest.mark.parametrize(
    ("username", "handle"),
    [("anna", "u1001"), ("ANNA", "u1001"), (None, "u1001"), ("a-b", "u1001"), ("ben", "ben")],
)
async def test_a_name_that_is_taken_is_not_given_twice(start, add_user, username, handle):
    await add_user("Anna")
    tab, url = await start(username, 1001, state="verified")
    assert (await tab.get(url)).json()["handle"] == handle
    done = await tab.post(f"{url}/password", json={"password": "correct horse"})
    assert done.json() == {"handle": handle}


async def test_one_telegram_account_gets_one_login(start, add_user):
    await add_user("other", 1000)
    tab, url = await start("anna", 1000, state="verified")
    done = await tab.post(f"{url}/password", json={"password": "correct horse"})
    assert done.status_code == 409


# ---- login


@pytest.fixture
async def anna(add_user):
    return await add_user(password_hash=await hash_password("correct horse"))


RIGHT = {"handle": "Anna", "password": "correct horse"}
WRONG = {"handle": "anna", "password": "wrong horse"}


async def test_login_and_logout(browser, anna, db):
    tab = browser()
    assert (await tab.post("/auth/login", json=RIGHT)).json() == {"handle": "anna"}
    stored = await db.fetchval("SELECT token FROM sessions")
    assert stored == hash_token(tab.cookies["sluice_session"])
    assert (await tab.get("/files/me")).status_code == 200
    await tab.post("/auth/logout")
    assert (await tab.get("/files/me")).status_code == 401


async def test_only_wrong_passwords_are_limited(browser, anna):
    for _ in range(8):
        assert (await browser().post("/auth/login", json=RIGHT)).status_code == 200
    codes = [(await browser().post("/auth/login", json=WRONG)).status_code for _ in range(7)]
    assert codes == [401] * 5 + [429] * 2


async def test_a_stranger_cannot_lock_somebody_out(browser, anna):
    for _ in range(10):
        await browser("198.51.100.7").post("/auth/login", json=WRONG)
    assert (await browser().post("/auth/login", json=RIGHT)).status_code == 200


async def test_suspension_ends_the_session(browser, anna, db):
    tab = browser()
    await tab.post("/auth/login", json=RIGHT)
    await db.execute("UPDATE users SET status = 'suspended'")
    assert (await tab.get("/files/me")).status_code == 401
    assert (await tab.post("/auth/login", json=RIGHT)).status_code == 403


# ---- password


async def test_a_new_password_signs_out_everybody_else(browser, anna):
    here, elsewhere = browser(), browser()
    for tab in (here, elsewhere):
        await tab.post("/auth/login", json=RIGHT)
    refused = await here.post("/auth/password", json={"current": "no", "password": "new horse 1"})
    assert refused.status_code == 400
    body = {"current": "correct horse", "password": "new horse 1"}
    assert (await here.post("/auth/password", json=body)).status_code == 200
    assert (await here.get("/files/me")).status_code == 200
    assert (await elsewhere.get("/files/me")).status_code == 401
    assert (await browser().post("/auth/login", json=RIGHT)).status_code == 401


async def test_a_password_link_works_once(browser, anna, db):
    await db.execute(
        "INSERT INTO password_links VALUES ($1, $2, now() + interval '5 minutes')",
        hash_token("link"),
        anna,
    )
    tab = browser()
    assert (await tab.get("/auth/reset/link")).json() == {"handle": "anna"}
    body = {"password": "a new horse"}
    assert (await tab.post("/auth/reset/link", json=body)).status_code == 200
    assert (await tab.get("/files/me")).status_code == 200
    assert (await browser().post("/auth/reset/link", json=body)).status_code == 404
