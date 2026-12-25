"""v0.12.56 — round 2 proactive fixes."""
import pathlib
import time


def test_react_error_boundary_exists():
    src = pathlib.Path("ui/renderer/components/ErrorBoundary.tsx").read_text(encoding="utf-8")
    assert "class ErrorBoundary extends React.Component" in src
    assert "componentDidCatch" in src
    assert "reportClientError" in src


def test_error_boundary_wraps_every_tab():
    src = pathlib.Path("ui/renderer/App.tsx").read_text(encoding="utf-8")
    # All 8 tabs must be wrapped
    for tab in ("Dashboard", "Flow Check", "Campaigns", "Profiles",
                "Traces", "Logs", "Settings", "Debug"):
        assert f'where="{tab}"' in src, f"{tab} not wrapped"


def test_state_store_prunes_expired_cookies(tmp_path, monkeypatch):
    monkeypatch.setenv("GT_HOME", str(tmp_path))
    from ghosttraffic.browser.state_store import StateStore
    store = StateStore(root=tmp_path)
    now = time.time()
    state = {
        "cookies": [
            {"name": "fresh", "expires": now + 3600},    # 1h future
            {"name": "stale", "expires": now - 3600},    # 1h past
            {"name": "sess",  "expires": -1},            # session
            {"name": "weird", "expires": "bad"},         # junk → session
        ]
    }
    store.save("prof-1", state)
    loaded = store.load("prof-1")
    names = [c["name"] for c in loaded["cookies"]]
    assert "fresh" in names
    assert "stale" not in names, "expired cookie must be pruned"
    assert "sess" in names, "session cookies must be preserved"


def test_log_redact_proxy_url():
    from ghosttraffic.obs.logs import _redact
    assert _redact("http://alice:secret123@proxy.example.com:3128/") == \
        "http://***:***@proxy.example.com:3128/"


def test_log_redact_bearer():
    from ghosttraffic.obs.logs import _redact
    out = _redact("Authorization: Bearer abcdef1234567890xyz")
    assert "abcdef" not in out
    assert "***" in out


def test_log_redact_api_key():
    from ghosttraffic.obs.logs import _redact
    out = _redact("xi-api-key: sk_live_1234567890abcdef1234")
    assert "sk_live" not in out


def test_log_redact_generic_kv():
    from ghosttraffic.obs.logs import _redact
    out = _redact("password=hunter2hunter2 somehow leaked")
    assert "hunter2" not in out


def test_log_redact_leaves_benign_text():
    from ghosttraffic.obs.logs import _redact
    assert _redact("worker w0: entry:google ok 25s") == \
        "worker w0: entry:google ok 25s"
