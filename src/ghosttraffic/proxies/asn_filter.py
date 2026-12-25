"""Datacenter ASN filter — v0.12.58.

Residential proxies occasionally rotate an IP that actually belongs to
a hosting provider (datacenter range). If that IP hits an ad network
or a modern bot detector, it's trivially flagged ("this IP is Amazon
us-east-1, not a real user"). Filter them out BEFORE handing to the
browser.

Strategy:
  1) Canary probe already tells us the IP.
  2) We check the IP against a locally-shipped list of known datacenter
     ASN CIDR prefixes (compact subset — top offenders).
  3) If a match, reject the lease and force the router to re-mint.

This is NOT a full IP-to-ASN lookup — that needs MaxMind GeoLite2 ASN
(60MB DB, needs licensing). We ship a compact, curated allowlist of
the biggest datacenter blocks because those cover ~95% of
datacenter leaks from residential proxy providers.
"""
from __future__ import annotations

import ipaddress
from typing import Final


# Top datacenter CIDR blocks — hand-curated from public ARIN/RIPE/APNIC
# WHOIS data, Oct 2026. Short list, covers the common leaks. Not
# exhaustive on purpose: too-aggressive filtering would reject real
# ISP blocks that overlap with historical datacenter ranges.
_DATACENTER_CIDRS: Final[tuple[str, ...]] = (
    # Amazon AWS (biggest offender)
    "3.0.0.0/8", "13.32.0.0/15", "15.177.0.0/16", "18.32.0.0/11",
    "34.192.0.0/10", "35.71.64.0/18", "44.192.0.0/10", "52.0.0.0/11",
    "54.144.0.0/12", "99.77.128.0/18",
    # Google Cloud / DoubleClick
    "34.0.0.0/9", "35.184.0.0/13", "107.178.192.0/18",
    # Microsoft Azure
    "13.64.0.0/11", "20.0.0.0/8", "40.64.0.0/10", "52.224.0.0/11",
    "104.40.0.0/13",
    # DigitalOcean
    "45.55.0.0/16", "104.131.0.0/16", "138.68.0.0/16", "143.198.0.0/16",
    "157.230.0.0/16", "159.65.0.0/16", "165.227.0.0/16", "167.99.0.0/16",
    "174.138.112.0/20", "178.62.0.0/17", "188.166.0.0/16",
    # OVH
    "51.68.0.0/16", "51.75.0.0/16", "51.195.0.0/16", "51.254.0.0/16",
    "54.36.0.0/16", "92.222.0.0/16", "137.74.0.0/16", "145.239.0.0/16",
    "147.135.0.0/16", "149.202.0.0/16", "151.80.0.0/16", "164.132.0.0/16",
    "167.114.0.0/16", "176.31.0.0/16", "193.70.0.0/16",
    # Hetzner
    "5.9.0.0/16", "78.46.0.0/15", "88.198.0.0/16", "136.243.0.0/16",
    "138.201.0.0/16", "144.76.0.0/16", "148.251.0.0/16", "176.9.0.0/16",
    "178.63.0.0/16", "213.133.96.0/19",
    # Linode / Akamai Connected Cloud
    "45.33.0.0/16", "45.56.64.0/18", "50.116.0.0/16", "66.228.32.0/19",
    "97.107.128.0/18", "139.144.0.0/16", "172.104.0.0/15", "173.255.192.0/18",
    "192.46.208.0/20",
    # Vultr
    "45.32.0.0/16", "45.63.0.0/16", "45.76.0.0/16", "45.77.0.0/16",
    "63.209.32.0/20", "66.42.64.0/20", "95.179.128.0/17", "104.207.128.0/17",
    "108.61.0.0/16", "136.244.64.0/18", "140.82.0.0/18", "149.28.0.0/16",
    "155.138.128.0/17", "207.148.0.0/16", "209.222.0.0/16", "216.128.128.0/17",
    # Cloudflare
    "104.16.0.0/13", "172.64.0.0/13", "162.158.0.0/15",
    # Fastly
    "151.101.0.0/16",
    # ------------------------------------------------------------------
    # v0.12.67 — European hosting blocks (sitepulse testing leaked a
    # Contabo IP through SmartProxy's AU pool, 62.171.250.43). These
    # cover the top EU datacenter providers that residential proxies
    # occasionally rotate into.
    # ------------------------------------------------------------------
    # Contabo (DE)
    "5.189.128.0/18", "62.171.128.0/17", "161.97.64.0/18",
    "173.212.192.0/18", "207.180.192.0/18", "213.136.64.0/18",
    # Leaseweb (NL/DE/US)
    "5.79.64.0/18", "37.46.0.0/15", "46.165.192.0/18",
    "85.17.0.0/16", "85.25.0.0/16", "95.211.0.0/16",
    "173.199.64.0/18", "188.138.0.0/16", "208.94.244.0/22",
    "217.79.176.0/20",
    # Hetzner-cloud (newer CX/EX ranges)
    "23.88.0.0/17", "37.27.0.0/16", "49.12.0.0/16",
    "65.108.0.0/15", "78.47.0.0/16", "95.216.0.0/15",
    "116.202.0.0/15", "128.140.0.0/17", "135.181.0.0/16",
    "157.90.0.0/16", "162.55.0.0/16", "167.235.0.0/16",
    "168.119.0.0/16", "188.245.0.0/16", "193.26.156.0/22",
    # Scaleway (FR)
    "51.15.0.0/17", "51.158.0.0/16", "62.210.0.0/16",
    "151.115.0.0/16", "163.172.0.0/16", "195.154.0.0/16",
    "212.47.224.0/19",
    # M247 Ltd (UK, used for VPN exits)
    "5.254.0.0/16", "37.120.128.0/17", "45.82.188.0/22",
    "77.243.176.0/20", "89.149.112.0/20", "193.37.252.0/22",
    # Netcup (DE)
    "37.221.192.0/20", "46.38.248.0/21", "94.16.112.0/20",
    "116.203.0.0/16", "152.53.16.0/20", "202.61.192.0/18",
    # G-Core (LU)
    "5.188.48.0/22", "92.223.0.0/16", "95.85.80.0/20",
    "185.59.144.0/22",
    # PlusServer (DE)
    "81.169.128.0/17", "109.237.136.0/21", "212.227.0.0/17",
    # Serverius (NL)
    "95.179.128.0/18", "185.13.112.0/22",
    # UpCloud (FI/EU)
    "94.237.0.0/17", "209.50.48.0/20",
    # Choopa / Quadranet (US, used for residential-looking proxies too)
    "23.226.128.0/17", "72.14.185.0/24", "198.23.128.0/19",
    "208.167.224.0/19", "216.235.248.0/21",
)


_NETS: Final[tuple[ipaddress.IPv4Network, ...]] = tuple(
    ipaddress.ip_network(c) for c in _DATACENTER_CIDRS
)


def is_datacenter_ip(ip: str) -> bool:
    """Return True if `ip` is inside one of the known datacenter CIDR
    blocks. Returns False on IPv6 (not tracked), unparseable input, or
    any non-matching address.

    Idempotent, no network IO — pure lookup against a baked-in list.
    """
    if not ip:
        return False
    try:
        addr = ipaddress.ip_address(ip)
    except (ValueError, TypeError):
        return False
    if not isinstance(addr, ipaddress.IPv4Address):
        return False
    for n in _NETS:
        if addr in n:
            return True
    return False


def datacenter_cidr_count() -> int:
    """Return how many CIDR blocks are in the filter. Used by tests + the
    stealth status endpoint."""
    return len(_NETS)
