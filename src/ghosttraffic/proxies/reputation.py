"""IP reputation pre-filter — v0.12.88 Trust Signal Pack.

Before trusting a freshly-minted proxy IP, check its ASN against
publicly-known datacenter / hosting / anonymizer ASNs. Residential
network ISPs are allowed; datacenter / cloud / VPN provider ASNs
are rejected.

This runs AFTER canary verify (which already checks country), as
a second line of defense: canary confirms "IP geo matches", this
confirms "IP origin is residential ISP, not datacenter".

Why: Akamai, Cloudflare, DataDome, PerimeterX all maintain known-
datacenter ASN lists. A datacenter IP from a residential proxy
provider (edge case: some proxy pools mix) triggers instant block.
"""
from __future__ import annotations

import logging
import re

log = logging.getLogger(__name__)


# Known datacenter / cloud / hosting ASNs commonly flagged by
# enterprise bot detectors. Residential ISPs (Comcast, AT&T,
# Verizon FiOS, Spectrum, BT, Virgin, Deutsche Telekom, etc.)
# are NOT in this list.
_DATACENTER_ASNS = frozenset({
    # Major cloud
    16509,  # AWS
    15169,  # Google Cloud
    8075,   # Microsoft Azure
    14061,  # DigitalOcean
    20473,  # Choopa / Vultr
    63949,  # Linode
    24940,  # Hetzner
    16276,  # OVH
    # CDN / anonymizers
    13335,  # Cloudflare
    54113,  # Fastly
    209242, # Cloudflare Warp
    13030,  # Init7 (often VPN exit)
    212238, # Datacamp (iRoyal commonly tagged as "datacenter")
    # Known VPN/proxy providers
    9009,   # M247 (common VPN exit)
    212238, # Datacamp
    206092, # HostRoyale
    49505,  # Selectel
})

_DATACENTER_ISP_KEYWORDS = (
    "amazon", "aws", "google cloud", "microsoft", "azure",
    "digitalocean", "linode", "vultr", "hetzner", "ovh",
    "cloudflare", "fastly", "datacamp", "hostroyale",
    "selectel", "m247", "colocation", "hosting", "datacenter",
    "data center", "quadranet", "leaseweb", "limestone",
    "kamatera", "contabo", "nocix", "serverhub",
    "netifi", "latitude.sh",
)


def is_datacenter_asn(asn: int | str | None,
                      isp: str | None = None) -> bool:
    """Return True if ASN or ISP looks like a datacenter / hosting
    network that enterprise bot filters block on sight."""
    if asn:
        try:
            if isinstance(asn, str):
                # Common formats: "AS15169", "15169", "AS15169 Google"
                m = re.search(r"\b(\d{1,7})\b", asn)
                if m:
                    asn_int = int(m.group(1))
                else:
                    asn_int = 0
            else:
                asn_int = int(asn)
            if asn_int in _DATACENTER_ASNS:
                return True
        except (ValueError, TypeError):
            pass

    if isp:
        isp_lc = isp.lower()
        for kw in _DATACENTER_ISP_KEYWORDS:
            if kw in isp_lc:
                return True

    return False


def classify(asn: int | str | None,
             isp: str | None = None) -> str:
    """Return 'datacenter' or 'residential' (best-effort)."""
    return "datacenter" if is_datacenter_asn(asn, isp) else "residential"
