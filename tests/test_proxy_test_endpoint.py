"""Test Connection endpoint smoke."""
import os, tempfile


def test_unknown_provider_returns_error(monkeypatch):
    home = tempfile.mkdtemp(prefix="gt_tp_")
    monkeypatch.setenv("GT_HOME", home)
    from fastapi.testclient import TestClient
    from ghosttraffic.api.server import app
    from ghosttraffic.security.auth import api_token
    with TestClient(app, base_url="http://127.0.0.1") as c:
        h = {"X-GT-Token": api_token()}
        r = c.post("/settings/test-proxy",
                   headers=h,
                   json={"provider": "madeup", "country": "US"})
        assert r.status_code == 200
        body = r.json()
        assert body["ok"] is False
        assert "unknown provider" in body["error"].lower()


def test_smartproxy_missing_creds_reports_cleanly(monkeypatch):
    home = tempfile.mkdtemp(prefix="gt_tp_")
    monkeypatch.setenv("GT_HOME", home)
    monkeypatch.delenv("SMARTPROXY_USERNAME", raising=False)
    monkeypatch.delenv("SMARTPROXY_PASSWORD", raising=False)
    from fastapi.testclient import TestClient
    from ghosttraffic.api.server import app
    from ghosttraffic.security.auth import api_token
    with TestClient(app, base_url="http://127.0.0.1") as c:
        h = {"X-GT-Token": api_token()}
        r = c.post("/settings/test-proxy",
                   headers=h,
                   json={"provider": "smartproxy", "country": "US"})
        assert r.status_code == 200
        body = r.json()
        # Either mint fails (no creds) or probe fails (no network).
        # Both are "ok": False. We just need a clear error string.
        assert body["ok"] is False
        assert "error" in body or "issues" in body
