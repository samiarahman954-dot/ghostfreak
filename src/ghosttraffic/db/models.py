from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.types import CHAR, TypeDecorator
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class GUID(TypeDecorator):
    """Platform-independent UUID. Stores as CHAR(36) for SQLite, UUID for PG."""
    impl = CHAR
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            from sqlalchemy.dialects.postgresql import UUID as PG_UUID
            return dialect.type_descriptor(PG_UUID(as_uuid=True))
        return dialect.type_descriptor(CHAR(36))

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if dialect.name == "postgresql":
            return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))
        return str(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))


class Base(DeclarativeBase):
    pass


class ProfileState(str, enum.Enum):
    nursery = "nursery"
    active = "active"
    resting = "resting"
    retired = "retired"


class DeviceType(str, enum.Enum):
    mobile = "mobile"
    desktop = "desktop"
    tablet = "tablet"


class OSFamily(str, enum.Enum):
    android = "android"
    ios = "ios"
    windows = "windows"
    macos = "macos"
    linux = "linux"


class BrowserFamily(str, enum.Enum):
    chrome = "chrome"
    chrome_android = "chrome_android"
    safari = "safari"
    safari_ios = "safari_ios"
    samsung = "samsung"
    firefox = "firefox"
    edge = "edge"


class Profile(Base):
    __tablename__ = "profiles"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    label: Mapped[str] = mapped_column(String(64), index=True)
    state: Mapped[ProfileState] = mapped_column(
        Enum(ProfileState, name="profile_state"),
        default=ProfileState.nursery,
        index=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    last_seen: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_committed: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    device_type: Mapped[DeviceType] = mapped_column(
        Enum(DeviceType, name="device_type"), index=True
    )
    os_family: Mapped[OSFamily] = mapped_column(Enum(OSFamily, name="os_family"))
    os_version: Mapped[str] = mapped_column(String(32))
    manufacturer: Mapped[str] = mapped_column(String(64))
    device_model: Mapped[str] = mapped_column(String(64))

    browser: Mapped[BrowserFamily] = mapped_column(
        Enum(BrowserFamily, name="browser_family")
    )
    browser_version: Mapped[str] = mapped_column(String(32))
    user_agent: Mapped[str] = mapped_column(Text)

    screen_width: Mapped[int] = mapped_column(Integer)
    screen_height: Mapped[int] = mapped_column(Integer)
    device_pixel_ratio: Mapped[float] = mapped_column(Float)
    color_depth: Mapped[int] = mapped_column(Integer, default=24)
    touch_points: Mapped[int] = mapped_column(Integer, default=0)

    cpu_cores: Mapped[int] = mapped_column(Integer)
    device_memory_gb: Mapped[int] = mapped_column(Integer)
    gpu_vendor: Mapped[str] = mapped_column(String(64))
    gpu_renderer: Mapped[str] = mapped_column(String(128))

    timezone: Mapped[str] = mapped_column(String(64))
    languages: Mapped[list[str]] = mapped_column(JSON)
    accept_language: Mapped[str] = mapped_column(String(128))

    geo_country: Mapped[str] = mapped_column(String(2), index=True)
    geo_city: Mapped[str] = mapped_column(String(64))
    geo_lat: Mapped[float] = mapped_column(Float)
    geo_lng: Mapped[float] = mapped_column(Float)
    expected_isp: Mapped[str] = mapped_column(String(64))

    canvas_seed: Mapped[int] = mapped_column(Integer)
    webgl_seed: Mapped[int] = mapped_column(Integer)
    audio_seed: Mapped[int] = mapped_column(Integer)
    client_rects_seed: Mapped[int] = mapped_column(Integer)

    mouse_speed_mu: Mapped[float] = mapped_column(Float)
    mouse_speed_sigma: Mapped[float] = mapped_column(Float)
    click_precision_sigma: Mapped[float] = mapped_column(Float)
    scroll_velocity_mu: Mapped[float] = mapped_column(Float)
    reading_wpm: Mapped[int] = mapped_column(Integer)
    typing_wpm: Mapped[int] = mapped_column(Integer)

    active_hours: Mapped[list[int]] = mapped_column(JSON)
    weekend_active: Mapped[bool] = mapped_column(Boolean, default=True)
    chronotype: Mapped[str] = mapped_column(String(16))

    interests: Mapped[list[str]] = mapped_column(JSON)
    search_keywords: Mapped[list[str]] = mapped_column(JSON)
    preferred_sites: Mapped[list[str]] = mapped_column(JSON)

    fonts: Mapped[list[str]] = mapped_column(JSON)

    storage_blob_key: Mapped[str | None] = mapped_column(String(256))

    session_count: Mapped[int] = mapped_column(Integer, default=0)
    health_score: Mapped[float] = mapped_column(Float, default=1.0)
    # v0.12.109 — one-shot flag: has nursery_warmup built the site-
    # history cookie jar yet? False on fresh profiles; worker runs
    # warm_nursery_history on first session and flips to True.
    cookie_jar_seeded: Mapped[bool] = mapped_column(Boolean, default=False)

    locked_by: Mapped[str | None] = mapped_column(String(64))
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    sticky_proxy_session: Mapped[str | None] = mapped_column(String(128))
    last_ip: Mapped[str | None] = mapped_column(String(64))
    last_asn: Mapped[str | None] = mapped_column(String(32))

    sessions: Mapped[list["ProfileSession"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan"
    )

    __table_args__ = (UniqueConstraint("label", name="uq_profile_label"),)


class ProfileSession(Base):
    __tablename__ = "profile_sessions"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    profile_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("profiles.id", ondelete="CASCADE"), index=True
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    campaign_id: Mapped[str | None] = mapped_column(String(64), index=True)
    target_url: Mapped[str | None] = mapped_column(Text)

    # v0.12.83 Scale Fortress: outcome indexed for fast preflight checks
    # at any queue depth — critical at 50k+ sessions.
    outcome: Mapped[str | None] = mapped_column(String(32), index=True)
    impressions: Mapped[int] = mapped_column(Integer, default=0)
    smartlink_clicks: Mapped[int] = mapped_column(Integer, default=0)
    dwell_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    error_reason: Mapped[str | None] = mapped_column(Text)

    ip_used: Mapped[str | None] = mapped_column(String(64))
    fingerprint_check_score: Mapped[float | None] = mapped_column(Float)

    # 0.3.0: trace artefacts and journey step log
    entry_method: Mapped[str | None] = mapped_column(String(16))
    keyword_used: Mapped[str | None] = mapped_column(Text)
    trace_dir: Mapped[str | None] = mapped_column(Text)
    journey_steps: Mapped[list[dict] | None] = mapped_column(JSON)

    profile: Mapped[Profile] = relationship(back_populates="sessions")


class MetricSnapshot(Base):
    __tablename__ = "metric_snapshots"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    captured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
    source: Mapped[str] = mapped_column(String(32))
    campaign_id: Mapped[str] = mapped_column(String(64), index=True)
    placement_id: Mapped[str | None] = mapped_column(String(64))
    country: Mapped[str | None] = mapped_column(String(2))

    impressions: Mapped[int] = mapped_column(Integer, default=0)
    clicks: Mapped[int] = mapped_column(Integer, default=0)
    cpm: Mapped[float] = mapped_column(Float, default=0.0)
    cpc: Mapped[float] = mapped_column(Float, default=0.0)
    ctr: Mapped[float] = mapped_column(Float, default=0.0)
    revenue: Mapped[float] = mapped_column(Float, default=0.0)
    ivt_flagged: Mapped[bool] = mapped_column(Boolean, default=False)
    raw: Mapped[dict] = mapped_column(JSON, default=dict)


class CampaignState(Base):
    __tablename__ = "campaign_state"

    campaign_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    paused: Mapped[bool] = mapped_column(Boolean, default=False)
    throttle_factor: Mapped[float] = mapped_column(Float, default=1.0)
    last_alert: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(),
    )
    # 0.3.0: budget + failure cooldown bookkeeping
    today_sessions: Mapped[int] = mapped_column(Integer, default=0)
    today_revenue: Mapped[float] = mapped_column(Float, default=0.0)
    counter_date: Mapped[str | None] = mapped_column(String(10))
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0)
    # v0.12.109 — tracks consecutive block-page / challenge failures
    # specifically (not all failures). Reset to 0 on any non-block
    # failure; when it crosses campaign.backup_promote_threshold, the
    # first backup_target_url is promoted to primary.
    consecutive_block_hits: Mapped[int] = mapped_column(Integer, default=0)
    cooldown_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AlertLog(Base):
    """What the webhook pipeline has fired, for de-dupe + audit."""
    __tablename__ = "alert_log"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
    kind: Mapped[str] = mapped_column(String(32), index=True)
    scope: Mapped[str] = mapped_column(String(64))
    message: Mapped[str] = mapped_column(Text)
    delivered: Mapped[bool] = mapped_column(Boolean, default=False)
    delivery_error: Mapped[str | None] = mapped_column(Text)
