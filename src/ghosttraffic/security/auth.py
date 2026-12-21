from __future__ import annotations

import hashlib
import os
import secrets
from pathlib import Path

from fastapi import Header, HTTPException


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


async def require_token(
    authorization: str | None = Header(default=None, alias="Authorization"),
    x_gt_token: str | None = Header(default=None, alias="X-GT-Token"),
) -> None:
    """Dependency: constant-time compare against the stored token. Accepts
    either `Authorization: Bearer <token>` or `X-GT-Token: <token>`."""
    want = api_token()
    got: str | None = x_gt_token
    if not got and authorization and authorization.lower().startswith("bearer "):
        got = authorization.split(" ", 1)[1].strip()
    if not got or not secrets.compare_digest(_digest(got), _digest(want)):
        raise HTTPException(status_code=401, detail="bad or missing token")
