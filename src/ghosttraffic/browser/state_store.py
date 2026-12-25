from __future__ import annotations

import gzip
import hashlib
import json
import os
from pathlib import Path


def _default_state_root() -> Path:
    # Frozen build CWD is Program Files (read-only); default to the user
    # home like the other stores do.
    for candidate in (os.environ.get("GT_HOME"),
                      os.environ.get("GT_DATA_HOME"),
                      str(Path.home() / ".ghosttraffic")):
        if candidate:
            return Path(candidate) / "state"
    return Path("./.data/state")


class StateStore:
    def __init__(self, root: str | Path | None = None, key: str | None = None) -> None:
        self.root = Path(root) if root else _default_state_root()
        self.root.mkdir(parents=True, exist_ok=True)
        k = key or os.environ.get("GT_STATE_KEY") or "gt-dev-key"
        self._xor_key = hashlib.sha256(k.encode()).digest()

    def _path(self, profile_id: str) -> Path:
        return self.root / f"{profile_id}.gz"

    def _xor(self, data: bytes) -> bytes:
        k = self._xor_key
        return bytes(b ^ k[i % len(k)] for i, b in enumerate(data))

    def save(self, profile_id: str, storage_state: dict) -> str:
        # v0.12.56: prune expired cookies before writing so storage files
        # don't accumulate garbage over months of sessions. Playwright
        # stores cookie `expires` as a POSIX timestamp (float) OR -1
        # for session cookies. Expired = numeric & < now.
        import time as _t
        now = _t.time()
        if isinstance(storage_state, dict):
            cookies = storage_state.get("cookies") or []
            fresh = []
            for c in cookies:
                exp = c.get("expires", -1)
                try:
                    exp = float(exp) if exp not in (None, "") else -1
                except (TypeError, ValueError):
                    exp = -1
                # keep session cookies (-1) and not-yet-expired cookies
                if exp == -1 or exp > now:
                    fresh.append(c)
            if len(fresh) != len(cookies):
                storage_state = dict(storage_state)
                storage_state["cookies"] = fresh
        raw = json.dumps(storage_state, separators=(",", ":")).encode()
        packed = gzip.compress(raw)
        enc = self._xor(packed)
        self._path(profile_id).write_bytes(enc)
        return self._path(profile_id).name

    def load(self, profile_id: str) -> dict | None:
        p = self._path(profile_id)
        if not p.exists():
            return None
        try:
            enc = p.read_bytes()
            packed = self._xor(enc)
            raw = gzip.decompress(packed)
            return json.loads(raw)
        except Exception:
            return None

    def drop(self, profile_id: str) -> None:
        p = self._path(profile_id)
        if p.exists():
            p.unlink()
