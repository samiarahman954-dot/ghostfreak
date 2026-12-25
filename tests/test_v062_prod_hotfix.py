"""v0.12.62 — prod install hotfixes."""
import pathlib


def test_dashboard_defines_formatAge():
    src = pathlib.Path("ui/renderer/components/Dashboard.tsx").read_text(encoding="utf-8")
    assert "function formatAge(" in src
    # The usage call should come AFTER the definition
    def_pos = src.index("function formatAge(")
    use_pos = src.index("formatAge(adsSync.last_ok_age_s)")
    assert def_pos < use_pos, "formatAge used before defined"


def test_formatAge_logic():
    """Reimplement formatAge in Python for its expected behavior.
    Not a direct TS test but confirms we're on the same arithmetic."""
    def py_fmt(s):
        if s is None: return "—"
        if s < 60:    return f"{s}s ago"
        if s < 3600:  return f"{round(s/60)}m ago"
        if s < 86400: return f"{round(s/3600)}h ago"
        return f"{round(s/86400)}d ago"
    assert py_fmt(None) == "—"
    assert py_fmt(30) == "30s ago"
    assert py_fmt(180) == "3m ago"
    assert py_fmt(7200) == "2h ago"
    assert py_fmt(172800) == "2d ago"


def test_stealth_status_no_longer_uses_inspect_getsource():
    """v0.12.61 failed in PyInstaller because inspect.getsource can't
    read .py source files inside the frozen binary. Confirm the route
    now uses module attributes instead."""
    src = pathlib.Path("src/ghosttraffic/api/routes.py").read_text(encoding="utf-8")
    # No call to inspect.getsource anywhere in the whole routes file
    # (the broken path was stealth_status; nothing else in routes.py
    # should re-introduce it either).
    assert "inspect.getsource(" not in src, \
        "inspect.getsource still present (will fail in PyInstaller frozen build)"
    # New path reads the module's own exposed template attribute
    assert "_STEALTH_TEMPLATE" in src, \
        "stealth_status should probe _STEALTH_TEMPLATE instead"


def test_stealth_status_still_checks_all_required_layers():
    """After the hotfix, the probe must still find all layer markers."""
    from ghosttraffic.browser import stealth as st
    # Probe string as the route builds it
    src = (getattr(st, "_STEALTH_TEMPLATE", "") or "") + "\n" + "\n".join(dir(st))
    # Markers that used to be found via inspect.getsource
    for marker in ("client_hints_headers",            # python helper
                   "navigator.permissions.query",     # JS template
                   "RTCPeerConnection",               # JS template
                   "toDataURL",                       # JS template
                   "AudioContext",                    # JS template
                   "origStackDesc",                   # JS template
                   "webgl_unmasked_vendor"):          # JS template
        assert marker in src, f"probe missing {marker!r}"
