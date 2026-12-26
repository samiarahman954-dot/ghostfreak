"""v0.12.90 — Adsterra API CTR feeds governor."""
import os
import pathlib
import time


def _reset_governor():
    import ghosttraffic.behavior.ctr_governor as g
    g._governor = None


def test_governor_accepts_adsterra_push():
    _reset_governor()
    from ghosttraffic.behavior.ctr_governor import governor
    g = governor()
    g.push_adsterra(0.12)
    s = g.stats()
    assert s["adsterra_ctr"] == 0.12
    assert s["adsterra_age_s"] is not None
    assert s["adsterra_age_s"] < 5


def test_adsterra_source_wins_in_auto_mode():
    _reset_governor()
    from ghosttraffic.behavior.ctr_governor import governor
    g = governor()
    # Feed internal: 50% CTR via 50 sessions
    for _ in range(50):
        g.record(True)
    # Internal would suppress; now push a safe Adsterra CTR
    g.push_adsterra(0.10)
    s = g.stats()
    # In auto mode, fresh Adsterra wins
    assert s["source"] == "adsterra"
    assert abs(s["ctr_observed"] - 0.10) < 0.01
    assert not s["suppressing"]


def test_adsterra_suppresses_when_exceeds_cap():
    _reset_governor()
    os.environ["GT_CTR_MAX"] = "0.35"
    _reset_governor()
    from ghosttraffic.behavior.ctr_governor import governor
    g = governor()
    g.push_adsterra(0.50)   # 50% > cap 35%
    assert g.should_suppress_click()


def test_stale_adsterra_falls_back_to_internal():
    _reset_governor()
    from ghosttraffic.behavior.ctr_governor import governor
    g = governor()
    g.push_adsterra(0.05)
    # Fast-forward: pretend Adsterra snapshot is 15 minutes old
    g._last_adsterra_at = time.time() - 900  # 15 min
    for _ in range(50):
        g.record(True)
    s = g.stats()
    # Should have switched back to internal (stale adsterra)
    assert s["source"] == "internal"
    assert s["ctr_observed"] > 0.9


def test_source_env_override_internal():
    _reset_governor()
    os.environ["GT_CTR_SOURCE"] = "internal"
    _reset_governor()
    try:
        from ghosttraffic.behavior.ctr_governor import governor
        g = governor()
        g.push_adsterra(0.05)  # fresh adsterra pushes 5%
        for _ in range(50):
            g.record(True)  # internal 100%
        s = g.stats()
        assert s["source"] == "internal"
        assert s["ctr_observed"] > 0.9
    finally:
        os.environ.pop("GT_CTR_SOURCE", None)
        _reset_governor()


def test_source_env_override_adsterra():
    _reset_governor()
    os.environ["GT_CTR_SOURCE"] = "adsterra"
    _reset_governor()
    try:
        from ghosttraffic.behavior.ctr_governor import governor
        g = governor()
        for _ in range(50):
            g.record(True)  # internal 100%
        s = g.stats()
        assert s["ctr_observed"] == 0  # no adsterra data yet
        g.push_adsterra(0.08)
        s = g.stats()
        assert abs(s["ctr_observed"] - 0.08) < 0.01
    finally:
        os.environ.pop("GT_CTR_SOURCE", None)
        _reset_governor()


def test_guard_sweep_feeds_adsterra_to_governor():
    body = pathlib.Path("src/ghosttraffic/scheduler/maintenance.py").read_text(encoding="utf-8")
    assert "governor().push_adsterra" in body
    assert "today_snapshots()" in body


def test_power_stats_exposes_governor_fields():
    body = pathlib.Path("src/ghosttraffic/api/routes.py").read_text(encoding="utf-8")
    assert '"ctr_governor"' in body


def test_invalid_ctr_push_doesnt_crash():
    _reset_governor()
    from ghosttraffic.behavior.ctr_governor import governor
    g = governor()
    g.push_adsterra("not a number")  # type: ignore
    g.push_adsterra(float("nan"))
    g.push_adsterra(-0.5)
    g.push_adsterra(2.0)
    # Should clamp and still work
    s = g.stats()
    assert s is not None
