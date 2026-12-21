from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(monkeypatch, tmp_path):
    # Isolate every postback test from a leaked env + keep DB in tmp.
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/pb.db")
    monkeypatch.delenv("GT_POSTBACK_SECRET", raising=False)
    monkeypatch.setenv("GT_DISABLE_AUTH", "1")

    import importlib
    import ghosttraffic.config as cfg
    importlib.reload(cfg)
    import ghosttraffic.db.session as sess
    importlib.reload(sess)
    import ghosttraffic.postback.receiver as recv
    importlib.reload(recv)
    import ghosttraffic.api.server as srv
    importlib.reload(srv)
    return TestClient(srv.app)


def test_schema_parses_payout_variants():
    from ghosttraffic.postback.schema import PostbackEvent
    e = PostbackEvent.from_query("cid1", {"payout": "0.123", "status": "approved"})
    assert e.payout_usd == pytest.approx(0.123)
    assert e.status == "approved"

    e2 = PostbackEvent.from_query("cid1", {"sum": "1.50", "subid": "abc"})
    assert e2.payout_usd == 1.50
    assert e2.click_id == "abc"

    e3 = PostbackEvent.from_query("cid1", {"revenue": "not-a-number"})
    assert e3.payout_usd == 0.0


def test_unsigned_postback_accepts(client):
    r = client.get("/postback/mycamp?payout=0.5&status=approved&subid=x1&country=us")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["campaign"] == "mycamp"
    assert body["status"] == "approved"


def test_signed_postback_rejects_bad_sig(client, monkeypatch):
    monkeypatch.setenv("GT_POSTBACK_SECRET", "topsecret")
    import importlib
    import ghosttraffic.postback.receiver as recv
    importlib.reload(recv)
    import ghosttraffic.api.server as srv
    importlib.reload(srv)
    c = TestClient(srv.app)

    r = c.get("/postback/mycamp?payout=1.0&status=approved&sig=wrong")
    assert r.status_code == 401


def test_signed_postback_accepts_correct_sig(client, monkeypatch):
    monkeypatch.setenv("GT_POSTBACK_SECRET", "topsecret")
    import importlib
    import ghosttraffic.postback.receiver as recv
    importlib.reload(recv)
    sig = recv.expected_secret_for("mycamp")

    import ghosttraffic.api.server as srv
    importlib.reload(srv)
    c = TestClient(srv.app)

    r = c.get(f"/postback/mycamp?payout=1.0&status=approved&sig={sig}")
    assert r.status_code == 200
    assert r.json()["status"] == "approved"


def test_postback_updates_metrics(client):
    client.get("/postback/cmA?payout=0.25&status=approved&country=us")
    client.get("/postback/cmA?payout=0.25&status=approved&country=us")
    client.get("/postback/cmA?payout=0&status=rejected&country=de")

    import ghosttraffic.postback.receiver as recv
    rendered = recv.dump_registry_for_tests()
    assert 'gt_postback_hits_total{campaign="cmA",status="approved"} 2' in rendered
    assert 'gt_postback_hits_total{campaign="cmA",status="rejected"} 1' in rendered
    # 2 x $0.25 = $0.50 = 50 cents
    assert 'gt_postback_revenue_cents{campaign="cmA",geo="US"} 50' in rendered
