"""v0.12.78 — full leak-guard scan tests."""
import asyncio
import os
import pathlib


def test_full_scan_module_present():
    p = pathlib.Path("src/ghosttraffic/audit/full_scan.py")
    assert p.exists()
    body = p.read_text(encoding="utf-8")
    assert "async def run_full_scan" in body
    assert "CheckResult" in body


def test_full_scan_runs_without_env():
    """Scan must run even without proxy creds — just report fail."""
    from ghosttraffic.audit.full_scan import run_full_scan

    # Strip creds temporarily
    old_u = os.environ.pop("SMARTPROXY_USERNAME", None)
    old_p = os.environ.pop("SMARTPROXY_PASSWORD", None)
    try:
        report = asyncio.run(run_full_scan())
        assert "verdict" in report
        assert "checks" in report
        assert "passed" in report
        assert "failed" in report
        assert "elapsed_ms" in report
        # env_config check should FAIL without creds
        env = next((c for c in report["checks"] if c["name"] == "env_config"), None)
        assert env is not None
        assert env["status"] == "fail"
    finally:
        if old_u: os.environ["SMARTPROXY_USERNAME"] = old_u
        if old_p: os.environ["SMARTPROXY_PASSWORD"] = old_p


def test_scan_route_registered():
    body = pathlib.Path("src/ghosttraffic/api/routes.py").read_text(encoding="utf-8")
    assert '/audit/full-scan' in body
    assert "async def audit_full_scan" in body


def test_cron_job_registered():
    body = pathlib.Path("src/ghosttraffic/api/server.py").read_text(encoding="utf-8")
    assert "job_leak_guard" in body
    assert '"leak_guard_scan"' in body


def test_maintenance_job_defined():
    body = pathlib.Path("src/ghosttraffic/scheduler/maintenance.py").read_text(encoding="utf-8")
    assert "async def job_leak_guard" in body
    assert "run_full_scan" in body


def test_ui_wiring():
    api = pathlib.Path("ui/renderer/api.ts").read_text(encoding="utf-8")
    assert "fullLeakScan" in api
    flow = pathlib.Path("ui/renderer/components/Flow.tsx").read_text(encoding="utf-8")
    assert "Run Full Leak Guard" in flow
    assert "runLeakScan" in flow
    assert "scanReport" in flow


def test_verdict_values():
    """Verdict must be one of pass/warn/fail."""
    from ghosttraffic.audit.full_scan import run_full_scan
    report = asyncio.run(run_full_scan())
    assert report["verdict"] in ("pass", "warn", "fail")
