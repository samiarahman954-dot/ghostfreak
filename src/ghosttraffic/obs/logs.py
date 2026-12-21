from __future__ import annotations

import asyncio
import collections
import json
import logging
import time
from typing import Any


class LogBus:
    """In-process pub-sub for a bounded log tail. Subscribers get live events
    as asyncio.Queues; a ring-buffered history lets late joiners catch up."""

    def __init__(self, history: int = 500) -> None:
        self._history: collections.deque = collections.deque(maxlen=history)
        self._subs: set[asyncio.Queue] = set()
        self._lock = asyncio.Lock()

    def publish(self, record: dict[str, Any]) -> None:
        record.setdefault("ts", time.time())
        self._history.append(record)
        for q in list(self._subs):
            try:
                q.put_nowait(record)
            except asyncio.QueueFull:
                pass

    async def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=200)
        async with self._lock:
            # Replay history first
            for rec in list(self._history):
                try:
                    q.put_nowait(rec)
                except asyncio.QueueFull:
                    break
            self._subs.add(q)
        return q

    async def unsubscribe(self, q: asyncio.Queue) -> None:
        async with self._lock:
            self._subs.discard(q)

    def snapshot(self, limit: int = 500) -> list[dict[str, Any]]:
        return list(self._history)[-limit:]


log_bus = LogBus()


class LogBusHandler(logging.Handler):
    """Attach to the root logger so every log line also hits the bus."""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            log_bus.publish({
                "ts": record.created,
                "level": record.levelname,
                "logger": record.name,
                "msg": record.getMessage(),
            })
        except Exception:
            pass


def install_handler(level: str = "INFO") -> None:
    root = logging.getLogger()
    for h in root.handlers:
        if isinstance(h, LogBusHandler):
            return
    h = LogBusHandler(level=getattr(logging, level.upper(), logging.INFO))
    root.addHandler(h)
