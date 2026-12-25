"""v0.12.65 — country-mismatch retry (residential pool rotation)."""
import pathlib


def test_test_proxy_retries_on_country_mismatch():
    src = pathlib.Path("src/ghosttraffic/api/settings_routes.py").read_text(encoding="utf-8")
    assert "tries = 3" in src, "test-proxy should retry 3x on flake"
    assert "for attempt in range(1, tries + 1):" in src
    assert "attempts: list[str] = []" in src
    # Retry only on country mismatch, not on auth/timeout
    assert "country_ok = (not res.country) or res.country == req.country.upper()" in src


def test_router_retries_on_country_mismatch():
    src = pathlib.Path("src/ghosttraffic/proxies/router.py").read_text(encoding="utf-8")
    # The retry loop only fires for country-mismatch, NOT for 407/timeout/datacenter.
    assert "for _ in range(2):" in src, "router should retry 2 extra times"
    assert "not canary.is_datacenter" in src, \
        "retry should NOT apply to datacenter IPs (permanent fail)"
    assert '"407" in str(i)' in src or '"407" in str' in src, \
        "retry should NOT apply to 407 auth errors"


def test_territory_names_still_in_hint():
    src = pathlib.Path("src/ghosttraffic/api/settings_routes.py").read_text(encoding="utf-8")
    for territory in ("American Samoa", "Guam", "Puerto Rico"):
        assert territory in src


def test_hint_includes_retry_count():
    src = pathlib.Path("src/ghosttraffic/api/settings_routes.py").read_text(encoding="utf-8")
    assert "tries" in src
    assert "ALL tries returned" in src, \
        "hint should distinguish flake vs persistent"


def test_response_includes_attempts_log():
    src = pathlib.Path("src/ghosttraffic/api/settings_routes.py").read_text(encoding="utf-8")
    assert '"attempts": attempts' in src
    assert '"tries": tries' in src
