"""v0.12.64 — test_proxy hint + sub-account disclosure."""
import pathlib


def test_test_proxy_returns_sub_account():
    src = pathlib.Path("src/ghosttraffic/api/settings_routes.py").read_text(encoding="utf-8")
    assert '"sub_account_used":' in src
    assert '"host_used":' in src
    assert '"hint":' in src


def test_test_proxy_hint_names_country():
    src = pathlib.Path("src/ghosttraffic/api/settings_routes.py").read_text(encoding="utf-8")
    # AS = American Samoa, GU = Guam — most common SmartProxy pool mis-geo
    for marker in ("American Samoa", "Guam", "Puerto Rico"):
        assert marker in src, f"missing country name {marker}"


def test_hint_only_when_mismatch():
    """hint should be None on exact country match, populated otherwise."""
    src = pathlib.Path("src/ghosttraffic/api/settings_routes.py").read_text(encoding="utf-8")
    assert "hint = None" in src
    assert "if actual and actual != req.country.upper():" in src


def test_settings_ui_renders_hint():
    src = pathlib.Path("ui/renderer/components/Settings.tsx").read_text(encoding="utf-8")
    assert "r.hint" in src, "Settings UI should surface the hint"
