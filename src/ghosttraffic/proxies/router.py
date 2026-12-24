from __future__ import annotations

import logging
from typing import Iterable

from ghosttraffic.obs.metrics_prom import prom
from ghosttraffic.proxies.base import ProxyProvider
from ghosttraffic.proxies.brightdata import BrightDataProvider
from ghosttraffic.proxies.canary import verify
from ghosttraffic.proxies.circuit import breaker
from ghosttraffic.proxies.iproyal import IPRoyalProvider
from ghosttraffic.proxies.models import ProxyEndpoint, ProxyLease
from ghosttraffic.proxies.oxylabs import OxylabsProvider
from ghosttraffic.proxies.packetstream import PacketStreamProvider
from ghosttraffic.proxies.smartproxy import SmartProxyProvider
from ghosttraffic.proxies.store import StickyStore

log = logging.getLogger(__name__)


class ProxyRouter:
    def __init__(self, providers: Iterable[ProxyProvider],
                 store: StickyStore | None = None) -> None:
        self._providers = list(providers)
        if not self._providers:
            raise RuntimeError("ProxyRouter needs at least one provider")
        self._store = store or StickyStore()

    @classmethod
    def default(cls) -> "ProxyRouter":
        providers: list[ProxyProvider] = []
        for cls_ in (PacketStreamProvider, IPRoyalProvider,
                     BrightDataProvider, OxylabsProvider, SmartProxyProvider):
            try:
                providers.append(cls_())
            except RuntimeError as e:
                log.info("%s disabled: %s", cls_.__name__, e)
        if not providers:
            raise RuntimeError(
                "No proxy providers configured — set credentials in .env"
            )
        return cls(providers)

    def acquire(self, *, profile_id: str, country: str,
                city: str | None = None, expected_isp: str | None = None,
                ttl_seconds: int | None = None, reuse_sticky: bool = True,
                verify_leak: bool = True,
                verify_city: str | None = None) -> ProxyLease:
        # Default sticky 30 min (was 10) — SmartProxy sometimes rotates
        # IP after 2-3 min TCP idle despite sticky setting. 30 min
        # tolerance keeps the same IP across the whole visit, so a
        # detector doesn't see "same fingerprint + 2 different IPs" mid-
        # visit (the classic proxy-swap signal).
        ttl = ttl_seconds or 1800
        prev = self._store.get(profile_id) if reuse_sticky else None
        prev_token = prev.get("token") if prev else None
        prev_provider = prev.get("provider") if prev else None

        tried: list[str] = []
        last_err: Exception | None = None

        for provider in self._providers:
            if not provider.supports_country(country):
                continue
            if not breaker.allow(provider.name, country):
                tried.append(f"{provider.name}:circuit_open")
                continue

            token = prev_token if provider.name == prev_provider else None
            try:
                endpoint = provider.mint(country=country, city=city,
                                         session_token=token, ttl_seconds=ttl)
            except Exception as e:
                last_err = e
                tried.append(f"{provider.name}:{e!r}")
                breaker.record(provider.name, country, False)
                continue

            if not verify_leak:
                return self._finish(profile_id, endpoint)

            canary = verify(endpoint, expected_country=country,
                            expected_isp=expected_isp,
                            expected_city=verify_city or city)
            key = f"{provider.name}:{country}"
            self._store.health_mark(key, canary.ok)
            breaker.record(provider.name, country, canary.ok)
            prom.inc("gt_proxy_canary_total", {
                "provider": provider.name, "country": country,
                "ok": "1" if canary.ok else "0",
            })

            if not canary.ok:
                tried.append(f"{provider.name}:canary_fail:{canary.issues}")
                log.warning("canary fail provider=%s country=%s issues=%s",
                            provider.name, country, canary.issues)
                self._store.drop(profile_id)
                continue

            lease = ProxyLease(
                profile_id=profile_id, endpoint=endpoint,
                verified_ip=canary.ip, verified_asn=canary.asn,
                verified_isp=canary.isp, verified_country=canary.country,
            )
            self._finish(profile_id, endpoint, lease)
            return lease

        raise ProxyUnavailable(
            f"no provider could serve country={country} tried={tried} last_err={last_err!r}"
        )

    def release(self, lease: ProxyLease, *, success: bool) -> None:
        key = f"{lease.endpoint.provider}:{lease.endpoint.country}"
        self._store.health_mark(key, success)
        breaker.record(lease.endpoint.provider, lease.endpoint.country, success)
        if not success:
            self._store.drop(lease.profile_id)

    def health(self) -> dict[str, dict[str, int]]:
        out: dict[str, dict[str, int]] = {}
        for p in self._providers:
            for country in ("US", "GB", "CA", "AU", "DE"):
                ok, err = self._store.health_read(f"{p.name}:{country}")
                if ok or err:
                    out[f"{p.name}:{country}"] = {"ok": ok, "err": err}
        return out

    def circuit_status(self) -> dict:
        return breaker.status()

    def _finish(self, profile_id: str, endpoint: ProxyEndpoint,
                lease: ProxyLease | None = None) -> ProxyLease:
        self._store.put(
            profile_id,
            {
                "provider": endpoint.provider,
                "token": endpoint.sticky_token,
                "country": endpoint.country,
                "city": endpoint.city,
                "ip": lease.verified_ip if lease else None,
            },
            ttl_seconds=endpoint.ttl_seconds,
        )
        if lease is None:
            lease = ProxyLease(profile_id=profile_id, endpoint=endpoint)
        return lease


class ProxyUnavailable(RuntimeError):
    pass
