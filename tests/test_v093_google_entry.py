"""v0.12.93 — robust Google entry: consent dismissal + rank fallback."""
import pathlib
import sys
sys.path.insert(0, "src")


def test_google_entry_has_consent_dismisser():
    body = pathlib.Path("src/ghosttraffic/journeys/entries/google.py").read_text(encoding="utf-8")
    assert "_dismiss_google_consent" in body
    # Multi-attempt loop
    assert "for attempt in range" in body or "for _ in range(3)" in body


def test_google_entry_handles_consent_redirect():
    body = pathlib.Path("src/ghosttraffic/journeys/entries/google.py").read_text(encoding="utf-8")
    assert "consent.google" in body


def test_google_entry_retries_search_box():
    """When first type_into fails, consent may still be dismissing —
    we dismiss again and retry."""
    body = pathlib.Path("src/ghosttraffic/journeys/entries/google.py").read_text(encoding="utf-8")
    # Two type_into calls
    assert body.count("type_into") >= 2


def test_google_entry_type_timeout_bumped():
    body = pathlib.Path("src/ghosttraffic/journeys/entries/google.py").read_text(encoding="utf-8")
    # First type_into uses 10s not 5s
    assert "timeout_ms=10_000" in body or "timeout_ms=10000" in body


def test_google_entry_falls_back_to_rank_click():
    """If target_hostname isn't on page 1, click a realistic rank instead
    of returning False and falling to short_url / direct."""
    body = pathlib.Path("src/ghosttraffic/journeys/entries/google.py").read_text(encoding="utf-8")
    assert "sample_click_rank" in body
    assert "matched_idx" in body


def test_google_entry_filters_internal_links():
    body = pathlib.Path("src/ghosttraffic/journeys/entries/google.py").read_text(encoding="utf-8")
    # Must skip google-internal URLs
    assert 'google.' in body
    assert "/search?" in body


def test_google_entry_handles_empty_languages():
    """profile.languages could be empty — use 'en' fallback."""
    body = pathlib.Path("src/ghosttraffic/journeys/entries/google.py").read_text(encoding="utf-8")
    assert "actor.profile.languages[0] if actor.profile.languages" in body


def test_google_entry_import_still_clean():
    from ghosttraffic.journeys.entries.google import enter_via_google
    assert callable(enter_via_google)


def test_google_entry_logs_failure_reasons():
    """When entry fails, we need to know WHY — log.info with reason."""
    body = pathlib.Path("src/ghosttraffic/journeys/entries/google.py").read_text(encoding="utf-8")
    assert "log.info" in body
    assert "search box not found" in body or "search box" in body
