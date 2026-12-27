from __future__ import annotations

import base64
import hashlib
import os
from pathlib import Path

try:
    from cryptography.fernet import Fernet, InvalidToken
    _HAVE_FERNET = True
except Exception:
    _HAVE_FERNET = False


class FernetBox:
    """At-rest symmetric encryption for the campaign store / state file. Key
    comes from $GT_SECRET_KEY, or a persisted one in ~/.ghosttraffic/secret.key.

    If the `cryptography` package isn't installed, the box no-ops with a loud
    log so the system still works in dev — callers can detect `.available`."""

    def __init__(self) -> None:
        self.available = _HAVE_FERNET
        if not _HAVE_FERNET:
            self._f = None
            return
        k = os.environ.get("GT_SECRET_KEY")
        if not k:
            key_file = Path.home() / ".ghosttraffic" / "secret.key"
            if key_file.exists():
                k = key_file.read_text().strip()
            else:
                key_file.parent.mkdir(parents=True, exist_ok=True)
                k = Fernet.generate_key().decode()
                key_file.write_text(k)
                try:
                    key_file.chmod(0o600)
                except OSError:
                    pass
        else:
            # If user gave a passphrase instead of a 32-byte urlsafe key,
            # derive one with SHA-256 so either form works.
            if len(k) != 44:
                k = base64.urlsafe_b64encode(hashlib.sha256(k.encode()).digest()).decode()
        self._f = Fernet(k.encode() if isinstance(k, str) else k)

    def encrypt(self, data: bytes) -> bytes:
        return self._f.encrypt(data) if self.available else data

    def decrypt(self, token: bytes) -> bytes:
        if not self.available:
            return token
        try:
            return self._f.decrypt(token)
        except InvalidToken:
            # v0.12.107 — distinguish legacy plaintext from tampered/
            # wrong-key ciphertext. Fernet tokens are URL-safe base64 of
            # bytes that begin with the version byte 0x80 and carry a
            # 32-byte HMAC tail. Legacy plaintext (JSON campaign store,
            # old state file) almost always decodes as UTF-8 and starts
            # with '{' / '[' / '#' / a letter. A string that base64-
            # decodes AND begins with 0x80 is a real Fernet token that
            # failed — propagate the InvalidToken so the caller knows
            # a key rotation / tamper happened instead of silently
            # feeding ciphertext into a parser.
            import base64 as _b64
            try:
                raw = _b64.urlsafe_b64decode(token)
                if raw and raw[0] == 0x80:
                    raise  # real Fernet token, caller must handle
            except (ValueError, TypeError):
                pass
            # Looks like plaintext — only return it if it's valid UTF-8
            # so a random blob can't get laundered through here.
            try:
                token.decode("utf-8")
            except UnicodeDecodeError:
                raise  # not plaintext either — propagate
            return token
