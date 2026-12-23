"""Tests for the port-conflict fix in api/server.py."""
from __future__ import annotations

import socket
import tempfile
import os
from pathlib import Path

import pytest

from ghosttraffic.api.server import _find_free_port, _write_port_file


def test_picks_requested_port_when_free():
    """Low-probability port grabbed on-demand; just check it picks it."""
    # Find a random free port, release it, then ask _find_free_port for it.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        chosen = s.getsockname()[1]
    picked = _find_free_port(chosen, span=1)
    assert picked == chosen


def test_walks_past_occupied_port():
    """Occupy start port, _find_free_port should pick start+1."""
    sq = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sq.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 0)
    # Bind to a port we KNOW is free first, grab the number, then leave
    # the socket listening so _find_free_port can't rebind the same port.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        taken = probe.getsockname()[1]
    try:
        sq.bind(("127.0.0.1", taken))
        sq.listen(1)
        picked = _find_free_port(taken, span=5)
        assert picked > taken, (
            f"should have walked past {taken}, got {picked}")
        assert picked <= taken + 4
    finally:
        sq.close()


def test_raises_when_full_range_busy():
    """If every port in the range is listening, raise clean RuntimeError."""
    busy = []
    try:
        # Grab 3 sequential ports to block a span of 3
        for _ in range(3):
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 0)
            s.bind(("127.0.0.1", 0))
            s.listen(1)
            busy.append(s)
        ports = sorted(s.getsockname()[1] for s in busy)
        # Only works if they're sequential — if not, skip gracefully
        if ports[-1] - ports[0] != 2:
            pytest.skip("OS did not hand us sequential ports; skipping")
        with pytest.raises(RuntimeError, match="free port"):
            _find_free_port(ports[0], span=3)
    finally:
        for s in busy:
            s.close()


def test_writes_port_file(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    _write_port_file(8793)
    pf = tmp_path / ".ghosttraffic" / "port"
    assert pf.exists()
    assert pf.read_text() == "8793"


def test_write_port_file_doesnt_crash_on_bad_home(monkeypatch):
    """If HOME is unwritable, log + continue rather than kill the backend."""
    # Point HOME at /proc which is read-only — mkdir should fail.
    monkeypatch.setattr(Path, "home", lambda: Path("/proc"))
    # Must not raise
    _write_port_file(8787)
