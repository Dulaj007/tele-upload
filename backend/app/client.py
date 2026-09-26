"""Who is asking.

Behind a proxy every connection comes from the proxy. All visitors would then share
one rate limit, and no download would have a country. The proxy writes the real
address into X-Forwarded-For, but so can anybody else, which is why the header only
counts if the connection comes from an address in TRUSTED_PROXIES. The list is read
from the right: each proxy appends the address it was called from, everything
further left may be made up.
"""

from __future__ import annotations

import ipaddress
from functools import lru_cache

from fastapi import Request

from .config import settings

Address = ipaddress.IPv4Address | ipaddress.IPv6Address


@lru_cache(maxsize=4)
def _networks(listed: str) -> tuple:
    parts = filter(None, map(str.strip, listed.split(",")))
    return tuple(ipaddress.ip_network(part, strict=False) for part in parts)


def _parse(raw: str) -> Address | None:
    try:
        address = ipaddress.ip_address(raw.strip())
    except ValueError:
        return None
    return getattr(address, "ipv4_mapped", None) or address


def client_address(request: Request) -> Address | None:
    address = _parse(request.client.host) if request.client else None
    trusted = _networks(settings.trusted_proxies)
    passed_on = request.headers.get("x-forwarded-for", "").split(",")
    while address and passed_on and any(address in network for network in trusted):
        closer = _parse(passed_on.pop())
        if closer is None:
            break
        address = closer
    return address


def client_key(request: Request) -> str:
    """The key for rate limits. One IPv6 connection usually has a whole /64 network
    to pick addresses from, so that counts as one visitor."""
    address = client_address(request)
    if address is None:
        return "unknown"
    if address.version == 6:
        return str(ipaddress.ip_network((address, 64), strict=False))
    return str(address)
