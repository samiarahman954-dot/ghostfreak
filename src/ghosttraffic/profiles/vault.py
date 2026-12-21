from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Iterable

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.orm import Session

from ghosttraffic.config import settings
from ghosttraffic.db.models import (
    BrowserFamily,
    DeviceType,
    OSFamily,
    Profile,
    ProfileState,
)
from ghosttraffic.profiles.schema import ProfileBlueprint


def _dialect_name(session: Session) -> str | None:
    try:
        bind = session.get_bind()
    except Exception:
        return None
    return bind.dialect.name if bind else None


class ProfileVault:
    def __init__(self, session: Session) -> None:
        self.s = session

    def bulk_create(self, blueprints: Iterable[ProfileBlueprint]) -> list[uuid.UUID]:
        ids: list[uuid.UUID] = []
        for bp in blueprints:
            row = Profile(
                id=uuid.uuid4(),
                label=bp.label,
                state=ProfileState.nursery,
                device_type=DeviceType(bp.device_type),
                os_family=OSFamily(bp.os_family),
                os_version=bp.os_version,
                manufacturer=bp.manufacturer,
                device_model=bp.device_model,
                browser=BrowserFamily(bp.browser),
                browser_version=bp.browser_version,
                user_agent=bp.user_agent,
                screen_width=bp.screen_width,
                screen_height=bp.screen_height,
                device_pixel_ratio=bp.device_pixel_ratio,
                color_depth=bp.color_depth,
                touch_points=bp.touch_points,
                cpu_cores=bp.cpu_cores,
                device_memory_gb=bp.device_memory_gb,
                gpu_vendor=bp.gpu_vendor,
                gpu_renderer=bp.gpu_renderer,
                timezone=bp.timezone,
                languages=bp.languages,
                accept_language=bp.accept_language,
                geo_country=bp.geo_country,
                geo_city=bp.geo_city,
                geo_lat=bp.geo_lat,
                geo_lng=bp.geo_lng,
                expected_isp=bp.expected_isp,
                canvas_seed=bp.canvas_seed,
                webgl_seed=bp.webgl_seed,
                audio_seed=bp.audio_seed,
                client_rects_seed=bp.client_rects_seed,
                mouse_speed_mu=bp.mouse_speed_mu,
                mouse_speed_sigma=bp.mouse_speed_sigma,
                click_precision_sigma=bp.click_precision_sigma,
                scroll_velocity_mu=bp.scroll_velocity_mu,
                reading_wpm=bp.reading_wpm,
                typing_wpm=bp.typing_wpm,
                active_hours=bp.active_hours,
                weekend_active=bp.weekend_active,
                chronotype=bp.chronotype,
                interests=bp.interests,
                search_keywords=bp.search_keywords,
                preferred_sites=bp.preferred_sites,
                fonts=bp.fonts,
            )
            self.s.add(row)
            ids.append(row.id)
        self.s.flush()
        return ids

    def get(self, pid: uuid.UUID) -> Profile | None:
        return self.s.get(Profile, pid)

    def by_label(self, label: str) -> Profile | None:
        return self.s.execute(
            select(Profile).where(Profile.label == label)
        ).scalar_one_or_none()

    def count_by_state(self) -> dict[str, int]:
        rows = self.s.execute(
            select(Profile.state, func.count(Profile.id)).group_by(Profile.state)
        ).all()
        return {state.value: int(n) for state, n in rows}

    def acquire(self, worker_id: str, *, state: ProfileState = ProfileState.active,
                country: str | None = None,
                device_type: DeviceType | None = None) -> Profile | None:
        now = datetime.now(timezone.utc)
        rest_cutoff = now - timedelta(
            hours=settings.generator.rest_hours_between_sessions
        )
        lock_until = now + timedelta(seconds=settings.vault.lock_ttl_seconds)

        conds = [
            Profile.state == state,
            or_(Profile.locked_until.is_(None), Profile.locked_until < now),
            or_(Profile.last_seen.is_(None), Profile.last_seen < rest_cutoff),
        ]
        if country:
            conds.append(Profile.geo_country == country)
        if device_type:
            conds.append(Profile.device_type == device_type)

        stmt = (select(Profile).where(and_(*conds))
                .order_by(Profile.last_seen.asc().nulls_first())
                .limit(1))

        if _dialect_name(self.s) == "postgresql":
            stmt = stmt.with_for_update(skip_locked=True)

        row = self.s.execute(stmt).scalar_one_or_none()
        if row is None:
            return None

        row.locked_by = worker_id
        row.locked_until = lock_until
        self.s.flush()
        return row

    def release(self, pid: uuid.UUID, *, success: bool,
                ip_used: str | None = None, asn: str | None = None,
                sticky_token: str | None = None) -> None:
        now = datetime.now(timezone.utc)
        # On failure we clear only the lock; last_ip/asn/sticky stay as they
        # were on the last successful session so retries can reuse them.
        values: dict = {
            "locked_by": None,
            "locked_until": None,
            "last_seen": now,
        }
        if success:
            values.update({
                "last_committed": now,
                "session_count": Profile.session_count + 1,
                "last_ip": ip_used,
                "last_asn": asn,
                "sticky_proxy_session": sticky_token,
                "health_score": Profile.health_score,
            })
        else:
            values["health_score"] = Profile.health_score * 0.9
        self.s.execute(
            update(Profile).where(Profile.id == pid).values(**values)
        )

    def promote_graduates(self) -> int:
        cutoff = datetime.now(timezone.utc) - timedelta(
            days=settings.generator.nursery_days
        )
        stmt = (
            update(Profile)
            .where(and_(Profile.state == ProfileState.nursery,
                        Profile.created_at < cutoff))
            .values(state=ProfileState.active)
        )
        result = self.s.execute(stmt)
        return result.rowcount or 0

    def retire_exhausted(self) -> int:
        stmt = (
            update(Profile)
            .where(or_(
                Profile.session_count >= settings.generator.retire_after_sessions,
                Profile.health_score < 0.25,
            ))
            .where(Profile.state != ProfileState.retired)
            .values(state=ProfileState.retired)
        )
        result = self.s.execute(stmt)
        return result.rowcount or 0
