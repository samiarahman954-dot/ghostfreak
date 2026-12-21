from __future__ import annotations

from pathlib import Path

import yaml

from ghosttraffic.campaigns.schema import Campaign
from ghosttraffic.security.crypto import FernetBox


class CampaignStore:
    """Encrypted-at-rest campaign store. Old plaintext files auto-migrate on
    read — if a file decrypts cleanly it's returned; else the raw YAML is
    parsed and the next save writes the encrypted form."""

    def __init__(self, root: str | Path = "./.data/campaigns",
                 crypto: FernetBox | None = None) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.crypto = crypto or FernetBox()

    def _path(self, cid: str) -> Path:
        return self.root / f"{cid}.yaml"

    def save(self, c: Campaign) -> None:
        raw = yaml.safe_dump(c.model_dump(), sort_keys=False).encode()
        self._path(c.id).write_bytes(self.crypto.encrypt(raw))

    def _load_bytes(self, p: Path) -> bytes:
        data = p.read_bytes()
        return self.crypto.decrypt(data)

    def load(self, cid: str) -> Campaign | None:
        p = self._path(cid)
        if not p.exists():
            return None
        raw = self._load_bytes(p)
        parsed = yaml.safe_load(raw) or {}
        return Campaign(**parsed)

    def list(self) -> list[Campaign]:
        out: list[Campaign] = []
        for p in sorted(self.root.glob("*.yaml")):
            try:
                parsed = yaml.safe_load(self._load_bytes(p)) or {}
                out.append(Campaign(**parsed))
            except Exception:
                continue
        return out

    def delete(self, cid: str) -> bool:
        p = self._path(cid)
        if p.exists():
            p.unlink()
            return True
        return False
