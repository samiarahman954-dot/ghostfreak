from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Iterable

import httpx

from ghosttraffic.db.models import AlertLog
from ghosttraffic.db.session import db_session

log = logging.getLogger(__name__)


class AlertSink:
    """Fan-out alerts to Slack / Discord / Telegram / generic webhook,
    whichever env var is set. Each delivery is logged and dedup-windowed so
    the same (kind, scope) doesn't spam a channel more than once per window."""

    def __init__(self, dedup_minutes: int = 15) -> None:
        self.dedup = timedelta(minutes=dedup_minutes)

    def _recent_duplicate(self, kind: str, scope: str) -> bool:
        cutoff = datetime.now(timezone.utc) - self.dedup
        with db_session() as s:
            row = s.query(AlertLog).filter(
                AlertLog.kind == kind,
                AlertLog.scope == scope,
                AlertLog.created_at >= cutoff,
                AlertLog.delivered.is_(True),
            ).order_by(AlertLog.created_at.desc()).first()
        return row is not None

    async def emit(self, kind: str, scope: str, message: str,
                   *, force: bool = False) -> None:
        if not force and self._recent_duplicate(kind, scope):
            log.debug("alert dedup kind=%s scope=%s", kind, scope)
            return
        delivered = False
        err: str | None = None
        text = f"[GhostTraffic][{kind}] {scope}: {message}"
        try:
            await self._fanout(text, kind, scope, message)
            delivered = True
        except Exception as e:
            err = repr(e)
            log.warning("alert fanout failed: %r", e)
        with db_session() as s:
            s.add(AlertLog(kind=kind, scope=scope, message=message,
                           delivered=delivered, delivery_error=err))

    async def _fanout(self, text: str, kind: str, scope: str, message: str) -> None:
        async with httpx.AsyncClient(timeout=10.0) as c:
            urls = _sinks()
            if not urls:
                log.info("alert (no sink configured): %s", text)
                return
            for sink, url in urls:
                try:
                    if sink == "slack":
                        await c.post(url, json={"text": text})
                    elif sink == "discord":
                        await c.post(url, json={"content": text})
                    elif sink == "telegram":
                        chat = os.environ.get("TELEGRAM_CHAT_ID", "")
                        await c.post(url,
                                     params={"chat_id": chat, "text": text})
                    else:
                        await c.post(url, json={
                            "kind": kind, "scope": scope,
                            "message": message, "text": text,
                        })
                except Exception as e:
                    log.warning("alert sink=%s failed: %r", sink, e)


def _sinks() -> Iterable[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    slack = os.environ.get("SLACK_WEBHOOK_URL")
    if slack:
        out.append(("slack", slack))
    discord = os.environ.get("DISCORD_WEBHOOK_URL")
    if discord:
        out.append(("discord", discord))
    tg_tok = os.environ.get("TELEGRAM_BOT_TOKEN")
    tg_chat = os.environ.get("TELEGRAM_CHAT_ID")
    if tg_tok and tg_chat:
        out.append(("telegram",
                    f"https://api.telegram.org/bot{tg_tok}/sendMessage"))
    generic = os.environ.get("ALERT_WEBHOOK_URL")
    if generic:
        out.append(("generic", generic))
    return out


alert_sink = AlertSink()
