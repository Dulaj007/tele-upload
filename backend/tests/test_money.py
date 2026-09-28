"""What counts, what it is worth, and the way of the money to the user."""

import asyncio
from decimal import Decimal

import pytest

from app.admin_bootstrap import set_admin_password
from app.earnings_engine import record_download_event
from app.security import hash_token


@pytest.fixture
async def anna(browser, db, add_user, add_file):
    """The browser of a signed-in uploader with one file."""
    owner = await add_user("anna", 1000)
    await add_file(owner)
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


@pytest.fixture
def deliver(db):
    async def record(telegram_id=2000, country="US", visitor="v", is_bot=False) -> str | None:
        async with db.acquire() as conn, conn.transaction():
            await conn.execute("UPDATE files SET download_count = download_count + 1 WHERE id = 1")
            await record_download_event(
                conn,
                file_id=1,
                owner_id=1,
                delivery_token=None,
                telegram_id=telegram_id,
                origin_ip=None,
                country_code=country,
                visitor_id=visitor,
                is_bot=is_bot,
            )
        row = await db.fetchrow("SELECT * FROM download_events ORDER BY id DESC LIMIT 1")
        assert row["payable"] == (row["reason"] is None) == (row["amount_usd"] > 0)
        return row["reason"]

    return record


@pytest.fixture
def earn(db):
    """earn(25) puts money into the balance of the first user."""

    async def add(amount, people: int = 1) -> None:
        for n in range(people):
            await db.execute(
                """INSERT INTO download_events (file_id, owner_id, telegram_id, payable, amount_usd, available_at)
                   VALUES (1, 1, $1, true, $2, now() - interval '1 minute')""",
                5000 + n,
                Decimal(amount) / people,
            )

    return add


async def test_which_downloads_count(db, anna, deliver):
    assert await deliver(telegram_id=1000) == "own"
    assert await deliver(is_bot=True) == "bot"
    assert await deliver() is None
    assert await deliver(visitor="another browser") == "repeat"
    assert await deliver(telegram_id=2001) == "repeat"  # another account, same browser
    assert await deliver(telegram_id=2002, visitor=None) is None
    assert await deliver(telegram_id=2003, visitor=None) is None
    await db.execute("UPDATE download_events SET created_at = now() - interval '25 hours'")
    assert await deliver() is None


async def test_the_same_moment_counts_once(anna, deliver, db):
    await asyncio.gather(*(deliver() for _ in range(6)))
    assert await db.fetchval("SELECT count(*) FROM download_events WHERE payable") == 1


async def test_rates_by_country(db, anna, admin, deliver):
    assert (await admin.put("/admin/rates/LK", json={"cpm_usd": "1.2345"})).status_code == 200
    await deliver(2001, "LK", "a")
    await deliver(2002, "ZZ", "b")
    await deliver(2003, None, "c")
    amounts = [r["amount_usd"] for r in await db.fetch("SELECT * FROM download_events ORDER BY id")]
    assert amounts == [Decimal("0.001234"), Decimal("0.000500"), Decimal("0.000500")]

    assert (await admin.delete("/admin/rates/*")).status_code == 400
    assert (await admin.delete("/admin/rates/LK")).status_code == 200
    assert (await admin.delete("/admin/rates/LK")).status_code == 404
    for code, value in (("LK", "-1"), ("lk", "1"), ("LKA", "1"), ("LK", "a lot")):
        assert (await admin.put(f"/admin/rates/{code}", json={"cpm_usd": value})).status_code == 422
    await db.execute(
        "INSERT INTO country_rates (country_code, cpm_usd) VALUES ('LK', 0.15) ON CONFLICT DO NOTHING"
    )


async def test_new_downloads_are_held_back(anna, deliver):
    await deliver()
    summary = (await anna.get("/earnings/summary")).json()
    assert (summary["available_usd"], summary["held_usd"]) == ("0", "0.002200")


async def test_the_way_of_a_payout(anna, admin, earn, db):
    assert (await anna.post("/earnings/payouts")).json()["detail"] == "Add a payment method first."
    added = await anna.post(
        "/earnings/payment-methods", json={"method_type_id": 1, "account_identifier": " wallet "}
    )
    assert added.json()["account_identifier"] == "wallet"
    await earn(19)
    assert "at least $20.00" in (await anna.post("/earnings/payouts")).json()["detail"]
    await earn(6, people=3)
    answers = await asyncio.gather(*(anna.post("/earnings/payouts") for _ in range(4)))
    assert sorted(a.status_code for a in answers) == [200, 400, 400, 400]

    summary = (await anna.get("/earnings/summary")).json()
    assert (Decimal(summary["available_usd"]), Decimal(summary["requested_usd"])) == (0, 25)

    queue = (await admin.get("/admin/payouts")).json()
    assert (queue["total"], queue["rows"][0]["downloads"], queue["rows"][0]["people"]) == (1, 4, 3)
    assert (await admin.post("/admin/payouts/1/paid", json={"reference": " "})).status_code == 422
    assert (await admin.post("/admin/payouts/1/paid", json={"reference": "tx1"})).status_code == 200
    assert (await admin.post("/admin/payouts/1/paid", json={"reference": "tx2"})).status_code == 404
    assert (await admin.post("/admin/payouts/1/reject", json={"note": "no"})).status_code == 404

    payout = (await anna.get("/earnings/payouts")).json()[0]
    assert (payout["status"], payout["reference"]) == ("paid", "tx1")
    assert Decimal((await anna.get("/earnings/summary")).json()["paid_usd"]) == 25
    log = (await admin.get("/admin/log")).json()["rows"][0]
    assert (log["admin"], log["action"], log["target"]) == ("root", "payout paid", "#1, $25.00")


