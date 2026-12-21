from __future__ import annotations

import os

from ghosttraffic.security.crypto import FernetBox


def test_roundtrip(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("GT_SECRET_KEY", "test-passphrase-for-ghost")
    box = FernetBox()
    if not box.available:
        return  # cryptography not installed in this env
    payload = b"super secret campaign stuff \x00\x01\x02"
    enc = box.encrypt(payload)
    assert enc != payload
    assert box.decrypt(enc) == payload


def test_decrypt_plaintext_passes_through(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("GT_SECRET_KEY", "another-key")
    box = FernetBox()
    if not box.available:
        return
    raw = b"legacy plaintext yaml"
    # decrypt on raw plaintext should just return it unchanged
    assert box.decrypt(raw) == raw
