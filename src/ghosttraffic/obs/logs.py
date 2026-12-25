from __future__ import annotations

import asyncio
import collections
import json
import logging
import re
import time
from typing import Any


# v0.12.56: strip common credential patterns from log lines before they
# land in the bus (and thus the Debug tab / Logs tab / debug_errors
# endpoint). Exception messages and tracebacks sometimes embed
# credentials — e.g. a 407 error can echo back the proxy URL
# including user:pass. Redacting here keeps those out of the UI and
# out of support bundles.
_SECRET_PATTERNS = [
    # proxy URLs: user:pass@host
    (re.compile(r"(https?://)([^:/\s]+):([^@/\s]+)@", re.I),
     r"\1***:***@"),
    # Authorization: Bearer <token>
    (re.compile(r"(authorization\s*[:=]\s*(?:bearer\s+)?)([\w\-\.=/+]{16,})",
                re.I),
     r"\1***"),
    # API key headers (xi-api-key, x-api-key, api-key, auth)
    (re.compile(r"((?:xi-|x-)?api[_-]?key\s*[:=]\s*)['\"]?([\w\-\.=/+]{16,})",
                re.I),
     r"\1***"),
    # generic KEY=value where KEY contains SECRET/TOKEN/PASSWORD
    (re.compile(r"((?:secret|token|password|passwd|apikey|api_key)"
                r"\s*[=:]\s*)['\"]?([^\s'\"]{8,})",
                re.I),
     r"\1***"),
]


def _redact(msg: str) -> str:
    """Scrub credential patterns from a single log message.
    Idempotent — already-redacted strings pass through unchanged."""
    if not msg or "***" in msg and len(msg) < 200:
        # already scrubbed or too short to matter
        pass
    for pat, repl in _SECRET_PATTERNS:
        try:
            msg = pat.sub(repl, msg)
        except Exception:
            # Regex failure must never break logging.
            continue
    return msg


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
                "msg": _redact(record.getMessage()),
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