@pytest.mark.parametrize(("void", "left"), [(False, 25), (True, 0)])
async def test_a_rejected_payout_gives_the_money_back(anna, admin, earn, void, left):
    await earn(25)
    await anna.post(
        "/earnings/payment-methods", json={"method_type_id": 1, "account_identifier": "typo"}
    )
    await anna.post("/earnings/payouts")
    body = {"note": "This is not an address", "void": void}
    assert (await admin.post("/admin/payouts/1/reject", json=body)).status_code == 200
    assert (await anna.get("/earnings/payouts")).json()[0]["note"] == "This is not an address"
    summary = (await anna.get("/earnings/summary")).json()
    assert Decimal(summary["available_usd"]) == left
    assert (await anna.post("/earnings/payouts")).status_code == (400 if void else 200)


async def test_fees_never_eat_a_payout(anna, admin, earn, db):
    body = {"name": "Bank", "fee_flat_usd": "10", "fee_percent": "60", "min_payout_usd": "20"}
    assert (await admin.post("/admin/payout-methods", json=body)).status_code == 400
    for wrong in (
        {"fee_flat_usd": "-1"},
        {"fee_percent": "100"},
        {"min_payout_usd": "1e9"},
        {"name": " "},
    ):
        answer = await admin.post("/admin/payout-methods", json={"name": "Bank", **wrong})
        assert answer.status_code == 422
    good = {"name": "Bank", "fee_flat_usd": "1", "fee_percent": "2.5", "min_payout_usd": "5"}
    bank = (await admin.post("/admin/payout-methods", json=good)).json()
    try:
        assert (await admin.post("/admin/payout-methods", json={"name": "bank"})).status_code == 409
        await anna.post(
            "/earnings/payment-methods",
            json={"method_type_id": bank["id"], "account_identifier": "LK12 3456"},
        )
        await earn(10)
        payout = (await anna.post("/earnings/payouts")).json()
        assert (Decimal(payout["fee_usd"]), Decimal(payout["amount_net_usd"])) == (
            Decimal("1.25"),
            Decimal("8.75"),
        )
        await admin.put(f"/admin/payout-methods/{bank['id']}", json={**good, "is_active": False})
        await earn(10)
        assert "not offered any more" in (await anna.post("/earnings/payouts")).json()["detail"]
    finally:
        await db.execute("DELETE FROM payment_methods")
        await db.execute("DELETE FROM payout_method_types WHERE name = 'Bank'")


async def test_there_is_always_one_default_payment_method(anna, db):
    body = {"method_type_id": 1, "account_identifier": "wallet"}
    answers = await asyncio.gather(
        *(anna.post("/earnings/payment-methods", json=body) for _ in range(12))
    )
    assert sorted(a.status_code for a in answers) == [200] * 10 + [400] * 2
    for left in range(9, -1, -1):
        default = await db.fetchval("SELECT id FROM payment_methods WHERE is_default")
        assert (await anna.delete(f"/earnings/payment-methods/{default}")).status_code == 200
        methods = (await anna.get("/earnings/payment-methods")).json()
        assert [len(methods), sum(m["is_default"] for m in methods)] == [left, min(left, 1)]


async def test_history_and_days(anna, deliver):
    await deliver()
    await deliver()
    history = (await anna.get("/earnings/history?limit=1")).json()
    assert (history["total"], history["rows"][0]["reason"]) == (2, "repeat")
    assert (await anna.get("/earnings/history?offset=-1")).status_code == 422
    days = (await anna.get("/earnings/days")).json()
    assert (len(days), days[-1]["downloads"], days[0]["downloads"]) == (30, 2, 0)


async def test_search_takes_signs_literally(admin, add_user):
    await add_user("anna_b", 1)
    await add_user("annab", 2)
    found = (await admin.get("/admin/users", params={"q": "anna_"})).json()
    assert [row["handle"] for row in found["rows"]] == ["anna_b"]


async def test_users_do_not_get_into_the_admin_part(browser, anna):
    for client in (browser(), anna):
        assert (await client.get("/admin/payouts")).status_code == 401
        assert (await client.put("/admin/rates/US", json={"cpm_usd": "9"})).status_code == 401
