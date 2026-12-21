from __future__ import annotations

import asyncio

from ghosttraffic.obs.logs import LogBus


async def _run():
    bus = LogBus(history=10)
    bus.publish({"level": "INFO", "msg": "hello 1"})
    bus.publish({"level": "INFO", "msg": "hello 2"})
    q = await bus.subscribe()
    # history replay must land first
    first = await q.get()
    assert first["msg"] == "hello 1"
    second = await q.get()
    assert second["msg"] == "hello 2"
    # new publish reaches the subscriber
    bus.publish({"level": "WARN", "msg": "hello 3"})
    third = await asyncio.wait_for(q.get(), timeout=1.0)
    assert third["msg"] == "hello 3"
    await bus.unsubscribe(q)


def test_logbus():
    asyncio.run(_run())


def test_history_bounded():
    bus = LogBus(history=3)
    for i in range(10):
        bus.publish({"msg": f"m{i}"})
    snap = bus.snapshot()
    assert [r["msg"] for r in snap] == ["m7", "m8", "m9"]
