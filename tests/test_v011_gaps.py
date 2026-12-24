"""Regression tests for v0.11.0 gap-closing modules."""
from __future__ import annotations

import asyncio
import tempfile
from datetime import datetime, timedelta

import pytest

from ghosttraffic.scheduler.cron import CronRunner
from ghosttraffic.scheduler.rate_limiter import DomainRateLimiter
from ghosttraffic.browser.cookie_warmup import pick_warmup_sites
from ghosttraffic.profiles.aging import (
    synthesize_history, seed_if_needed,
)


class _FakeProfile:
    def __init__(self, *, created_at, interests, seed_history=None):
        self.created_at = created_at
        self.interests = interests
        self.seed_history = seed_history
        self.id = "p" * 32
        self.state = "nursery"


# ─── cron runner ────────────────────────────────────────────────────
def test_cron_registers_jobs():
    r = CronRunner()
    r.register("a", 60, lambda: None)
    r.register("b", 300, lambda: None)
    assert [j.name for j in r.jobs] == ["a", "b"]
    assert [j.interval_seconds for j in r.jobs] == [60, 300]


def test_cron_start_and_stop_idempotent():
    r = CronRunner()

    async def _fire():
        return

    r.register("test", 10, _fire)

    async def _run():
        await r.start()
        # Second start is a no-op (already running)
        await r.start()
        await asyncio.sleep(0.1)
        await r.stop()

    asyncio.run(_run())


# ─── rate limiter ────────────────────────────────────────────────────
def test_rate_limiter_allows_under_limit():
    lim = DomainRateLimiter()

    async def _run():
        for _ in range(5):
            await lim.acquire("https://example.com/")
        snap = lim.snapshot()
        assert snap["example.com"]["requests_last_60s"] == 5

    asyncio.run(_run())


def test_rate_limiter_per_host_isolation():
    lim = DomainRateLimiter()

    async def _run():
        await lim.acquire("https://a.com/x")
        await lim.acquire("https://a.com/y")
        await lim.acquire("https://b.com/z")
        snap = lim.snapshot()
        assert snap["a.com"]["requests_last_60s"] == 2
        assert snap["b.com"]["requests_last_60s"] == 1

    asyncio.run(_run())


def test_rate_limiter_ignores_schemeless_urls():
    lim = DomainRateLimiter()

    async def _run():
        # No crash on garbage
        await lim.acquire("not-a-url")
        assert lim.snapshot() == {}

    asyncio.run(_run())


# ─── cookie warmup ───────────────────────────────────────────────────
def test_pick_warmup_sites_returns_requested_count():
    sites = pick_warmup_sites("US", n=2)
    assert len(sites) == 2
    assert all(s.startswith("https://") for s in sites)


def test_pick_warmup_sites_fallback_unknown_country():
    sites = pick_warmup_sites("XX", n=2)
    assert len(sites) >= 1
    assert all(s.startswith("https://") for s in sites)


def test_pick_warmup_sites_bounded_by_pool_size():
    # Request more than the pool, get clamped, no crash
    sites = pick_warmup_sites("US", n=20)
    assert 1 <= len(sites) <= 4


# ─── nursery aging ───────────────────────────────────────────────────
def test_synthesize_history_shape():
    h = synthesize_history(["tech", "finance"], count=25)
    assert len(h) == 25
    for e in h:
        assert "site" in e
        assert "visited_at" in e
        assert "duration_s" in e
        assert 8 <= e["duration_s"] <= 240


def test_synthesize_history_default_count_range():
    h = synthesize_history(["tech"])
    assert 20 <= len(h) <= 50


def test_synthesize_history_with_no_interests_uses_news():
    h = synthesize_history([], count=5)
    assert len(h) == 5


def test_seed_if_needed_skips_existing():
    p = _FakeProfile(
        created_at=datetime.now() - timedelta(days=3),
        interests=["tech"],
        seed_history=[{"site": "already-seeded.com",
                       "visited_at": "2024-01-01T00:00:00",
                       "duration_s": 10}],
    )
    assert seed_if_needed(p) is False


def test_seed_if_needed_skips_too_young():
    p = _FakeProfile(
        created_at=datetime.now() - timedelta(hours=1),
        interests=["tech"],
    )
    assert seed_if_needed(p) is False
    assert p.seed_history is None


def test_seed_if_needed_seeds_eligible():
    p = _FakeProfile(
        created_at=datetime.now() - timedelta(days=2),
        interests=["finance"],
    )
    assert seed_if_needed(p) is True
    assert p.seed_history is not None
    assert len(p.seed_history) >= 20


# ─── db backup ───────────────────────────────────────────────────────
def test_db_backup_non_sqlite_noop(monkeypatch):
    # Patch the predicate directly: another test earlier in the suite
    # may have mutated cfg.settings.database_url back to a sqlite URL
    # without using monkeypatch, so setattr on the shared singleton
    # isn't reliable. _is_sqlite is the only thing make_backup reads.
    from ghosttraffic.db import backup as bk
    monkeypatch.setattr(bk, "_is_sqlite", lambda: False)
    assert bk.make_backup() is None


def test_db_backup_list_returns_list():
    from ghosttraffic.db.backup import list_backups
    out = list_backups()
    assert isinstance(out, list)
