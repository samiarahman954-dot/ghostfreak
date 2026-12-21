from __future__ import annotations

import asyncio
import logging
import os
import subprocess
import sys
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse

from ghosttraffic.api.routes import router
from ghosttraffic.db.models import Base
from ghosttraffic.db.session import get_engine
from ghosttraffic.obs.logs import install_handler, log_bus
from ghosttraffic.obs.metrics_prom import prom
from ghosttraffic.postback import postback_router

log = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
install_handler()


def _ensure_playwright_chromium() -> None:
    marker = Path.home() / ".ghosttraffic" / ".pw_installed"
    if marker.exists():
        return
    marker.parent.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(
            [sys.executable, "-m", "playwright", "install", "chromium"],
            check=True,
        )
        marker.write_text("ok")
    except Exception as e:
        log.warning("playwright install failed: %r", e)


@asynccontextmanager
async def _lifespan(_: FastAPI):
    Base.metadata.create_all(get_engine())
    _ensure_playwright_chromium()
    yield


app = FastAPI(title="GhostTraffic API", version="0.7.0", lifespan=_lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)
# Postback receiver is deliberately mounted at the root (no auth token) so
# Adsterra can hit /postback/<cid> directly; integrity is enforced by HMAC sig.
app.include_router(postback_router)


@app.get("/metrics", response_class=PlainTextResponse)
def prometheus_metrics() -> str:
    return prom.render()


@app.websocket("/ws/logs")
async def ws_logs(ws: WebSocket) -> None:
    await ws.accept()
    # Token enforcement for WS: expects ?token=... since browsers can't
    # send Authorization on a WebSocket upgrade cleanly.
    want = os.environ.get("GT_API_TOKEN") or _file_token()
    if want:
        got = ws.query_params.get("token", "")
        if got != want:
            await ws.close(code=4401)
            return
    q = await log_bus.subscribe()
    try:
        while True:
            rec = await q.get()
            await ws.send_json(rec)
    except WebSocketDisconnect:
        pass
    except Exception as e:
        log.warning("ws_logs: %r", e)
    finally:
        await log_bus.unsubscribe(q)


def _file_token() -> str:
    p = Path.home() / ".ghosttraffic" / "api_token"
    return p.read_text().strip() if p.exists() else ""


def run() -> None:
    port = int(os.environ.get("GT_API_PORT", "8787"))
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="info")


if __name__ == "__main__":
    run()
