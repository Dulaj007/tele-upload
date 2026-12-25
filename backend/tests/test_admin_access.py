import pytest

from app.admin_bootstrap import ensure_admin_account, set_admin_password
from app.config import settings

RIGHT = {"username": "Root", "password": "a long password"}


@pytest.fixture
async def admin(db):
    await set_admin_password("root", "a long password")


async def test_strangers_do_not_lock_the_operator_out(browser, admin):
    wrong = {"username": "root", "password": "no"}
    codes = [
        (await browser("198.51.100.7").post("/admin/login", json=wrong)).status_code
        for _ in range(6)
    ]
    assert codes == [401] * 5 + [429]
    tab = browser()
    assert (await tab.post("/admin/login", json=RIGHT)).status_code == 200
    assert (await tab.get("/admin/me")).json() == {"username": "root"}


async def test_changing_the_password(browser, admin):
    here, elsewhere = browser(), browser()
    for tab in (here, elsewhere):
        await tab.post("/admin/login", json=RIGHT)
    body = {"current": "a long password", "password": "another password"}
    assert (await here.post("/admin/password", json=body)).status_code == 200
    assert (await here.get("/admin/me")).status_code == 200
    assert (await elsewhere.get("/admin/me")).status_code == 401


async def test_the_first_account_comes_from_the_settings(db, monkeypatch):
    monkeypatch.setattr(settings, "admin_username", "root")
    monkeypatch.setattr(settings, "admin_password", "short")
    with pytest.raises(RuntimeError, match="12 characters"):
        await ensure_admin_account()
    monkeypatch.setattr(settings, "admin_password", "a long password")
    await ensure_admin_account()
    first = await db.fetchval("SELECT password_hash FROM admins")
    monkeypatch.setattr(settings, "admin_password", "something else entirely")
    await ensure_admin_account()
    assert await db.fetchval("SELECT password_hash FROM admins") == first


async def test_users_are_no_admins(browser, admin):
    for path in ("me", "overview", "users", "files", "file-reports", "payout-methods"):
        assert (await browser().get(f"/admin/{path}")).status_code == 401
