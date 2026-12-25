"""One file on its whole way, through a system that is really running: signup, upload,
the gate, the delivery, the money. Telegram is the imitation from backend/tests.

Needs GATE_STEP_SECONDS=1, EARNINGS_HOLD_DAYS=0 and an empty database.
"""

import os
import re
import time

import httpx

SITE = os.environ.get("SITE", "http://localhost:3000")
TELEGRAM = os.environ.get("TELEGRAM", "http://localhost:8081")
AGENT = {"user-agent": "Mozilla/5.0 (X11; Linux x86_64) Firefox/140.0"}
UPLOADER, RECIPIENT = 501, 502


def browser() -> httpx.Client:
    return httpx.Client(base_url=SITE, headers=AGENT, timeout=20)


def ok(answer: httpx.Response) -> dict:
    assert answer.status_code == 200, f"{answer.request.url}: {answer.status_code} {answer.text}"
    return answer.json()


def tell(bot: str, person: int, **message) -> None:
    body = {"bot": bot, "person": person, "username": f"person{person}", **message}
    ok(httpx.post(f"{TELEGRAM}/play", json=body))


def wait_for(what: str, look, seconds: int = 30):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if found := look():
            print("ok:", what)
            return found
        time.sleep(0.3)
    raise SystemExit(f"Waited {seconds} seconds in vain: {what}")


def heard(person: int, pattern: str):
    """Looks through everything the bots wrote to somebody."""

    def look():
        chat = ok(httpx.get(f"{TELEGRAM}/chat/{person}"))
        texts = [str(message) for message in chat]
        return next((m for t in reversed(texts) if (m := re.search(pattern, t))), None)

    return look


def main() -> None:
    uploader, stranger, admin = browser(), browser(), browser()

    # Signup, through both the website and the bot
    start = ok(uploader.post("/api/auth/signup/start"))
    tell("1", UPLOADER, text=f"/start {start['nonce']}")
    code = wait_for("the bot sent a code", heard(UPLOADER, r"<code>(\d{6})"))[1]
    signup = f"/api/auth/signup/{start['nonce']}"
    ok(uploader.post(f"{signup}/code", json={"code": code}))
    ok(uploader.post(f"{signup}/password", json={"password": "smoke smoke smoke"}))

    # Upload
    tell("1", UPLOADER, text="/upload")
    wait_for("the bot listens", heard(UPLOADER, "Ready"))
    tell(
        "1",
        UPLOADER,
        document={"file_id": "f", "file_unique_id": "u", "file_name": "map.pdf", "file_size": 2048},
    )
    slug = wait_for("the file has a link", heard(UPLOADER, r"/d/([\w-]{10})"))[1]
    assert ok(uploader.get("/api/files"))["rows"][0]["name"] == "map.pdf"

    # The page of the link, as a stranger and as a link preview sees it
    page = stranger.get(f"/d/{slug}")
    assert page.status_code == 200 and "map.pdf" in page.text and "noindex" in page.text
    assert stranger.get("/d/doesnotexi").status_code == 404
    previews = stranger.get("/login").text
    assert f"{SITE}/opengraph-image" in previews, "SITE_URL was not known during the build"
    assert "$2.20" in stranger.get("/").text, "The rates are missing on the home page"

    # The gate
    step = ok(stranger.get(f"/api/d/{slug}"))
    for number in (1, 2):
        time.sleep(1.1)
        body = {"token": step["token"], "step": number}
        step = ok(stranger.post(f"/api/d/{slug}/advance", json=body))
    early = stranger.post(f"/api/d/{slug}/unlock", json={"token": step["token"]})
    assert early.status_code == 400, "The last step did not have to wait"
    time.sleep(1.1)
    link = ok(stranger.post(f"/api/d/{slug}/unlock", json={"token": step["token"]}))["deep_link"]

    # The delivery
    tell("2", RECIPIENT, text=f"/start {link.split('start=')[1]}")
    wait_for("the delivery bot asks for consent", heard(RECIPIENT, "I agree"))
    tell("2", RECIPIENT, press="I agree, send the file")
    wait_for("the file was delivered", heard(RECIPIENT, "map.pdf"))
    summary = wait_for(
        "the download is in the balance",
        lambda: (s := ok(uploader.get("/api/earnings/summary")))["downloads_payable"] == 1 and s,
    )
    assert float(summary["available_usd"]) > 0

    # The admin panel: hidden, and it sees all programs running
    keeper = {
        "username": os.environ["ADMIN_USERNAME"],
        "password": os.environ["ADMIN_PASSWORD"],
    }
    assert admin.get("/console/guess").status_code == 404
    assert admin.get(f"/console/{os.environ['ADMIN_PATH_TOKEN']}").status_code == 200
    assert admin.get("/console/overview").status_code == 404
    ok(admin.post("/api/admin/login", json=keeper))
    assert admin.get("/console/overview").status_code == 200
    wait_for(
        "all programs show signs of life",
        lambda: all(p["alive"] for p in ok(admin.get("/api/admin/overview"))["processes"]),
    )

    # Nobody gets around a limit by making up where they come from
    message = {"name": "S", "email": "s@example.com", "message": "Hello"}
    answers = [
        stranger.post(
            "/api/public/contact", json=message, headers={"X-Forwarded-For": f"198.51.100.{n}"}
        ).status_code
        for n in range(6)
    ]
    assert answers == [200] * 5 + [429], answers
    print("ok: a made-up address does not help")


if __name__ == "__main__":
    main()
