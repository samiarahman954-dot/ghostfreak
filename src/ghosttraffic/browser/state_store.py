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
