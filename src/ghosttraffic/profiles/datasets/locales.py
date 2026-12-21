from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CityEntry:
    country: str
    city: str
    tz: str
    lat: float
    lng: float
    isps: tuple[str, ...]


TIER1_CITIES: tuple[CityEntry, ...] = (
    CityEntry("US", "New York", "America/New_York", 40.7128, -74.0060,
              ("Verizon", "Spectrum", "Optimum", "T-Mobile", "AT&T")),
    CityEntry("US", "Los Angeles", "America/Los_Angeles", 34.0522, -118.2437,
              ("Spectrum", "Verizon", "AT&T", "T-Mobile", "Cox")),
    CityEntry("US", "Chicago", "America/Chicago", 41.8781, -87.6298,
              ("Comcast", "AT&T", "RCN", "T-Mobile", "Verizon")),
    CityEntry("US", "Houston", "America/Chicago", 29.7604, -95.3698,
              ("Comcast", "AT&T", "T-Mobile", "Verizon")),
    CityEntry("US", "Phoenix", "America/Phoenix", 33.4484, -112.0740,
              ("Cox", "CenturyLink", "T-Mobile", "Verizon")),
    CityEntry("US", "Dallas", "America/Chicago", 32.7767, -96.7970,
              ("AT&T", "Spectrum", "T-Mobile", "Verizon")),
    CityEntry("US", "Miami", "America/New_York", 25.7617, -80.1918,
              ("Comcast", "AT&T", "T-Mobile", "Verizon")),
    CityEntry("US", "Seattle", "America/Los_Angeles", 47.6062, -122.3321,
              ("Comcast", "CenturyLink", "T-Mobile", "Verizon")),
    CityEntry("GB", "London", "Europe/London", 51.5074, -0.1278,
              ("BT", "Virgin Media", "Sky", "EE", "Vodafone")),
    CityEntry("GB", "Manchester", "Europe/London", 53.4808, -2.2426,
              ("BT", "Virgin Media", "Sky", "EE")),
    CityEntry("GB", "Birmingham", "Europe/London", 52.4862, -1.8904,
              ("BT", "Virgin Media", "Sky", "EE")),
    CityEntry("CA", "Toronto", "America/Toronto", 43.6532, -79.3832,
              ("Rogers", "Bell", "Telus", "Freedom")),
    CityEntry("CA", "Vancouver", "America/Vancouver", 49.2827, -123.1207,
              ("Telus", "Shaw", "Rogers", "Bell")),
    CityEntry("CA", "Montreal", "America/Toronto", 45.5017, -73.5673,
              ("Videotron", "Bell", "Rogers")),
    CityEntry("AU", "Sydney", "Australia/Sydney", -33.8688, 151.2093,
              ("Telstra", "Optus", "TPG", "Vodafone")),
    CityEntry("AU", "Melbourne", "Australia/Melbourne", -37.8136, 144.9631,
              ("Telstra", "Optus", "TPG")),
    CityEntry("DE", "Berlin", "Europe/Berlin", 52.5200, 13.4050,
              ("Deutsche Telekom", "Vodafone", "1&1", "O2")),
    CityEntry("DE", "Munich", "Europe/Berlin", 48.1351, 11.5820,
              ("Deutsche Telekom", "Vodafone", "1&1")),
    CityEntry("DE", "Hamburg", "Europe/Berlin", 53.5511, 9.9937,
              ("Deutsche Telekom", "Vodafone", "1&1")),
)


LANGUAGE_STACKS: dict[str, list[list[str]]] = {
    "US": [["en-US", "en"]],
    "GB": [["en-GB", "en"], ["en-GB", "en-US", "en"]],
    "CA": [["en-CA", "en"], ["fr-CA", "en-CA", "en"], ["en-US", "en"]],
    "AU": [["en-AU", "en"], ["en-AU", "en-GB", "en"]],
    "DE": [["de-DE", "de", "en"], ["de-DE", "de"], ["en-US", "de", "en"]],
}


def build_accept_language(langs: list[str]) -> str:
    if not langs:
        return "en-US,en;q=0.9"
    parts = [langs[0]]
    for i, lang in enumerate(langs[1:], start=1):
        q = max(0.1, round(1.0 - (i * 0.1), 1))
        parts.append(f"{lang};q={q}")
    return ",".join(parts)
