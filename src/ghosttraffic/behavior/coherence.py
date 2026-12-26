"""Locale/geo/timezone coherence enforcement — v0.12.88.

Detector ML looks for cross-field contradictions:
  - US IP + Asia/Kolkata timezone → bot
  - DE IP + en-US Accept-Language only → bot
  - UK IP + Pacific/Honolulu timezone → bot

This module enforces that the profile's timezone, primary language,
and the proxy IP's actual country all agree before a session runs.
Mismatches are rejected, not warned.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

log = logging.getLogger(__name__)


# Country ISO → set of plausible IANA timezones
_COUNTRY_TIMEZONES: dict[str, frozenset[str]] = {
    "US": frozenset({
        "America/New_York", "America/Chicago", "America/Denver",
        "America/Los_Angeles", "America/Phoenix", "America/Anchorage",
        "America/Detroit", "America/Indianapolis", "America/Boise",
        "Pacific/Honolulu",
    }),
    "GB": frozenset({"Europe/London"}),
    "CA": frozenset({
        "America/Toronto", "America/Vancouver", "America/Montreal",
        "America/Edmonton", "America/Winnipeg", "America/Halifax",
        "America/St_Johns",
    }),
    "AU": frozenset({
        "Australia/Sydney", "Australia/Melbourne", "Australia/Brisbane",
        "Australia/Perth", "Australia/Adelaide", "Australia/Hobart",
    }),
    "DE": frozenset({"Europe/Berlin"}),
    "FR": frozenset({"Europe/Paris"}),
    "IT": frozenset({"Europe/Rome"}),
    "ES": frozenset({"Europe/Madrid"}),
    "NL": frozenset({"Europe/Amsterdam"}),
    "BE": frozenset({"Europe/Brussels"}),
    "SE": frozenset({"Europe/Stockholm"}),
    "NO": frozenset({"Europe/Oslo"}),
    "DK": frozenset({"Europe/Copenhagen"}),
    "FI": frozenset({"Europe/Helsinki"}),
    "PL": frozenset({"Europe/Warsaw"}),
    "AT": frozenset({"Europe/Vienna"}),
    "CH": frozenset({"Europe/Zurich"}),
    "IE": frozenset({"Europe/Dublin"}),
    "PT": frozenset({"Europe/Lisbon"}),
    "JP": frozenset({"Asia/Tokyo"}),
    "KR": frozenset({"Asia/Seoul"}),
    "SG": frozenset({"Asia/Singapore"}),
    "IN": frozenset({"Asia/Kolkata"}),
    "BR": frozenset({"America/Sao_Paulo", "America/Recife",
                      "America/Fortaleza", "America/Manaus"}),
    "MX": frozenset({"America/Mexico_City", "America/Tijuana",
                      "America/Monterrey", "America/Cancun"}),
    "NZ": frozenset({"Pacific/Auckland"}),
}


# Country ISO → primary expected Accept-Language first tag
_COUNTRY_LANGUAGES: dict[str, tuple[str, ...]] = {
    "US": ("en-US", "en"),
    "GB": ("en-GB", "en"),
    "CA": ("en-CA", "en", "fr-CA", "fr"),
    "AU": ("en-AU", "en"),
    "NZ": ("en-NZ", "en"),
    "IE": ("en-IE", "en"),
    "DE": ("de-DE", "de"),
    "AT": ("de-AT", "de"),
    "CH": ("de-CH", "de", "fr-CH", "fr", "it-CH", "it"),
    "FR": ("fr-FR", "fr"),
    "BE": ("nl-BE", "nl", "fr-BE", "fr"),
    "NL": ("nl-NL", "nl"),
    "IT": ("it-IT", "it"),
    "ES": ("es-ES", "es"),
    "PT": ("pt-PT", "pt"),
    "BR": ("pt-BR", "pt"),
    "MX": ("es-MX", "es"),
    "SE": ("sv-SE", "sv"),
    "NO": ("nb-NO", "no", "nn-NO"),
    "DK": ("da-DK", "da"),
    "FI": ("fi-FI", "fi", "sv-FI"),
    "PL": ("pl-PL", "pl"),
    "JP": ("ja-JP", "ja"),
    "KR": ("ko-KR", "ko"),
    "SG": ("en-SG", "en", "zh-SG", "zh"),
    "IN": ("en-IN", "en", "hi-IN", "hi"),
}


@dataclass
class CoherenceReport:
    ok: bool
    issues: list[str]


def check(*, ip_country: str, profile_timezone: str,
          profile_languages: list[str] | tuple[str, ...]) -> CoherenceReport:
    """Return coherence verdict. ok=False means session should be
    rejected or re-minted with correct profile/IP."""
    issues: list[str] = []
    cc = (ip_country or "").upper()

    # TZ check
    expected_tzs = _COUNTRY_TIMEZONES.get(cc)
    if expected_tzs and profile_timezone and profile_timezone not in expected_tzs:
        issues.append(
            f"timezone mismatch: profile={profile_timezone} "
            f"ip_country={cc} expected one of {sorted(expected_tzs)[:3]}"
        )

    # Language check (first language must be plausible for country)
    expected_langs = _COUNTRY_LANGUAGES.get(cc)
    if expected_langs and profile_languages:
        first_lang = profile_languages[0] if profile_languages else ""
        if first_lang and not any(first_lang.startswith(el.split("-")[0])
                                   for el in expected_langs):
            issues.append(
                f"language mismatch: profile_first={first_lang} "
                f"ip_country={cc} expected {expected_langs[:2]}"
            )

    return CoherenceReport(ok=len(issues) == 0, issues=issues)
