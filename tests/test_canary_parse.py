from __future__ import annotations

from ghosttraffic.proxies.canary import _country_code, _norm_city


def test_country_code_from_ipinfo():
    assert _country_code({"country": "US"}) == "US"


def test_country_code_from_ifconfig_co():
    # ifconfig.co returns full name in `country`, 2-letter in `country_iso`
    assert _country_code({"country": "United States",
                          "country_iso": "US"}) == "US"


def test_country_code_from_ipapi_shape():
    assert _country_code({"countryCode": "GB"}) == "GB"


def test_country_code_full_name_rejected_when_no_iso():
    assert _country_code({"country": "Germany"}) is None


def test_norm_city():
    assert _norm_city("New York") == "newyork"
    assert _norm_city("São Paulo") == "sãopaulo"
    assert _norm_city(None) == ""
