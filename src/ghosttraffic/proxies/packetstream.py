from __future__ import annotations

import os
import secrets

from ghosttraffic.proxies.base import ProxyProvider
from ghosttraffic.proxies.models import ProxyEndpoint

PACKETSTREAM_HOST = "proxy.packetstream.io"
PACKETSTREAM_PORT = 31112

PACKETSTREAM_COUNTRIES = frozenset({
    "US", "GB", "CA", "AU", "DE", "FR", "IT", "ES", "NL", "SE",
    "NO", "DK", "FI", "BE", "CH", "AT", "IE", "JP", "SG", "BR",
})


class PacketStreamProvider(ProxyProvider):
    name = "packetstream"

    def __init__(self) -> None:
        self._acct = os.environ.get("PACKETSTREAM_USERNAME")
        self._pw = os.environ.get("PACKETSTREAM_PASSWORD")
        if not self._acct or not self._pw:
            raise RuntimeError("PACKETSTREAM_USERNAME / PACKETSTREAM_PASSWORD must be set")

    def supports_country(self, country: str) -> bool:
        return country.upper() in PACKETSTREAM_COUNTRIES

    def mint(self, country: str, *, city: str | None = None,
             session_token: str | None = None,
             ttl_seconds: int = 600) -> ProxyEndpoint:
        country = country.upper()
        if not self.supports_country(country):
            raise ValueError(f"PacketStream does not cover {country}")
        token = session_token or f"gt{secrets.token_hex(8)}"
        username = (
            f"{self._acct}_country-{country}_session-{token}_lifetime-"
            f"{max(1, ttl_seconds // 60)}m"
        )
        return ProxyEndpoint(
            provider=self.name, scheme="http",
            host=PACKETSTREAM_HOST, port=PACKETSTREAM_PORT,
            username=username, password=self._pw,
            sticky_token=token, country=country, city=None,
            ttl_seconds=ttl_seconds,
        )
