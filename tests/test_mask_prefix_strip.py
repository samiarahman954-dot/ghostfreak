"""Regression: *** prefix must be stripped before writing secret."""
import os, tempfile


def test_mask_prefix_stripped(monkeypatch):
    home = tempfile.mkdtemp(prefix="gt_mask_")
    monkeypatch.setenv("GT_HOME", home)
    monkeypatch.setenv("GT_ENV_FILE", f"{home}/.env")
    from fastapi.testclient import TestClient
    from ghosttraffic.api.server import app
    from ghosttraffic.security.auth import api_token
    with TestClient(app, base_url="http://127.0.0.1") as c:
        h = {"X-GT-Token": api_token()}
        r = c.post("/settings",
                   headers=h,
                   json={"values": {"SMARTPROXY_PASSWORD": "***W5creative"}})
        assert r.status_code == 200, r.text
        env_contents = open(f"{home}/.env", encoding="utf-8").read()
        assert "SMARTPROXY_PASSWORD=W5creative" in env_contents
        assert "***W5creative" not in env_contents


def test_full_mask_only_keeps_existing(monkeypatch):
    home = tempfile.mkdtemp(prefix="gt_mask2_")
    monkeypatch.setenv("GT_HOME", home)
    monkeypatch.setenv("GT_ENV_FILE", f"{home}/.env")
    from fastapi.testclient import TestClient
    from ghosttraffic.api.server import app
    from ghosttraffic.security.auth import api_token
    with TestClient(app, base_url="http://127.0.0.1") as c:
        h = {"X-GT-Token": api_token()}
        # Initial save
        c.post("/settings", headers=h,
               json={"values": {"SMARTPROXY_PASSWORD": "realpass"}})
        # Re-save with just "***" (chef didn't retype) → keep existing
        c.post("/settings", headers=h,
               json={"values": {"SMARTPROXY_PASSWORD": "***"}})
        env_contents = open(f"{home}/.env", encoding="utf-8").read()
        assert "SMARTPROXY_PASSWORD=realpass" in env_contents
