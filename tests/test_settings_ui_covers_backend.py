"""The test that would have caught the SmartProxy field bug:

Every key the backend accepts in _KNOWN_KEYS must also have a field in
the Settings.tsx UI, otherwise chef can save config for some providers
but not others. The symptom chef saw: pasted the password into
SmartProxy but the UI had no field, so nothing was ever written. The
backend accepted the key, the vault knew about it, the router expected
it — only the UI didn't expose it.
"""
from __future__ import annotations

import pathlib
import re


def test_every_proxy_credential_has_a_settings_field():
    # Read the backend's declared known keys.
    routes = pathlib.Path(
        "src/ghosttraffic/api/settings_routes.py").read_text(encoding="utf-8")
    known_keys_block = routes.split("_KNOWN_KEYS")[1].split("}")[0]
    key_names = set(re.findall(r'"([A-Z0-9_]+)"', known_keys_block))

    # The UI form definition.
    ui = pathlib.Path(
        "ui/renderer/components/Settings.tsx").read_text(encoding="utf-8")

    # Every residential proxy user/pass pair must be present in the UI.
    required_pairs = [
        ("PACKETSTREAM_USERNAME", "PACKETSTREAM_PASSWORD"),
        ("IPROYAL_USERNAME",      "IPROYAL_PASSWORD"),
        ("BRIGHTDATA_USERNAME",   "BRIGHTDATA_PASSWORD"),
        ("OXYLABS_USERNAME",      "OXYLABS_PASSWORD"),
        ("SMARTPROXY_USERNAME",   "SMARTPROXY_PASSWORD"),
    ]
    missing: list[str] = []
    for u, p in required_pairs:
        if u not in key_names or p not in key_names:
            continue  # backend doesn't know about it — don't require UI
        if f"'{u}'" not in ui and f'"{u}"' not in ui:
            missing.append(u)
        if f"'{p}'" not in ui and f'"{p}"' not in ui:
            missing.append(p)
    assert not missing, (
        "Settings UI is missing fields for backend-supported keys: "
        f"{missing}. Chef cannot enter credentials the router expects.")
