from __future__ import annotations

import json
import time

try:
    import redis
    _HAVE_REDIS = True
except Exception:
    _HAVE_REDIS = False

from ghosttraffic.config import settings


class _InMemoryStore:
    """Fallback when Redis isn't running — single-process only."""
    def __init__(self) -> None:
        self._kv: dict[str, tuple[str, float]] = {}
        self._h: dict[str, dict[str, int]] = {}

    def _exp_check(self, key: str) -> str | None:
        v = self._kv.get(key)
        if not v:
            return None
        val, exp = v
        if exp and time.time() > exp:
            del self._kv[key]
            return None
        return val

    def get(self, k: str) -> str | None: return self._exp_check(k)
    def set(self, k: str, v: str, ex: int | None = None) -> None:
        self._kv[k] = (v, time.time() + ex if ex else 0)
    def delete(self, *keys: str) -> None:
        for k in keys: self._kv.pop(k, None)
    def hincrby(self, h: str, f: str, n: int = 1) -> int:
        self._h.setdefault(h, {})
        self._h[h][f] = self._h[h].get(f, 0) + n
        return self._h[h][f]
    def hgetall(self, h: str) -> dict[str, str]:
        return {k: str(v) for k, v in self._h.get(h, {}).items()}
    def expire(self, h: str, _ttl: int) -> None: pass
    def pipeline(self): return _Pipe(self)
    def zadd(self, key: str, mapping: dict) -> int:
        self._kv.setdefault(key, (json.dumps({}), 0))
        current = json.loads(self._kv[key][0]) if self._kv[key][0] else {}
        current.update({k: float(v) for k, v in mapping.items()})
        self._kv[key] = (json.dumps(current), 0)
        return len(mapping)
    def zcard(self, key: str) -> int:
        v = self._kv.get(key)
        if not v: return 0
        return len(json.loads(v[0]))
    def hlen(self, h: str) -> int: return len(self._h.get(h, {}))
    def hdel(self, h: str, *fields: str) -> int:
        if h not in self._h: return 0
        n = 0
        for f in fields:
            if f in self._h[h]:
                del self._h[h][f]; n += 1
        return n
    def hset(self, h: str, field: str, value: str) -> int:
        self._h.setdefault(h, {})
        self._h[h][field] = value
        return 1
    def eval(self, script: str, numkeys: int, *args):
        # emulate the pop_due Lua script
        if "ZRANGEBYSCORE" in script:
            pending_key, inflight_key = args[0], args[1]
            now = float(args[2])
            v = self._kv.get(pending_key)
            if not v: return None
            z = json.loads(v[0])
            for member, score in z.items():
                if float(score) <= now:
                    del z[member]
                    self._kv[pending_key] = (json.dumps(z), 0)
                    self._h.setdefault(inflight_key, {})
                    self._h[inflight_key][member] = str(now)
                    return member
            return None
        return None


class _Pipe:
    def __init__(self, store): self.store = store; self.ops = []
    def hdel(self, h, f): self.ops.append(("hdel", h, f)); return self
    def hincrby(self, h, f, n=1): self.ops.append(("hincrby", h, f, n)); return self
    def expire(self, h, ttl): self.ops.append(("expire", h, ttl)); return self
    def hset(self, h, f, v): self.ops.append(("hset", h, f, v)); return self
    def zadd(self, k, m): self.ops.append(("zadd", k, m)); return self
    def execute(self):
        for op in self.ops:
            getattr(self.store, op[0])(*op[1:])
        self.ops = []


_INMEMORY_SINGLETON: _InMemoryStore | None = None


def _inmemory() -> _InMemoryStore:
    """Return the per-process fallback store. MUST be a singleton — otherwise
    each caller (planner, worker, API handler) gets its own in-memory dict
    and the worker pool polls an empty queue while the planner thinks jobs
    are enqueued. That was the "Start is lit but pending stays 0" bug."""
    global _INMEMORY_SINGLETON
    if _INMEMORY_SINGLETON is None:
        _INMEMORY_SINGLETON = _InMemoryStore()
    return _INMEMORY_SINGLETON


def _make_client():
    if not _HAVE_REDIS:
        return _inmemory()
    try:
        c = redis.Redis.from_url(settings.redis_url, decode_responses=True,
                                   socket_connect_timeout=1.0)
        c.ping()
        return c
    except Exception:
        return _inmemory()


class StickyStore:
    PREFIX = "gt:sticky:"

    def __init__(self, client=None) -> None:
        self.r = client or _make_client()

    def _k(self, profile_id: str) -> str:
        return f"{self.PREFIX}{profile_id}"

    def get(self, profile_id: str) -> dict | None:
        raw = self.r.get(self._k(profile_id))
        return json.loads(raw) if raw else None

    def put(self, profile_id: str, data: dict, ttl_seconds: int) -> None:
        self.r.set(self._k(profile_id), json.dumps(data), ex=ttl_seconds)

    def drop(self, profile_id: str) -> None:
        self.r.delete(self._k(profile_id))

    def health_mark(self, endpoint_key: str, ok: bool) -> None:
        base = f"gt:proxy_health:{endpoint_key}"
        field = "ok" if ok else "err"
        pipe = self.r.pipeline()
        pipe.hincrby(base, field, 1)
        pipe.expire(base, 3600)
        pipe.execute()

    def health_read(self, endpoint_key: str) -> tuple[int, int]:
        h = self.r.hgetall(f"gt:proxy_health:{endpoint_key}")
        return int(h.get("ok", 0)), int(h.get("err", 0))
