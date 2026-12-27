from __future__ import annotations

import os
from pathlib import Path

import yaml

from ghosttraffic.campaigns.schema import Campaign
from ghosttraffic.security.crypto import FernetBox


def _default_root() -> Path:
    """Resolve the campaign store root. In the frozen build the CWD is
    Program Files (read-only for non-admin users), so `./.data/campaigns`
    blows up with PermissionError the moment mkdir runs — the UI sees it
    as a 500 on every Campaigns tab load. Prefer GT_HOME (set by
    backend_entry.py) → the OS user home → the CWD as a last resort."""
    for candidate in (os.environ.get("GT_HOME"),
                      os.environ.get("GT_DATA_HOME"),
                      str(Path.home() / ".ghosttraffic")):
        if candidate:
            return Path(candidate) / "campaigns"
    return Path("./.data/campaigns")


class CampaignStore:
    """Encrypted-at-rest campaign store. Old plaintext files auto-migrate on
    read — if a file decrypts cleanly it's returned; else the raw YAML is
    parsed and the next save writes the encrypted form."""

    def __init__(self, root: str | Path | None = None,
                 crypto: FernetBox | None = None) -> None:
        self.root = Path(root) if root else _default_root()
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

    def promote_backup_target(self, cid: str) -> tuple[str | None, str | None]:
        """v0.12.109 — move the primary target to the first backup and
        return (old_primary, new_primary). Returns (None, None) if there's
        no backup to promote. Persisted on success so subsequent sessions
        in the campaign pick up the new primary.
        """
        from urllib.parse import urlparse
        c = self.load(cid)
        if not c or not c.backup_target_urls:
            return None, None
        new_primary = c.backup_target_urls[0]
        new_backups = list(c.backup_target_urls[1:])
        # Rotate the burnt primary to the END so a transient block
        # doesn't lose it permanently.
        new_backups.append(c.target_url)
        old = c.target_url
        c.target_url = new_primary
        c.target_hostname = urlparse(new_primary).hostname or ""
        c.backup_target_urls = new_backups
        self.save(c)
        return old, new_primary

    def delete(self, cid: str) -> bool:
        p = self._path(cid)
        if p.exists():
            p.unlink()
            return True
        return False
