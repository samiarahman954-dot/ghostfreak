from __future__ import annotations

import os
import secrets

from ghosttraffic.proxies.base import ProxyProvider
from ghosttraffic.proxies.models import ProxyEndpoint


OXYLABS_HOST = "pr.oxylabs.io"
OXYLABS_PORT = 7777

OXYLABS_COUNTRIES = frozenset({
    "US", "GB", "CA", "AU", "DE", "FR", "IT", "ES", "NL", "PL",
    "SE", "NO", "DK", "FI", "BE", "CH", "AT", "IE", "PT", "CZ",
    "JP", "KR", "SG", "HK", "TW", "BR", "MX", "AR", "CL", "CO",
    "ZA", "AE", "SA", "TR", "IL", "IN",
})


class OxylabsProvider(ProxyProvider):
    name = "oxylabs"

    def __init__(self) -> None:
        self._user = os.environ.get("OXYLABS_USERNAME")
        self._pw = os.environ.get("OXYLABS_PASSWORD")
        self.is_isp = os.environ.get("OXYLABS_PRODUCT", "") == "isp"
        if not self._user or not self._pw:
            raise RuntimeError("OXYLABS_USERNAME / OXYLABS_PASSWORD must be set")

    def supports_country(self, country: str) -> bool:
        return country.upper() in OXYLABS_COUNTRIES

    def mint(self, country: str, *, city: str | None = None,
             session_token: str | None = None,
             ttl_seconds: int = 600) -> ProxyEndpoint:
        country = country.upper()
        if not self.supports_country(country):
            raise ValueError(f"Oxylabs does not cover {country}")
        token = session_token or f"gt{secrets.token_hex(8)}"
        mins = max(1, ttl_seconds // 60)
        parts = [f"customer-{self._user}", f"cc-{country.lower()}"]
        if city:
            parts.append(f"city-{city.lower().replace(' ', '_')}")
        parts.append(f"sessid-{token}")
        parts.append(f"sesstime-{mins}")
        username = "-".join(parts)
        return ProxyEndpoint(
            provider=self.name, scheme="http",
            host=OXYLABS_HOST, port=OXYLABS_PORT,
            username=username, password=self._pw,
            sticky_token=token, country=country, city=city,
            ttl_seconds=ttl_seconds,
            isp="oxylabs-isp" if self.is_isp else None,
        )
