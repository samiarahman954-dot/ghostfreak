from __future__ import annotations

import os
import secrets

from ghosttraffic.proxies.base import ProxyProvider
from ghosttraffic.proxies.models import ProxyEndpoint


# SmartProxy rebranded to Decodo late 2024. New sub-accounts
# authenticate against gate.decodo.com:7000, not the old
# gate.smartproxy.com:10000 — that gateway only answers for legacy
# accounts and returns 407 Proxy Authentication Required for every
# new one. Chef can override via env var if their account is still on
# the legacy gateway: set SMARTPROXY_HOST + SMARTPROXY_PORT in .env.
SMARTPROXY_HOST = os.environ.get("SMARTPROXY_HOST", "gate.decodo.com")
SMARTPROXY_PORT = int(os.environ.get("SMARTPROXY_PORT", "7000"))

SMARTPROXY_COUNTRIES = frozenset({
    "US", "GB", "CA", "AU", "DE", "FR", "IT", "ES", "NL", "SE",
    "NO", "DK", "FI", "BE", "CH", "AT", "IE", "PT", "CZ", "JP",
    "KR", "SG", "HK", "TW", "BR", "MX", "ZA", "AE", "TR", "IN",
})


class SmartProxyProvider(ProxyProvider):
    name = "smartproxy"

    def __init__(self) -> None:
        self._user = os.environ.get("SMARTPROXY_USERNAME")
        self._pw = os.environ.get("SMARTPROXY_PASSWORD")
        if not self._user or not self._pw:
            raise RuntimeError("SMARTPROXY_USERNAME / SMARTPROXY_PASSWORD must be set")

    def supports_country(self, country: str) -> bool:
        return country.upper() in SMARTPROXY_COUNTRIES

    def mint(self, country: str, *, city: str | None = None,
             session_token: str | None = None,
             ttl_seconds: int = 600) -> ProxyEndpoint:
        country = country.upper()
        if not self.supports_country(country):
            raise ValueError(f"SmartProxy does not cover {country}")
        token = session_token or f"gt{secrets.token_hex(8)}"
        mins = max(1, ttl_seconds // 60)
        parts = [f"user-{self._user}", f"country-{country.lower()}"]
        if city:
            parts.append(f"city-{city.lower().replace(' ', '_')}")
        parts.append(f"session-{token}")
        parts.append(f"sessionduration-{mins}")
        username = "-".join(parts)
        # Read host/port at mint time so chef's SMARTPROXY_HOST /
        # SMARTPROXY_PORT override in .env is picked up immediately
        # after Save, without needing a backend restart.
        host = os.environ.get("SMARTPROXY_HOST", SMARTPROXY_HOST)
        port = int(os.environ.get("SMARTPROXY_PORT", SMARTPROXY_PORT))
        return ProxyEndpoint(
            provider=self.name, scheme="http",
            host=host, port=port,
            username=username, password=self._pw,
            sticky_token=token, country=country, city=city,
            ttl_seconds=ttl_seconds,
        )
