from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class StepKind(str, Enum):
    entry = "entry"
    warmup = "warmup"
    target = "target"
    smartlink = "smartlink"
    offer_dwell = "offer_dwell"
    exit = "exit"


@dataclass
class Step:
    kind: StepKind
    label: str
    payload: dict = field(default_factory=dict)


@dataclass
class JourneyPlan:
    campaign_id: str
    profile_id: str
    steps: list[Step]
    estimated_duration_seconds: float


@dataclass
class JourneyResult:
    campaign_id: str
    profile_id: str
    success: bool
    completed_steps: list[str]
    impressions: int = 0
    smartlink_clicks: int = 0
    dwell_seconds: float = 0.0
    error: str | None = None
