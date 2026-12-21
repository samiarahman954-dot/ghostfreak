from __future__ import annotations

import os
import secrets

from ghosttraffic.proxies.base import ProxyProvider
from ghosttraffic.proxies.models import ProxyEndpoint

IPROYAL_HOST = "geo.iproyal.com"
IPROYAL_PORT = 12321

IPROYAL_COUNTRIES = frozenset({
    "US", "GB", "CA", "AU", "DE", "FR", "IT", "ES", "NL", "PL",
    "SE", "NO", "DK", "FI", "BE", "CH", "AT", "IE", "PT", "CZ",
    "RO", "GR", "HU", "SK", "SI", "JP", "KR", "SG", "HK", "TW",
    "BR", "MX", "AR", "CL", "CO", "ZA", "AE", "SA", "TR", "IL",
})

IPROYAL_LIFETIMES = (1, 10, 30, 60, 1440)


def _bucket_lifetime(ttl_seconds: int) -> str:
    mins = max(1, round(ttl_seconds / 60))
    best = min(IPROYAL_LIFETIMES, key=lambda b: abs(b - mins))
    return "24h" if best == 1440 else ("1h" if best == 60 else f"{best}m")


def _slug(city: str) -> str:
    return "".join(c for c in city.lower() if c.isalnum())


class IPRoyalProvider(ProxyProvider):
    name = "iproyal"

    def __init__(self) -> None:
        self._acct = os.environ.get("IPROYAL_USERNAME")
        self._pw = os.environ.get("IPROYAL_PASSWORD")
        if not self._acct or not self._pw:
            raise RuntimeError("IPROYAL_USERNAME / IPROYAL_PASSWORD must be set")

    def supports_country(self, country: str) -> bool:
        return country.upper() in IPROYAL_COUNTRIES

    def mint(self, country: str, *, city: str | None = None,
             session_token: str | None = None,
             ttl_seconds: int = 600) -> ProxyEndpoint:
        country = country.upper()
        if not self.supports_country(country):
            raise ValueError(f"IPRoyal does not cover {country}")
        token = session_token or f"gt{secrets.token_hex(8)}"
        lifetime = _bucket_lifetime(ttl_seconds)

        parts = [self._acct, "country", country.lower()]
        if city:
            parts += ["city", _slug(city)]
        parts += ["session", token, "lifetime", lifetime]
        username = "-".join(parts)

        return ProxyEndpoint(
            provider=self.name, scheme="http",
            host=IPROYAL_HOST, port=IPROYAL_PORT,
            username=username, password=self._pw,
            sticky_token=token, country=country, city=city,
            ttl_seconds=ttl_seconds,
        )
