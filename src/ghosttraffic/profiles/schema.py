from __future__ import annotations

from pydantic import BaseModel


class ProfileBlueprint(BaseModel):
    label: str
    device_type: str
    os_family: str
    os_version: str
    manufacturer: str
    device_model: str
    browser: str
    browser_version: str
    user_agent: str
    screen_width: int
    screen_height: int
    device_pixel_ratio: float
    color_depth: int = 24
    touch_points: int = 0
    cpu_cores: int
    device_memory_gb: int
    gpu_vendor: str
    gpu_renderer: str
    timezone: str
    languages: list[str]
    accept_language: str
    geo_country: str
    geo_city: str
    geo_lat: float
    geo_lng: float
    expected_isp: str
    canvas_seed: int
    webgl_seed: int
    audio_seed: int
    client_rects_seed: int
    mouse_speed_mu: float
    mouse_speed_sigma: float
    click_precision_sigma: float
    scroll_velocity_mu: float
    reading_wpm: int
    typing_wpm: int
    active_hours: list[int]
    weekend_active: bool
    chronotype: str
    interests: list[str]
    search_keywords: list[str]
    preferred_sites: list[str]
    fonts: list[str]
