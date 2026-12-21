from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path

from sqlalchemy import select

from ghosttraffic.db.models import Profile, ProfileState
from ghosttraffic.db.session import db_session


def _enum_val(v):
    return v.value if hasattr(v, "value") else v


def export_profiles(out_path: str | Path, *,
                    state: ProfileState | None = None) -> int:
    """Dump profiles to a JSONL file. State column is normalized to strings
    so the file is import-safe across SQLite / Postgres instances."""
    p = Path(out_path)
    with db_session() as s:
        q = select(Profile)
        if state:
            q = q.where(Profile.state == state)
        rows = s.execute(q).scalars().all()
        with p.open("w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps({
                    "id": str(r.id), "label": r.label,
                    "state": _enum_val(r.state),
                    "device_type": _enum_val(r.device_type),
                    "os_family": _enum_val(r.os_family),
                    "os_version": r.os_version,
                    "manufacturer": r.manufacturer,
                    "device_model": r.device_model,
                    "browser": _enum_val(r.browser),
                    "browser_version": r.browser_version,
                    "user_agent": r.user_agent,
                    "screen_width": r.screen_width,
                    "screen_height": r.screen_height,
                    "device_pixel_ratio": r.device_pixel_ratio,
                    "color_depth": r.color_depth,
                    "touch_points": r.touch_points,
                    "cpu_cores": r.cpu_cores,
                    "device_memory_gb": r.device_memory_gb,
                    "gpu_vendor": r.gpu_vendor,
                    "gpu_renderer": r.gpu_renderer,
                    "timezone": r.timezone,
                    "languages": r.languages,
                    "accept_language": r.accept_language,
                    "geo_country": r.geo_country,
                    "geo_city": r.geo_city,
                    "geo_lat": r.geo_lat,
                    "geo_lng": r.geo_lng,
                    "expected_isp": r.expected_isp,
                    "canvas_seed": r.canvas_seed,
                    "webgl_seed": r.webgl_seed,
                    "audio_seed": r.audio_seed,
                    "client_rects_seed": r.client_rects_seed,
                    "mouse_speed_mu": r.mouse_speed_mu,
                    "mouse_speed_sigma": r.mouse_speed_sigma,
                    "click_precision_sigma": r.click_precision_sigma,
                    "scroll_velocity_mu": r.scroll_velocity_mu,
                    "reading_wpm": r.reading_wpm,
                    "typing_wpm": r.typing_wpm,
                    "active_hours": r.active_hours,
                    "weekend_active": r.weekend_active,
                    "chronotype": r.chronotype,
                    "interests": r.interests,
                    "search_keywords": r.search_keywords,
                    "preferred_sites": r.preferred_sites,
                    "fonts": r.fonts,
                    "session_count": r.session_count,
                    "health_score": r.health_score,
                }) + "\n")
    return len(rows)


def import_profiles(in_path: str | Path) -> int:
    """Insert rows from a JSONL file. Collisions on `label` are skipped."""
    from ghosttraffic.db.models import (
        BrowserFamily, DeviceType, OSFamily, Profile, ProfileState,
    )
    p = Path(in_path)
    imported = 0
    with db_session() as s:
        existing = {lbl for lbl, in s.execute(select(Profile.label)).all()}
        with p.open("r", encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                row = json.loads(line)
                if row["label"] in existing:
                    continue
                s.add(Profile(
                    id=uuid.uuid4(),
                    label=row["label"],
                    state=ProfileState(row["state"]),
                    device_type=DeviceType(row["device_type"]),
                    os_family=OSFamily(row["os_family"]),
                    os_version=row["os_version"],
                    manufacturer=row["manufacturer"],
                    device_model=row["device_model"],
                    browser=BrowserFamily(row["browser"]),
                    browser_version=row["browser_version"],
                    user_agent=row["user_agent"],
                    screen_width=row["screen_width"],
                    screen_height=row["screen_height"],
                    device_pixel_ratio=row["device_pixel_ratio"],
                    color_depth=row["color_depth"],
                    touch_points=row["touch_points"],
                    cpu_cores=row["cpu_cores"],
                    device_memory_gb=row["device_memory_gb"],
                    gpu_vendor=row["gpu_vendor"],
                    gpu_renderer=row["gpu_renderer"],
                    timezone=row["timezone"],
                    languages=row["languages"],
                    accept_language=row["accept_language"],
                    geo_country=row["geo_country"],
                    geo_city=row["geo_city"],
                    geo_lat=row["geo_lat"],
                    geo_lng=row["geo_lng"],
                    expected_isp=row["expected_isp"],
                    canvas_seed=row["canvas_seed"],
                    webgl_seed=row["webgl_seed"],
                    audio_seed=row["audio_seed"],
                    client_rects_seed=row["client_rects_seed"],
                    mouse_speed_mu=row["mouse_speed_mu"],
                    mouse_speed_sigma=row["mouse_speed_sigma"],
                    click_precision_sigma=row["click_precision_sigma"],
                    scroll_velocity_mu=row["scroll_velocity_mu"],
                    reading_wpm=row["reading_wpm"],
                    typing_wpm=row["typing_wpm"],
                    active_hours=row["active_hours"],
                    weekend_active=row["weekend_active"],
                    chronotype=row["chronotype"],
                    interests=row["interests"],
                    search_keywords=row["search_keywords"],
                    preferred_sites=row["preferred_sites"],
                    fonts=row["fonts"],
                    session_count=row["session_count"],
                    health_score=row["health_score"],
                ))
                imported += 1
    return imported
