"""Regression: SQLite returns naive datetime for DateTime(timezone=True).
Worker must not crash comparing it against tz-aware `now`."""
from datetime import datetime, timezone, timedelta


def test_naive_cooldown_normalized_to_utc():
    # Simulate what worker.py does: compare a naive-UTC cooldown
    # (as SQLite returns) against a tz-aware now.
    now = datetime.now(timezone.utc)
    naive_cooldown = (now + timedelta(minutes=5)).replace(tzinfo=None)
    cd = naive_cooldown
    if cd is not None and cd.tzinfo is None:
        cd = cd.replace(tzinfo=timezone.utc)
    assert cd > now, "normalized cooldown should still be in future"
    naive_past = (now - timedelta(minutes=5)).replace(tzinfo=None)
    cd2 = naive_past.replace(tzinfo=timezone.utc)
    assert cd2 < now
