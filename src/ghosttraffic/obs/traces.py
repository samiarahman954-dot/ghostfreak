from __future__ import annotations

import json
import logging
import os
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

log = logging.getLogger(__name__)


def trace_root() -> Path:
    # Same rationale as CampaignStore: the frozen build's CWD is Program
    # Files, which is read-only for non-admin users. Fall back to the user
    # data dir so trace writes succeed on a default install.
    for candidate in (os.environ.get("GT_HOME"),
                      os.environ.get("GT_DATA_HOME"),
                      str(Path.home() / ".ghosttraffic")):
        if candidate:
            root = Path(candidate) / "traces"
            break
    else:
        root = Path("./.data/traces")
    root.mkdir(parents=True, exist_ok=True)
    return root


class TraceRecorder:
    """Per-session trace: step timeline + screenshot on failure + HAR trace
    if Playwright was told to record one. Everything under
    .data/traces/<session_id>/."""

    def __init__(self, session_id: uuid.UUID | str,
                 campaign_id: str, profile_id: str) -> None:
        self.session_id = str(session_id)
        self.dir = trace_root() / self.session_id
        self.dir.mkdir(parents=True, exist_ok=True)
        self.campaign_id = campaign_id
        self.profile_id = profile_id
        self.started = time.time()
        self.steps: list[dict] = []
        self.failure: dict | None = None

    def step(self, label: str, status: str = "ok",
             detail: dict | None = None) -> None:
        self.steps.append({
            "t": round(time.time() - self.started, 3),
            "label": label,
            "status": status,
            "detail": detail or {},
        })

    async def capture_failure(self, page, label: str, err: Exception) -> None:
        """Screenshot + HTML on failure. Safe if page is already dead."""
        info = {"label": label, "err": repr(err)}
        self.failure = info
        try:
            shot = self.dir / f"fail-{len(self.steps):03d}.png"
            await page.screenshot(path=str(shot), full_page=True)
            info["screenshot"] = shot.name
        except Exception as e:
            info["screenshot_err"] = repr(e)
        try:
            html = self.dir / f"fail-{len(self.steps):03d}.html"
            html.write_text(await page.content(), encoding="utf-8")
            info["html"] = html.name
        except Exception as e:
            info["html_err"] = repr(e)
        self.steps.append({
            "t": round(time.time() - self.started, 3),
            "label": label, "status": "fail", "detail": info,
        })

    def flush(self) -> None:
        payload = {
            "session_id": self.session_id,
            "campaign_id": self.campaign_id,
            "profile_id": self.profile_id,
            "started": self.started,
            "duration": round(time.time() - self.started, 3),
            "failure": self.failure,
            "steps": self.steps,
        }
        (self.dir / "trace.json").write_text(
            json.dumps(payload, indent=2), encoding="utf-8"
        )


@asynccontextmanager
async def trace_scope(session_id, campaign_id: str, profile_id: str):
    rec = TraceRecorder(session_id, campaign_id, profile_id)
    try:
        yield rec
    finally:
        try:
            rec.flush()
        except Exception as e:
            log.warning("trace flush failed: %r", e)
