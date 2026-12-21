from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from ghosttraffic.metrics.guard import evaluate


def _snap(**kw):
    base = dict(
        id=uuid.uuid4(),
        captured_at=datetime.now(timezone.utc),
        source="adsterra",
        campaign_id="x",
        placement_id="p",
        country="US",
        impressions=0, clicks=0, cpm=0.0, cpc=0.0, ctr=0.0,
        revenue=0.0, ivt_flagged=False, raw={},
    )
    base.update(kw)
    return SimpleNamespace(**base)


def test_no_data():
    d = evaluate([])
    assert d.paused is False and d.throttle == 1.0
    assert "no_data" in d.reasons


def test_ivt_pauses():
    snaps = [_snap(impressions=1000, clicks=5, ctr=0.005, ivt_flagged=True)]
    d = evaluate(snaps)
    assert d.paused is True and "ivt_flagged" in d.reasons


def test_high_ctr_pauses():
    snaps = [_snap(impressions=2000, clicks=200, ctr=0.10)]
    d = evaluate(snaps)
    assert d.paused is True
    assert any("ctr_too_high" in r for r in d.reasons)


def test_ctr_warn_throttles():
    snaps = [_snap(impressions=2000, clicks=100, ctr=0.05)]
    d = evaluate(snaps)
    assert d.paused is False
    assert d.throttle <= 0.5


def test_cpm_drop_throttles():
    now = datetime.now(timezone.utc)
    snaps = []
    for i in range(6):
        snaps.append(_snap(impressions=1000, ctr=0.01, cpm=2.0,
                           captured_at=now - timedelta(minutes=60 - i*5)))
    for i in range(6):
        snaps.append(_snap(impressions=1000, ctr=0.01, cpm=0.2,
                           captured_at=now - timedelta(minutes=30 - i*5)))
    d = evaluate(snaps)
    assert d.throttle <= 0.3
    assert any("cpm_drop" in r for r in d.reasons)


def test_geo_concentration_throttles():
    now = datetime.now(timezone.utc)
    snaps = [_snap(impressions=600, country="US", captured_at=now)]
    snaps += [_snap(impressions=10, country="GB", captured_at=now)]
    d = evaluate(snaps)
    assert d.throttle <= 0.6
    assert "geo_concentration" in d.reasons
