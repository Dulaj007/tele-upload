import pytest

from app.security import issue_gate_token


@pytest.fixture
async def slug(add_user, add_file):
    await add_file(await add_user())
    return "abcdefghjk"


async def test_three_steps_lead_to_the_bot(browser, clock, slug):
    visitor = browser()
    state = (await visitor.get(f"/d/{slug}")).json()
    assert (state["name"], state["step"], state["total_steps"]) == ("holiday.zip", 1, 3)
    for step in (1, 2):
        clock(10)
        answer = await visitor.post(
            f"/d/{slug}/advance", json={"token": state["token"], "step": step}
        )
        state = answer.json()
        assert state["step"] == step + 1
    clock(10)
    answer = await visitor.post(f"/d/{slug}/unlock", json={"token": state["token"]})
    assert answer.json()["deep_link"].startswith("https://t.me/delivery_test_bot?start=")


async def test_nobody_goes_on_too_early(browser, clock, slug):
    visitor = browser()
    token = (await visitor.get(f"/d/{slug}")).json()["token"]
    clock(8)
    answer = await visitor.post(f"/d/{slug}/advance", json={"token": token, "step": 1})
    assert answer.status_code == 400
    assert "Wait" in answer.json()["detail"]


async def test_a_step_works_once(browser, clock, slug):
    visitor = browser()
    token = (await visitor.get(f"/d/{slug}")).json()["token"]
    clock(10)
    body = {"token": token, "step": 1}
    assert (await visitor.post(f"/d/{slug}/advance", json=body)).status_code == 200
    assert (await visitor.post(f"/d/{slug}/advance", json=body)).status_code == 400


async def test_tokens_cannot_be_edited_reused_elsewhere_or_skipped(browser, clock, slug, add_file):
    await add_file(1, "kjhgfedcba")
    visitor = browser()
    token = (await visitor.get(f"/d/{slug}")).json()["token"]
    clock(10)
    unlock = await visitor.post(f"/d/{slug}/unlock", json={"token": token})
    assert unlock.status_code == 400
    other = await visitor.post("/d/kjhgfedcba/advance", json={"token": token, "step": 1})
    assert other.status_code == 400
    for broken in (token[:-1] + "0x"[token.endswith("0")], "x.y", "", "…"):
        answer = await visitor.post(f"/d/{slug}/advance", json={"token": broken, "step": 1})
        assert answer.status_code == 400
    unknown, _ = issue_gate_token(slug, 1)  # signed, but never handed out
    clock(10)
    answer = await visitor.post(f"/d/{slug}/advance", json={"token": unknown, "step": 1})
    assert answer.status_code == 400


async def test_unknown_and_removed_files(browser, db, slug):
    assert (await browser().get("/d/nothing123")).status_code == 404
    await db.execute("UPDATE files SET deleted_at = now()")
    assert (await browser().get(f"/d/{slug}")).status_code == 404
