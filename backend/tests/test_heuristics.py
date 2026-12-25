import pytest

from app.bot_heuristics import is_high_velocity, looks_like_bot_ua, looks_like_hosting_org


@pytest.mark.parametrize("agent", [None, "", "curl/8.5", "Googlebot/2.1", "python-requests/2.32"])
def test_scripts_are_recognised(agent):
    assert looks_like_bot_ua(agent)


def test_people_are_not():
    assert not looks_like_bot_ua("Mozilla/5.0 (Linux; Android 15) Chrome/140.0 Mobile Safari")
    assert not looks_like_hosting_org("Dialog Axiata PLC")
    assert not looks_like_hosting_org(None)
    assert looks_like_hosting_org("Hetzner Online GmbH")


async def test_velocity_counts_in_a_window(db):
    answers = [await is_high_velocity("k", limit=2, window=60) for _ in range(3)]
    assert answers == [False, False, True]
    await db.execute("UPDATE rate_limits SET expires_at = now()")
    assert not await is_high_velocity("k", limit=2, window=60)
