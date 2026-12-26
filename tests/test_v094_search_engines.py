"""v0.12.94 — all search engines use consistent robust entry pattern."""
import pathlib
import sys
sys.path.insert(0, "src")


ENGINES = ["bing", "yahoo", "duckduckgo", "yandex", "baidu", "naver"]


def _body(name: str) -> str:
    return pathlib.Path(
        f"src/ghosttraffic/journeys/entries/{name}.py"
    ).read_text(encoding="utf-8")


def test_all_use_shared_click_helper():
    """Every engine must use click_rank_or_match for SERP click."""
    for eng in ENGINES:
        body = _body(eng)
        assert "click_rank_or_match" in body, f"{eng} doesn't use shared helper"


def test_all_log_failure_reasons():
    for eng in ENGINES:
        body = _body(eng)
        assert "log.info" in body, f"{eng} has no failure logging"


def test_all_use_safe_goto():
    for eng in ENGINES:
        body = _body(eng)
        assert "safe_goto" in body, f"{eng} uses raw goto"


def test_all_have_search_box_retry():
    """type_into must be called twice (retry after consent) in engines
    that have a consent wall, at least once in all engines."""
    for eng in ENGINES:
        body = _body(eng)
        count = body.count("type_into")
        # DDG/Baidu/Naver have no consent — 1 call is OK
        # Bing/Yahoo/Yandex have consent — need ≥2
        min_count = 2 if eng in ("bing", "yahoo", "yandex") else 1
        assert count >= min_count, f"{eng} only has {count} type_into calls"


def test_engines_with_consent_use_consent_loop():
    """Bing, Yahoo, Yandex must call dismiss_consent_loop."""
    for eng in ("bing", "yahoo", "yandex"):
        body = _body(eng)
        assert "dismiss_consent_loop" in body, f"{eng} missing consent loop"


def test_all_skip_search_engine_internal_hosts():
    """Each engine's click_rank_or_match call includes skip_hosts
    with its own domain."""
    expected = {
        "bing": "bing.com",
        "yahoo": "yahoo.com",
        "duckduckgo": "duckduckgo.com",
        "yandex": "yandex.",
        "baidu": "baidu.com",
        "naver": "naver.com",
    }
    for eng, host in expected.items():
        body = _body(eng)
        assert host in body, f"{eng} doesn't skip its own domain"


def test_type_timeout_bumped():
    """First type_into must be 10s, not default 5s."""
    for eng in ENGINES:
        body = _body(eng)
        assert "timeout_ms=10_000" in body or "timeout_ms=10000" in body, \
            f"{eng} still uses 5s type timeout"


def test_all_importable():
    from ghosttraffic.journeys.entries.bing import enter_via_bing
    from ghosttraffic.journeys.entries.yahoo import enter_via_yahoo
    from ghosttraffic.journeys.entries.duckduckgo import enter_via_duckduckgo
    from ghosttraffic.journeys.entries.yandex import enter_via_yandex
    from ghosttraffic.journeys.entries.baidu import enter_via_baidu
    from ghosttraffic.journeys.entries.naver import enter_via_naver


def test_shared_helpers_exist_in_base():
    body = pathlib.Path("src/ghosttraffic/journeys/entries/_base.py").read_text(encoding="utf-8")
    assert "async def click_rank_or_match" in body
    assert "async def dismiss_consent_loop" in body
