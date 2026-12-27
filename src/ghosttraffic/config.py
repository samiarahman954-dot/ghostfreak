from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, Field


# Sensible out-of-the-box weights — so the generator works without a
# config/default.yaml. Override by shipping one next to the package or at
# the path named by $GT_CONFIG_PATH.
DEFAULT_GEO_WEIGHTS: dict[str, float] = {
    "US": 0.55, "GB": 0.15, "CA": 0.10, "AU": 0.08, "DE": 0.12,
}
DEFAULT_MOBILE_BROWSERS: dict[str, float] = {
    "chrome_android": 0.55, "safari_ios": 0.40, "samsung_internet": 0.05,
}
DEFAULT_DESKTOP_BROWSERS: dict[str, float] = {
    "chrome": 0.70, "safari": 0.15, "edge": 0.10, "firefox": 0.05,
}


class GeneratorCfg(BaseModel):
    total_profiles: int = 100
    mobile_share: float = 0.80
    desktop_share: float = 0.20
    tablet_share: float = 0.00
    geo_distribution: dict[str, float] = Field(
        default_factory=lambda: dict(DEFAULT_GEO_WEIGHTS)
    )
    mobile_browsers: dict[str, float] = Field(
        default_factory=lambda: dict(DEFAULT_MOBILE_BROWSERS)
    )
    desktop_browsers: dict[str, float] = Field(
        default_factory=lambda: dict(DEFAULT_DESKTOP_BROWSERS)
    )
    # v0.12.108 — nursery 7 → 30 days. FingerprintJS Pro / cross-site
    # visitor DBs tag "profile age" as a feature. A 7-day-old cookie
    # jar + browser history + storage estimate reads as "just-installed
    # browser" to those DBs → low trust → ad network downgrades the
    # impression. 30 days gets a profile into "regular visitor" range.
    nursery_days: int = 30
    # v0.12.108 — 2 → 1 session/day while in nursery. Real new users
    # don't visit the same niche blog daily; one session/day during
    # warm-up keeps the "habit formation" pattern believable.
    max_sessions_per_day: int = 1
    # v0.12.108 — 8 → 18 hours rest. Human users don't visit the same
    # single blog twice in the same workday. Keeps intra-day frequency
    # inside organic range.
    rest_hours_between_sessions: int = 18
    # v0.12.108 — retire sooner. 90 sessions on one fingerprint is a
    # 3-year visitor pattern compressed into weeks; by session 50 the
    # fingerprint is already in cross-site DBs with 50+ visit entries
    # → unusual visitor density → flag. 40 retires before that point.
    retire_after_sessions: int = 40


class VaultCfg(BaseModel):
    lock_ttl_seconds: int = 900


class BehaviorCfg(BaseModel):
    reading_wpm_range: tuple[int, int] = (180, 320)
    mouse_speed_px_sec_range: tuple[int, int] = (600, 1400)
    click_precision_sigma_range: tuple[float, float] = (1.5, 6.0)
    typing_wpm_range: tuple[int, int] = (28, 65)


def _default_database_url() -> str:
    """Pick a writable sqlite path. The frozen build's CWD is Program Files
    (read-only), so a relative sqlite:///./ghosttraffic.db fails with
    'unable to open database file'. Prefer GT_HOME → user home."""
    for candidate in (os.environ.get("GT_HOME"),
                      os.environ.get("GT_DATA_HOME"),
                      str(Path.home() / ".ghosttraffic")):
        if candidate:
            root = Path(candidate)
            try:
                root.mkdir(parents=True, exist_ok=True)
                return f"sqlite:///{(root / 'ghosttraffic.db').as_posix()}"
            except Exception:
                continue
    return "sqlite:///./ghosttraffic.db"


class Settings(BaseModel):
    database_url: str = Field(default_factory=_default_database_url)
    redis_url: str = "redis://localhost:6379/0"
    env: str = "prod"
    log_level: str = "INFO"
    generator: GeneratorCfg = Field(default_factory=GeneratorCfg)
    vault: VaultCfg = Field(default_factory=VaultCfg)
    behavior: BehaviorCfg = Field(default_factory=BehaviorCfg)


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def _default_config_path() -> Path:
    env_path = os.environ.get("GT_CONFIG_PATH")
    if env_path:
        return Path(env_path)
    here = Path(__file__).resolve()
    for parent in [here.parent, *here.parents]:
        candidate = parent / "config" / "default.yaml"
        if candidate.exists():
            return candidate
    return Path("config/default.yaml")


def _merge_weights(default: dict[str, float],
                   override: dict[str, float] | None) -> dict[str, float]:
    """A yaml override with any keys replaces the defaults entirely — otherwise
    the defaults stand. Prevents the 'empty dict wipes the pool' bug."""
    if not override:
        return dict(default)
    return dict(override)


def load_settings() -> Settings:
    load_dotenv()
    raw = _load_yaml(_default_config_path())
    gen_raw = raw.get("generator") or {}
    gen_cfg = GeneratorCfg(**gen_raw)

    gen_cfg.geo_distribution = _merge_weights(
        DEFAULT_GEO_WEIGHTS, gen_raw.get("geo_distribution")
    )
    gen_cfg.mobile_browsers = _merge_weights(
        DEFAULT_MOBILE_BROWSERS, gen_raw.get("mobile_browsers")
    )
    gen_cfg.desktop_browsers = _merge_weights(
        DEFAULT_DESKTOP_BROWSERS, gen_raw.get("desktop_browsers")
    )

    return Settings(
        database_url=os.environ.get("DATABASE_URL",
                                    _default_database_url()),
        redis_url=os.environ.get("REDIS_URL",
                                 "redis://localhost:6379/0"),
        env=os.environ.get("GT_ENV", "prod"),
        log_level=os.environ.get("GT_LOG_LEVEL", "INFO"),
        generator=gen_cfg,
        vault=VaultCfg(**(raw.get("vault") or {})),
        behavior=BehaviorCfg(**(raw.get("behavior") or {})),
    )


settings = load_settings()
