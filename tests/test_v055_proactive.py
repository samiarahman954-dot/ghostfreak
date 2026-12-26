"""v0.12.55 — proactive fixes (click noise, 429, ROI, encoding)."""
import pathlib


def test_click_off_center_randomization():
    src = pathlib.Path("src/ghosttraffic/behavior/actor.py").read_text(encoding="utf-8")
    assert "self.rng.gauss(0, box" in src
    assert "box[\"width\"] * 0.45" in src


def test_accidental_double_click_rate():
    # v0.12.68 — moved the fixed 1.5% to per-profile motor baseline
    # (0.5-5% range) so clumsy vs careful users differ. Guard only
    # that a probability-gated double-click still exists.
    src = pathlib.Path("src/ghosttraffic/behavior/actor.py").read_text(encoding="utf-8")
    assert "mb.double_click_prob" in src, \
        "double-click probability should come from per-profile motor baseline"
    assert "mouse.down()" in src


def test_proxy_429_rate_limit_alert():
    src = pathlib.Path("src/ghosttraffic/proxies/router.py").read_text(encoding="utf-8")
    assert "rate_markers" in src
    assert "429" in src and "too many requests" in src
    assert "proxy_rate_limit" in src
    assert "RATE-LIMITED" in src


def test_cost_per_impression_metric():
    from ghosttraffic.metrics import proxy_usage
    assert hasattr(proxy_usage, "cost_per_impression")


def test_cost_per_impression_returns_shape(monkeypatch, tmp_path):
    monkeypatch.setenv("GT_HOME", str(tmp_path))
    monkeypatch.setenv("GT_PROXY_BUDGET_GB", "10")
    monkeypatch.setenv("GT_PROXY_COST_USD", "9")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/t.db")

    import importlib, sys
    for m in list(sys.modules):
        if m.startswith("ghosttraffic"):
            del sys.modules[m]
    from ghosttraffic.metrics.proxy_usage import cost_per_impression, record_session
    record_session(500 * 1024 * 1024)
    r = cost_per_impression()
    assert set(r) >= {"plan_cost_usd", "spent_usd", "impressions_month",
                      "cost_per_1k_imp_usd", "projected_cost_usd"}
    assert r["plan_cost_usd"] == 9.0
    assert r["spent_usd"] >= 0


def test_accept_encoding_explicit():
    src = pathlib.Path("src/ghosttraffic/browser/launcher.py").read_text(encoding="utf-8")
    assert '"Accept-Encoding"' in src
    assert "gzip, deflate, br, zstd" in src


def test_proxy_roi_endpoint():
    src = pathlib.Path("src/ghosttraffic/api/routes.py").read_text(encoding="utf-8")
    assert "/proxy/roi" in src
    assert "def proxy_roi" in src


def test_dashboard_roi_tile():
    src = pathlib.Path("ui/renderer/components/Dashboard.tsx").read_text(encoding="utf-8")
    assert "ROI this month" in src
    assert "api.proxyRoi" in src
    assert "cost_per_1k_imp_usd" in src
