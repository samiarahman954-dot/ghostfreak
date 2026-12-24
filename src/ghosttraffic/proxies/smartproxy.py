from __future__ import annotations

import os
import secrets

from ghosttraffic.proxies.base import ProxyProvider
from ghosttraffic.proxies.models import ProxyEndpoint


# There are TWO unrelated services called SmartProxy:
#   .com / decodo.com — host gate.smartproxy.com / gate.decodo.com,
#                       auth "user-{name}-country-{cc}-session-..."
#                       with HYPHEN separators, port 7000 / 10000
#   .net              — host {region}.smartproxy.net, port 3120,
#                       auth "{name}_area-{CC}_session-{TOK}_life-{MIN}"
#                       with UNDERSCORE separators between params
# We target the .net flavor by default because chef's sub-account
# dashboard (Proxy Generator) outputs that exact format, and the .com
# gateway rejects .net credentials with 407. Chef can override both
# host and port via SMARTPROXY_HOST / SMARTPROXY_PORT env in .env.
# Default to the "Smart Region" global gateway — SmartProxy's own
# router picks the best PoP based on the area-{CC} param embedded in
# the username. Chef's dashboard Smart Region output and the
# APIFuseHQ SDK both confirm this exact host. Region-specific
# variants (us., eu., asia., america.) also exist; chef can switch
# via SMARTPROXY_HOST if their plan locks to a region.
SMARTPROXY_HOST = os.environ.get("SMARTPROXY_HOST", "proxy.smartproxy.net")
SMARTPROXY_PORT = int(os.environ.get("SMARTPROXY_PORT", "3120"))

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
        # smartproxy.net username format (confirmed from dashboard's
        # Proxy Setup Parameters page):
        #   {subacct}_area-{CC}_city-{CityName}_session-{TOK}_life-{MIN}
        # UNDERSCORE between params, HYPHEN inside each param. The
        # `session` param must be 4-12 alphanumeric chars and `life`
        # is 1-1440 minutes — otherwise the gateway rejects with 407.
        _ALNUM = "".join(ch for ch in (session_token or "")
                         if ch.isalnum())[:12]
        token = _ALNUM if len(_ALNUM) >= 4 \
                       else secrets.token_hex(4)  # 8 alnum chars
        mins = max(1, min(1440, ttl_seconds // 60))
        parts = [self._user, f"area-{country.upper()}"]
        if city:
            # smartproxy.net city-NewYork style: CamelCase, no spaces
            city_tok = "".join(w.capitalize()
                                for w in city.replace("_", " ").split())
            if city_tok:
                parts.append(f"city-{city_tok}")
        parts.append(f"session-{token}")
        parts.append(f"life-{mins}")
        username = "_".join(parts)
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
