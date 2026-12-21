from __future__ import annotations

from abc import ABC, abstractmethod

from ghosttraffic.proxies.models import ProxyEndpoint


class ProxyProvider(ABC):
    name: str

    @abstractmethod
    def mint(self, country: str, *, city: str | None = None,
             session_token: str | None = None,
             ttl_seconds: int = 600) -> ProxyEndpoint: ...

    @abstractmethod
    def supports_country(self, country: str) -> bool: ...

    def close(self) -> None:
        pass
