"""curl-impersonate subprocess wrapper. Use it for non-browser hits — warm-up,
referrer-chain pre-hops, DNS fetches — where a full Chromium launch is overkill
but the TLS/JA3 must still read as real Chrome/Firefox."""
from __future__ import annotations

import json
import os
import shlex
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping


def _default_binary() -> Path:
    explicit = os.environ.get("GT_CURL_IMPERSONATE_PATH")
    if explicit:
        return Path(explicit)
    flavor = os.environ.get("GT_CURL_IMPERSONATE_FLAVOR", "chrome")
    vendor = Path(os.environ.get("GT_VENDOR_DIR", str(Path.home() / ".ghosttraffic" / "vendor")))
    return vendor / "curl-impersonate" / f"curl_{flavor}"


def is_available() -> bool:
    b = _default_binary()
    return b.is_file() and os.access(b, os.X_OK)


@dataclass
class ImpersonateResponse:
    status: int
    headers: dict[str, str]
    body: bytes
    url: str

    def text(self, encoding: str = "utf-8", errors: str = "replace") -> str:
        return self.body.decode(encoding, errors=errors)

    def json(self) -> Any:
        return json.loads(self.text())


@dataclass
class ImpersonateClient:
    """Subprocess-wrapped curl-impersonate. One request per call; no connection
    reuse — accept the per-call TLS cost in exchange for a correct JA3."""

    binary: Path = field(default_factory=_default_binary)
    timeout_s: float = 30.0
    proxy: str | None = None  # http://user:pass@host:port — forwarded as --proxy
    extra_args: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.binary.is_file():
            raise FileNotFoundError(
                f"curl-impersonate binary not found at {self.binary}. "
                f"Run scripts/install_stealth_native.sh or set GT_CURL_IMPERSONATE_PATH."
            )

    # v0.12.110 — hard caps + env isolation for curl-impersonate.
    #   max_response_bytes: reject responses larger than this at both
    #     the curl level (--max-filesize) AND the Python buffer level
    #     (we only keep max_response_bytes bytes even if curl somehow
    #     emits more). Prevents OOM on an accidental large download.
    #   The subprocess runs with a sanitized env so a parent
    #     HTTP_PROXY/HTTPS_PROXY/NO_PROXY env var can't clobber our
    #     explicit --proxy and leak the real IP.
    MAX_RESPONSE_BYTES = 50 * 1024 * 1024  # 50 MB

    def _build_cmd(
        self,
        method: str,
        url: str,
        headers: Mapping[str, str] | None,
        data: bytes | None,
    ) -> list[str]:
        cmd = [
            str(self.binary),
            "-sSL",
            "-X", method.upper(),
            "-o", "-",
            "-D", "-",      # dump headers to stdout
            "--max-time", str(int(self.timeout_s)),
            "--max-filesize", str(self.MAX_RESPONSE_BYTES),
        ]
        if self.proxy:
            cmd += ["--proxy", self.proxy]
        else:
            # No proxy configured → forbid env fallback too
            cmd += ["--noproxy", "*"]
        for k, v in (headers or {}).items():
            cmd += ["-H", f"{k}: {v}"]
        if data is not None:
            cmd += ["--data-binary", "@-"]
        cmd += list(self.extra_args)
        cmd.append(url)
        return cmd

    @staticmethod
    def _safe_env() -> dict[str, str]:
        """Minimal env for curl-impersonate. Strips HTTP[S]_PROXY /
        NO_PROXY / ALL_PROXY so the parent's proxy env can't override
        our explicit --proxy, and keeps only the handful of vars curl
        actually needs (locale, CA bundle, PATH)."""
        allow = ("PATH", "LANG", "LC_ALL", "SSL_CERT_FILE", "SSL_CERT_DIR",
                 "CURL_CA_BUNDLE", "HOME", "TMPDIR")
        return {k: os.environ[k] for k in allow if k in os.environ}

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        data: bytes | None = None,
    ) -> ImpersonateResponse:
        cmd = self._build_cmd(method, url, headers, data)
        proc = subprocess.run(
            cmd,
            input=data if data is not None else b"",
            capture_output=True,
            timeout=self.timeout_s + 5,
            env=self._safe_env(),
        )
        if proc.returncode != 0:
            # curl's --max-filesize exit is 63; surface it as a clear error
            stderr = proc.stderr.decode('utf-8', errors='replace')[:400]
            if proc.returncode == 63:
                raise RuntimeError(
                    f"response exceeded {self.MAX_RESPONSE_BYTES} bytes")
            raise RuntimeError(
                f"curl-impersonate failed (rc={proc.returncode}): {stderr}"
            )
        # v0.12.110 — defensive clamp even on successful returncode, so a
        # misbehaving curl build can't OOM the caller.
        out = proc.stdout
        if len(out) > self.MAX_RESPONSE_BYTES:
            out = out[:self.MAX_RESPONSE_BYTES]
        # Headers and body are separated by a blank line; headers section
        # itself can have multiple status lines (redirects were followed).
        split_idx = out.find(b"\r\n\r\n")
        if split_idx < 0:
            split_idx = out.find(b"\n\n")
            sep_len = 2
        else:
            sep_len = 4
        if split_idx < 0:
            return ImpersonateResponse(status=0, headers={}, body=out, url=url)

        head_bytes = out[:split_idx]
        body = out[split_idx + sep_len :]

        # Multiple header blocks can be glued together (3xx chain). Take the LAST
        # block that starts with HTTP/, so the "final" response wins.
        blocks = head_bytes.split(b"\r\n\r\n") if b"\r\n\r\n" in head_bytes else head_bytes.split(b"\n\n")
        last = blocks[-1].decode("iso-8859-1", errors="replace")
        lines = last.splitlines()
        status = 0
        headers_dict: dict[str, str] = {}
        for i, line in enumerate(lines):
            if i == 0 and line.startswith("HTTP/"):
                parts = line.split(" ", 2)
                if len(parts) >= 2 and parts[1].isdigit():
                    status = int(parts[1])
                continue
            if ":" in line:
                k, v = line.split(":", 1)
                headers_dict[k.strip()] = v.strip()

        return ImpersonateResponse(status=status, headers=headers_dict, body=body, url=url)

    def get(self, url: str, **kw: Any) -> ImpersonateResponse:
        return self.request("GET", url, **kw)

    def post(self, url: str, data: bytes | str | None = None, **kw: Any) -> ImpersonateResponse:
        if isinstance(data, str):
            data = data.encode("utf-8")
        return self.request("POST", url, data=data, **kw)

    def command_preview(self, method: str, url: str) -> str:
        """Render the exact shell command — useful for debugging a 403."""
        return " ".join(shlex.quote(p) for p in self._build_cmd(method, url, None, None))
