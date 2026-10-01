from app.config import settings


async def test_the_numbers_on_the_public_pages(browser):
    facts = (await browser().get("/public/facts")).json()
    assert facts["rates"][0] == {"country_code": "US", "cpm_usd": "2.2000"}
    assert "*" not in [rate["country_code"] for rate in facts["rates"]]
    assert facts["other_countries_usd"] == "0.5000"
    assert facts["min_payout_usd"] == "20.0000"
    assert facts["payout_methods"] == ["Bitcoin", "USDT (TRC20)"]
    assert (facts["gate_steps"], facts["gate_step_seconds"]) == (3, 10)
    assert facts["delete_after_minutes"] == settings.delivered_message_ttl_seconds // 60


async def test_facts_without_any_way_to_be_paid(browser, db):
    await db.execute("UPDATE payout_method_types SET is_active = false")
    try:
        facts = (await browser().get("/public/facts")).json()
    finally:
        await db.execute("UPDATE payout_method_types SET is_active = true")
    assert facts["min_payout_usd"] is None
    assert facts["payout_methods"] == []


async def test_what_a_link_tells_before_the_gate(browser, add_user, add_file, db):
    await add_file(await add_user())
    file = (await browser().get("/public/files/abcdefghjk")).json()
    assert file["name"] == "holiday.zip"
    assert file["owner"] == "anna"
    assert set(file) == {"slug", "name", "size_bytes", "kind", "owner"}
    await db.execute("UPDATE files SET deleted_at = now()")
    assert (await browser().get("/public/files/abcdefghjk")).status_code == 404
    assert (await browser().get("/public/files/nothing")).status_code == 404


async def test_other_sites_get_no_permission(browser):
    answer = await browser().get("/public/facts", headers={"Origin": "https://elsewhere.test"})
    assert "access-control-allow-origin" not in answer.headers
