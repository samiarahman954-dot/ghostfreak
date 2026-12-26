"""v0.12.106 — weekly report cutoff must be tz-aware.

ProfileSession.started_at uses DateTime(timezone=True) in models.py.
Comparing it against a naive datetime.utcnow() raises:
  TypeError: can't compare offset-naive and offset-aware datetimes

Chef hit this exact error in an earlier run. v106 pins the cutoff
to datetime.now(timezone.utc).
"""
import pathlib


def test_maintenance_cutoff_is_tz_aware():
    body = pathlib.Path(
        "src/ghosttraffic/scheduler/maintenance.py").read_text()
    # Must NOT compare naive utcnow() against tz-aware started_at
    assert "datetime.now(timezone.utc)" in body, (
        "maintenance.py must use tz-aware datetime for DB comparisons")


def test_no_naive_utcnow_in_db_critical_paths():
    """Any utcnow() used in a comparison against a tz-aware DB column
    will crash. Ensure no critical scheduler/maintenance files have
    naive utcnow() patterns near DB filter calls."""
    body = pathlib.Path(
        "src/ghosttraffic/scheduler/maintenance.py").read_text()
    # There should be no `datetime.utcnow()` in maintenance.py anymore
    assert "datetime.utcnow()" not in body, (
        "maintenance.py must not use naive utcnow() when filtering DB")


def test_portability_utcnow_ok_as_string():
    """portability.py uses utcnow() only for ISO-string export, not
    for DB comparison. That's safe."""
    body = pathlib.Path("src/ghosttraffic/api/portability.py").read_text()
    if "datetime.utcnow()" in body:
        # Must be used only for .isoformat() or stringification
        lines = body.split("\n")
        for ln in lines:
            if "datetime.utcnow()" in ln:
                assert ".isoformat" in ln or "str(" in ln, (
                    f"utcnow() in non-string context: {ln.strip()}")
