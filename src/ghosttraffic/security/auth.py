from __future__ import annotations

import hashlib
import hmac as _hmac
import os
import secrets
from pathlib import Path

from fastapi import Header, HTTPException, Request


_TOKEN_FILE = Path.home() / ".ghosttraffic" / "api_token"


def api_token() -> str:
    """Load the API token from $GT_API_TOKEN, or persist a generated one."""
    env = os.environ.get("GT_API_TOKEN")
    if env:
        return env
    if _TOKEN_FILE.exists():
        return _TOKEN_FILE.read_text().strip()
    _TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    tok = secrets.token_urlsafe(32)
    _TOKEN_FILE.write_text(tok)
    try:
        _TOKEN_FILE.chmod(0o600)
    except OSError:
        pass
    return tok


def _digest(s: str) -> bytes:
    return hashlib.sha256(s.encode()).digest()


def _is_localhost(request: Request) -> bool:
    """True when the request originated on the same machine (loopback).

    The server already binds only to 127.0.0.1 in the packaged build, so a
    connection on that socket cannot come from another host — but we still
    double-check client.host as a belt-and-suspenders defense against a
    future bind change or a reverse proxy leaking the wrong Host header."""
    try:
        host = (request.client.host if request.client else "") or ""
    except Exception:
        host = ""
    return host in {"127.0.0.1", "::1", "localhost"}


async def require_token(
    request: Request,
    authorization: str | None = Header(default=None, alias="Authorization"),
    x_gt_token: str | None = Header(default=None, alias="X-GT-Token"),
) -> None:
    """Dependency: constant-time compare against the stored token. Accepts
    either `Authorization: Bearer <token>` or `X-GT-Token: <token>`.

    Localhost bypass: when GT_SKIP_TOKEN_FOR_LOCALHOST=1 (default in the
    frozen Electron build — the preload may read the token file before the
    backend finishes writing it, which causes a 'bad token' race the user
    sees as a wall of red toasts on first launch), skip the compare for
    127.0.0.1 and ::1 only. This is safe because uvicorn is bound to the
    loopback interface and only the local user's processes can reach it;
    the token still serves as defense-in-depth for networked deployments."""
    skip = os.environ.get("GT_SKIP_TOKEN_FOR_LOCALHOST", "") in {"1", "true", "yes"}
    if skip and _is_localhost(request):
        return

    want = api_token()
    got: str | None = x_gt_token
    if not got and authorization and authorization.lower().startswith("bearer "):
        got = authorization.split(" ", 1)[1].strip()
    if not got or not _hmac.compare_digest(_digest(got), _digest(want)):
        raise HTTPException(status_code=401, detail="bad or missing token")
