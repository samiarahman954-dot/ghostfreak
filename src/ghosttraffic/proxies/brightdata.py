from __future__ import annotations

import os
import secrets

from ghosttraffic.proxies.base import ProxyProvider
from ghosttraffic.proxies.models import ProxyEndpoint


BRIGHTDATA_HOST = "brd.superproxy.io"
BRIGHTDATA_PORT = 22225

# Zone types we expose. The Bright Data account must have a zone with this
# exact name; override via the env vars below.
BRIGHTDATA_COUNTRIES = frozenset({
    "US", "GB", "CA", "AU", "DE", "FR", "IT", "ES", "NL", "PL",
    "SE", "NO", "DK", "FI", "BE", "CH", "AT", "IE", "PT", "JP",
    "KR", "SG", "HK", "TW", "BR", "MX", "AR", "ZA", "AE", "SA", "TR",
})


class BrightDataProvider(ProxyProvider):
    name = "brightdata"

    def __init__(self) -> None:
        self._customer = os.environ.get("BRIGHTDATA_CUSTOMER")
        self._zone = os.environ.get("BRIGHTDATA_ZONE", "residential")
        self._pw = os.environ.get("BRIGHTDATA_PASSWORD")
        self.is_isp = os.environ.get("BRIGHTDATA_ZONE_TYPE", "") == "isp"
        if not self._customer or not self._pw:
            raise RuntimeError(
                "BRIGHTDATA_CUSTOMER / BRIGHTDATA_PASSWORD must be set"
            )

    def supports_country(self, country: str) -> bool:
        return country.upper() in BRIGHTDATA_COUNTRIES

    def mint(self, country: str, *, city: str | None = None,
             session_token: str | None = None,
             ttl_seconds: int = 600) -> ProxyEndpoint:
        country = country.upper()
        if not self.supports_country(country):
            raise ValueError(f"BrightData does not cover {country}")
        token = session_token or f"gt{secrets.token_hex(8)}"
        parts = [f"brd-customer-{self._customer}",
                 f"zone-{self._zone}",
                 f"country-{country.lower()}"]
        if city:
            parts.append(f"city-{_slug(city)}")
        parts.append(f"session-{token}")
        username = "-".join(parts)
        return ProxyEndpoint(
            provider=self.name, scheme="http",
            host=BRIGHTDATA_HOST, port=BRIGHTDATA_PORT,
            username=username, password=self._pw,
            sticky_token=token, country=country, city=city,
            ttl_seconds=ttl_seconds,
            isp="brightdata-isp" if self.is_isp else None,
        )


def _slug(city: str) -> str:
    return "".join(c for c in city.lower() if c.isalnum())
