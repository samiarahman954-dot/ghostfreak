"""Flow Verification endpoint smoke."""
from __future__ import annotations

import os
import tempfile


def test_flow_verify_returns_structured_report(monkeypatch):
    home = tempfile.mkdtemp(prefix="gt_flow_")
    monkeypatch.setenv("GT_HOME", home)
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from ghosttraffic.db.models import Base
    from ghosttraffic.config import settings as _cfg
    import ghosttraffic.db.session as _dbs
    monkeypatch.setattr(_cfg, "database_url", f"sqlite:///{home}/f.db")
    _dbs._engine = create_engine(_cfg.database_url, future=True)
    _dbs._SessionFactory = sessionmaker(bind=_dbs._engine,
                                         autoflush=False,
                                         expire_on_commit=False)
    Base.metadata.create_all(_dbs._engine)
    from fastapi.testclient import TestClient
    from ghosttraffic.api.server import app
    from ghosttraffic.security.auth import api_token
    with TestClient(app, base_url="http://127.0.0.1") as c:
        headers = {"X-GT-Token": api_token()}
        r = c.get("/flow/verify", headers=headers)
        assert r.status_code == 200, r.text
        body = r.json()
        for k in ("score", "status", "findings", "warnings",
                   "highlights", "profile_pool", "sessions_last_24h"):
            assert k in body, f"missing {k}"
        # Fresh DB: no sessions → degraded
        assert body["status"] in ("healthy", "degraded", "critical")
        # Recent endpoint also returns
        r2 = c.get("/flow/recent-sessions?limit=5", headers=headers)
        assert r2.status_code == 200
        assert isinstance(r2.json()["items"], list)


def test_flow_detection_signals_match_patterns():
    from ghosttraffic.api.flow import _detection_signals
    assert "captcha_shown" in _detection_signals("hit a CAPTCHA page")
    assert "cloudflare_challenge" in _detection_signals(
        "Cloudflare bot management challenge")
    assert "http_403_forbidden" in _detection_signals("Got HTTP 403")
    assert "rate_limited" in _detection_signals("429 Too Many Requests")
    assert "ip_blocked" in _detection_signals("IP blacklisted by site")
    assert _detection_signals(None) == []
    assert _detection_signals("something unrelated") == []
