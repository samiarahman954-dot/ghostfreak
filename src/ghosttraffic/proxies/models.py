from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class ProxyEndpoint:
    provider: str
    scheme: str
    host: str
    port: int
    username: str
    password: str
    sticky_token: str
    country: str
    city: str | None = None
    asn: str | None = None
    isp: str | None = None
    ttl_seconds: int = 600

    @property
    def url(self) -> str:
        from urllib.parse import quote
        u = quote(self.username, safe="")
        p = quote(self.password, safe="")
        return f"{self.scheme}://{u}:{p}@{self.host}:{self.port}"

    def as_playwright_arg(self) -> dict[str, str]:
        return {
            "server": f"{self.scheme}://{self.host}:{self.port}",
            "username": self.username,
            "password": self.password,
        }


@dataclass
class ProxyLease:
    profile_id: str
    endpoint: ProxyEndpoint
    issued_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    verified_ip: str | None = None
    verified_asn: str | None = None
    verified_isp: str | None = None
    verified_country: str | None = None
    health: float = 1.0
    errors: list[str] = field(default_factory=list)

    def age_seconds(self) -> float:
        return (datetime.now(timezone.utc) - self.issued_at).total_seconds()


@dataclass
class CanaryResult:
    ok: bool
    ip: str | None = None
    country: str | None = None
    city: str | None = None
    asn: str | None = None
    isp: str | None = None
    is_datacenter: bool = False
    dns_leak: bool = False
    webrtc_leak_candidates: list[str] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)
