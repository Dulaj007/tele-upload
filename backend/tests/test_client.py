import pytest
from pydantic import ValidationError
from starlette.requests import Request

from app.client import client_address, client_key
from app.config import Settings, settings


def request(peer: str, passed_on: str = "") -> Request:
    headers = [(b"x-forwarded-for", passed_on.encode())] if passed_on else []
    return Request({"type": "http", "client": (peer, 1), "headers": headers})


def test_the_header_is_ignored_unless_a_known_proxy_sends_it():
    assert str(client_address(request("203.0.113.9", "198.51.100.1"))) == "203.0.113.9"


@pytest.mark.parametrize(
    ("passed_on", "address"),
    [
        ("198.51.100.1", "198.51.100.1"),
        ("1.2.3.4, 198.51.100.1", "198.51.100.1"),  # the first one was made up
        ("1.2.3.4, 198.51.100.1, 10.0.0.7", "198.51.100.1"),  # two proxies
        ("rubbish", "10.0.0.5"),
        ("", "10.0.0.5"),
    ],
)
def test_behind_a_proxy(monkeypatch, passed_on, address):
    monkeypatch.setattr(settings, "trusted_proxies", "10.0.0.0/8, ::1")
    assert str(client_address(request("10.0.0.5", passed_on))) == address


def test_an_ipv6_network_is_one_visitor():
    one, two = request("2001:db8:1:2::1"), request("2001:db8:1:2:ffff::9")
    assert client_key(one) == client_key(two) == "2001:db8:1:2::/64"
    assert client_key(request("::ffff:203.0.113.4")) == "203.0.113.4"


async def test_visitors_behind_a_proxy_do_not_share_a_limit(browser, monkeypatch):
    monkeypatch.setattr(settings, "trusted_proxies", "10.0.0.5")
    contact = {"name": "A", "email": "a@example.com", "message": "Hello"}
    for n in range(8):
        tab = browser("10.0.0.5", **{"x-forwarded-for": f"198.51.100.{n}"})
        assert (await tab.post("/public/contact", json=contact)).status_code == 200


@pytest.mark.parametrize("secret", ["", "change-me-to-32-random-bytes"])
def test_a_weak_secret_is_refused(secret):
    with pytest.raises(ValidationError, match="32 characters") as refused:
        Settings(secret_key=secret)
    assert "change-me" not in str(refused.value)


def test_a_typing_error_in_the_proxies_is_refused():
    with pytest.raises(ValidationError):
        Settings(secret_key="x" * 32, trusted_proxies="10.0.0.0/8, nonsense")
