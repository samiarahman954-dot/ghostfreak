from __future__ import annotations

import json
import time
import uuid
from dataclasses import asdict, dataclass

from ghosttraffic.proxies.store import _make_client


@dataclass
class Job:
    id: str
    campaign_id: str
    due_epoch: float
    country: str | None = None
    device_type: str | None = None


class JobQueue:
    KEY_PENDING = "gt:jobs:pending"
    KEY_INFLIGHT = "gt:jobs:inflight"
    KEY_DONE = "gt:jobs:done"

    def __init__(self, client=None) -> None:
        self.r = client or _make_client()

    def enqueue(self, job: Job) -> None:
        self.r.zadd(self.KEY_PENDING, {json.dumps(asdict(job)): job.due_epoch})

    def enqueue_many(self, jobs: list[Job]) -> int:
        if not jobs:
            return 0
        mapping = {json.dumps(asdict(j)): j.due_epoch for j in jobs}
        return self.r.zadd(self.KEY_PENDING, mapping) or 0

    def pop_due(self, now: float | None = None) -> Job | None:
        now = now if now is not None else time.time()
        lua = """
        local items = redis.call('ZRANGEBYSCORE', KEYS[1], '-inf', ARGV[1], 'LIMIT', 0, 1)
        if #items == 0 then return nil end
        redis.call('ZREM', KEYS[1], items[1])
        redis.call('HSET', KEYS[2], items[1], ARGV[2])
        return items[1]
        """
        try:
            res = self.r.eval(lua, 2, self.KEY_PENDING, self.KEY_INFLIGHT,
                              str(now), str(now))
        except Exception:
            res = None
        if not res:
            return None
        payload = json.loads(res)
        return Job(**payload)

    def ack(self, job: Job, *, success: bool) -> None:
        raw = json.dumps(asdict(job))
        # v0.12.107 — only count the ack if we were actually holding the
        # inflight row. If reclaim_stale moved it back to pending while
        # the original worker finished, both workers would ack and the
        # done.ok counter would double. hdel returns the number of
        # fields removed; 0 means somebody already acked (or reclaimed).
        try:
            removed = self.r.hdel(self.KEY_INFLIGHT, raw)
        except Exception:
            removed = 0
        if not removed:
            return
        pipe = self.r.pipeline()
        pipe.hincrby(self.KEY_DONE, "ok" if success else "err", 1)
        pipe.expire(self.KEY_DONE, 86400 * 7)
        pipe.execute()

    def reclaim_stale(self, max_age_seconds: int = 1800) -> int:
        now = time.time()
        try:
            inflight = self.r.hgetall(self.KEY_INFLIGHT)
        except Exception:
            return 0
        reclaimed = 0
        for raw, started_at in inflight.items():
            if (now - float(started_at)) > max_age_seconds:
                pipe = self.r.pipeline()
                pipe.hdel(self.KEY_INFLIGHT, raw)
                pipe.zadd(self.KEY_PENDING, {raw: now})
                pipe.execute()
                reclaimed += 1
        return reclaimed

    def stats(self) -> dict[str, int]:
        try:
            pending = self.r.zcard(self.KEY_PENDING)
            inflight = self.r.hlen(self.KEY_INFLIGHT)
            done = self.r.hgetall(self.KEY_DONE)
            return {"pending": pending, "inflight": inflight,
                    "ok": int(done.get("ok", 0)), "err": int(done.get("err", 0))}
        except Exception:
            return {"pending": 0, "inflight": 0, "ok": 0, "err": 0}

    def purge(self) -> None:
        self.r.delete(self.KEY_PENDING, self.KEY_INFLIGHT, self.KEY_DONE)


def new_job(campaign_id: str, due_epoch: float,
             country: str | None = None,
             device_type: str | None = None) -> Job:
    return Job(id=uuid.uuid4().hex, campaign_id=campaign_id,
                due_epoch=due_epoch, country=country, device_type=device_type)
