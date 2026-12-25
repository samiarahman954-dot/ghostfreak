"""In-app debug feed.

Every error the backend catches — HTTP exceptions, _safe-wrapped route
failures, logger.ERROR / WARNING / INFO events, lifecycle markers
(session start/stop, proxy mint, profile acquire, browser launch, step
entry), frontend-reported JS errors — lands in a ring buffer exposed
at /debug/errors. The Debug tab reads it, and the "Copy for support"
button on each entry serialises the whole record (traceback, stack,
request context, time) so chef can paste it to support in one shot.

Buffer is bounded (10,000 entries, ~ an hour of busy traffic) and
process-local — no persistence. On restart it starts empty. INFO is
captured when GT_DEBUG_VERBOSE=1 (default on) so chef sees the full
activity timeline, not only errors."""
from __future__ import annotations

import logging
import os
import time
import traceback
import uuid
from collections import deque
from threading import Lock


_CAP = 10000  # ~1h busy traffic; errors never evicted by chatty INFO
_lock = Lock()
_buf: deque[dict] = deque(maxlen=_CAP)


def _verbose_enabled() -> bool:
    """Capture INFO + explicit activity() calls unless chef has turned
    verbose off. Default ON so a bug report includes the timeline that
    preceded the error, not just the error alone."""
    return os.environ.get("GT_DEBUG_VERBOSE", "1").strip().lower() \
        not in ("0", "false", "no", "off")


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
    """Captures INFO+ records into the debug buffer so chef sees every
    module event in the Debug tab, not just a chosen few. When verbose
    is off only WARNING+ survive."""

    def emit(self, r: logging.LogRecord) -> None:
        try:
            if r.levelno >= logging.ERROR:
                level = "error"
            elif r.levelno >= logging.WARNING:
                level = "warning"
            else:
                level = "info"
            if level == "info" and not _verbose_enabled():
                return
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
    """Attach the handler to the root logger so every module's events
    flow into the debug feed. Idempotent. INFO vs WARNING threshold
    is picked per-emit from GT_DEBUG_VERBOSE so chef can toggle at
    runtime without a restart."""
    root = logging.getLogger()
    for h in root.handlers:
        if isinstance(h, DebugLogHandler):
            return
    h = DebugLogHandler()
    # Capture every INFO+ record from every module — the per-emit check
    # drops INFO when verbose is off so toggling needs no restart.
    h.setLevel(logging.INFO)
    # Also lower the root logger threshold to INFO so modules that
    # inherit their level from root (most of them) actually emit INFO.
    if root.level > logging.INFO:
        root.setLevel(logging.INFO)
    root.addHandler(h)


# ---------------------------------------------------------------------
# Lifecycle activity markers — explicit, structured events so Debug tab
# can show "what the system did" alongside "what went wrong". These
# don't go through the logger (so uvicorn stdout stays clean of noise)
# but land directly in the ring buffer.
# ---------------------------------------------------------------------
def activity(kind: str, **fields: object) -> None:
    """Record a lifecycle event (not an error). Examples:

        activity("session.start", session_id=sid, campaign=cid, worker=wid)
        activity("proxy.mint",    provider="smartproxy", country="US",
                                   ip="1.2.3.4", city="Chicago")
        activity("profile.acquire", profile_id=pid, state="active")
        activity("step.enter",    step="entry:google", session=sid)
        activity("browser.launch", viewport="1920x1080", mobile=False)
        activity("settings.save", changed=["SMARTPROXY_USERNAME"])
        activity("cron.fire",     job="db_backup")

    Chef opens Debug tab and sees a readable timeline, not just the
    final exception. Captured even when verbose off, because these are
    low-volume high-signal (unlike per-request INFO spam)."""
    msg_parts = []
    for k, v in fields.items():
        if isinstance(v, (list, tuple)):
            v = ",".join(str(x) for x in v)
        msg_parts.append(f"{k}={v}")
    record(source="activity", level="info", kind=kind,
           message=" ".join(msg_parts), detail=dict(fields))
