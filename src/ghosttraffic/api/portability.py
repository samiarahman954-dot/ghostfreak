"""Export / import: bundle chef's whole setup (settings, campaigns,
profiles) into a single JSON file so a working rig can be moved to a
second PC or kept as a snapshot. Secrets are included so the destination
is as functional as the source — the file carries plaintext credentials
and should be treated like a password manager export: keep it private."""
from __future__ import annotations

import logging
import json
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import JSONResponse

from ghosttraffic.security.auth import require_token

log = logging.getLogger(__name__)
portability_router = APIRouter(prefix="", tags=["portability"],
                                dependencies=[Depends(require_token)])


@portability_router.get("/export")
def export_bundle() -> JSONResponse:
    """Return a JSON bundle with every piece chef would need on a new PC:
    settings .env, saved campaigns, active+nursery profiles (fingerprints
    only, no in-flight state)."""
    bundle: dict[str, Any] = {
        "version": "1",
        "exported_at": datetime.utcnow().isoformat() + "Z",
    }
    try:
        from ghosttraffic.api.settings_routes import _read_env
        bundle["settings"] = _read_env()
    except Exception as e:
        log.warning("export: settings skipped: %r", e)
        bundle["settings"] = {}

    try:
        from ghosttraffic.campaigns.store import CampaignStore
        store = CampaignStore()
        bundle["campaigns"] = [c.model_dump() for c in store.load_all()]
    except Exception as e:
        log.warning("export: campaigns skipped: %r", e)
        bundle["campaigns"] = []

    try:
        from ghosttraffic.db.session import db_session
        from ghosttraffic.db.models import Profile
        with db_session() as s:
            rows = s.query(Profile).filter(
                Profile.state.in_(["active", "nursery"])).limit(5000).all()
            bundle["profiles"] = [
                {c.name: getattr(r, c.name)
                 for c in Profile.__table__.columns
                 if c.name not in ("created_at", "last_used_at")}
                for r in rows
            ]
            # Stringify UUIDs/datetimes so JSON serialises cleanly.
            for p in bundle["profiles"]:
                for k, v in list(p.items()):
                    if hasattr(v, "isoformat"):
                        p[k] = v.isoformat()
                    elif hasattr(v, "hex") and not isinstance(v, bytes):
                        p[k] = str(v)
    except Exception as e:
        log.warning("export: profiles skipped: %r", e)
        bundle["profiles"] = []

    return JSONResponse(bundle)


@portability_router.post("/import")
async def import_bundle(file: UploadFile = File(...)) -> dict:
    """Load a bundle produced by /export. Settings and campaigns are
    overwritten; profiles are appended. Returns a report of what landed."""
    try:
        raw = await file.read()
        bundle = json.loads(raw.decode("utf-8"))
    except Exception as e:
        raise HTTPException(400, f"bad JSON: {e}")

    report = {"settings": 0, "campaigns": 0, "profiles": 0}

    s_dict = bundle.get("settings") or {}
    if isinstance(s_dict, dict):
        try:
            from ghosttraffic.api.settings_routes import (
                post_settings, SettingsUpdate, _KNOWN_KEYS)
            keep = {k: v for k, v in s_dict.items() if k in _KNOWN_KEYS}
            post_settings(SettingsUpdate(values={k: str(v) for k, v in keep.items()}))
            report["settings"] = len(keep)
        except Exception as e:
            log.warning("import: settings failed: %r", e)

    camps = bundle.get("campaigns") or []
    if isinstance(camps, list):
        try:
            from ghosttraffic.campaigns.store import CampaignStore
            from ghosttraffic.campaigns.schema import Campaign
            store = CampaignStore()
            for c_raw in camps:
                try:
                    store.save(Campaign(**c_raw))
                    report["campaigns"] += 1
                except Exception as e:
                    log.debug("import: campaign skipped: %r", e)
        except Exception as e:
            log.warning("import: campaigns failed: %r", e)

    profs = bundle.get("profiles") or []
    if isinstance(profs, list):
        try:
            from ghosttraffic.db.session import db_session
            from ghosttraffic.db.models import Profile
            with db_session() as s:
                existing = {str(pid[0]) for pid in s.query(Profile.id).all()}
                for p_raw in profs:
                    if str(p_raw.get("id")) in existing:
                        continue  # don't clobber same-id rows
                    try:
                        s.add(Profile(**{
                            k: v for k, v in p_raw.items()
                            if k in Profile.__table__.columns.keys()
                        }))
                        report["profiles"] += 1
                    except Exception as e:
                        log.debug("import: profile skipped: %r", e)
                s.commit()
        except Exception as e:
            log.warning("import: profiles failed: %r", e)

    return {"ok": True, "imported": report}
