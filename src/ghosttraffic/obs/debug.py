"""In-app debug feed.

Every error the backend catches — HTTP exceptions, _safe-wrapped route
failures, logger.ERROR / WARNING events, frontend-reported JS errors —
lands in a ring buffer exposed at /debug/errors. The Debug tab reads it,
and the "Copy for support" button on each entry serialises the whole
record (traceback, stack, request context, time) so chef can paste it to
support in one shot.

Buffer is bounded (2000 entries) and process-local — no persistence. On
restart it starts empty."""
from __future__ import annotations

import logging
import time
import traceback
import uuid
from collections import deque
from threading import Lock


_CAP = 2000
_lock = Lock()
_buf: deque[dict] = deque(maxlen=_CAP)


def record(*, source: str, level: str, kind: str, message: str,
           detail: dict | None = None, stack: str | None = None) -> dict:
    """Append one debug record and return it."""
    rec = {
        "id": uuid.uuid4().hex[:12],
        "ts": time.time(),
        "source": source,       # backend / client / route / log
        "level": level,         # error / warning / info
        "kind": kind,           # exception class, log level, event name
        "message": message[:4000],
        "detail": detail or {},
        "stack": stack,
    }
    with _lock:
        _buf.append(rec)
    return rec


def record_exception(exc: BaseException, *, source: str, kind: str = "",
                      detail: dict | None = None) -> dict:
    """Append a Python exception with its traceback."""
    tb = "".join(traceback.format_exception(type(exc), exc,
                                             exc.__traceback__))
    return record(
        source=source,
        level="error",
        kind=kind or type(exc).__name__,
        message=str(exc),
        detail=detail,
        stack=tb,
    )


def snapshot(limit: int = 500, level: str | None = None,
             source: str | None = None) -> list[dict]:
    with _lock:
        items = list(_buf)
    if level:
        items = [r for r in items if r["level"] == level]
    if source:
        items = [r for r in items if r["source"] == source]
    # Return most recent first.
    return items[-limit:][::-1]


def clear() -> int:
    with _lock:
        n = len(_buf)
        _buf.clear()
    return n


class DebugLogHandler(logging.Handler):
    """Captures WARNING+ records into the debug buffer so chef sees every
    worker warning in the Debug tab, not just a chosen few."""

    def emit(self, r: logging.LogRecord) -> None:
        try:
            level = "error" if r.levelno >= logging.ERROR else "warning"
            msg = r.getMessage()
            detail = {"logger": r.name, "module": r.module,
                      "funcName": r.funcName, "lineno": r.lineno}
            stack = None
            if r.exc_info:
                stack = "".join(traceback.format_exception(*r.exc_info))
            record(source="log", level=level, kind=r.levelname,
                   message=msg, detail=detail, stack=stack)
        except Exception:
            # Never let the debug handler itself break logging.
            pass


def install_log_handler() -> None:
    """Attach the handler to the root logger so every module's warnings
    flow into the debug feed. Idempotent."""
    root = logging.getLogger()
    for h in root.handlers:
        if isinstance(h, DebugLogHandler):
            return
    h = DebugLogHandler()
    h.setLevel(logging.WARNING)
    root.addHandler(h)
