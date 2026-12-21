from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MobileDevice:
    manufacturer: str
    model: str
    code: str
    os_family: str
    os_versions: tuple[str, ...]
    screen_w: int
    screen_h: int
    dpr: float
    ram_gb: int
    cpu_cores: int
    gpu_vendor: str
    gpu_renderer: str
    touch_points: int = 10


@dataclass(frozen=True)
class DesktopDevice:
    manufacturer: str
    os_family: str
    os_versions: tuple[str, ...]
    screen_w: int
    screen_h: int
    dpr: float
    ram_gb: int
    cpu_cores: int
    gpu_vendor: str
    gpu_renderer: str


MOBILE_DEVICES: tuple[MobileDevice, ...] = (
    MobileDevice("Samsung", "Galaxy S23", "SM-S911B", "android",
                 ("13", "14"), 360, 780, 3.0, 8, 8,
                 "Qualcomm", "Adreno (TM) 740"),
    MobileDevice("Samsung", "Galaxy S23 Ultra", "SM-S918B", "android",
                 ("13", "14"), 412, 915, 3.5, 12, 8,
                 "Qualcomm", "Adreno (TM) 740"),
    MobileDevice("Samsung", "Galaxy S22", "SM-S901B", "android",
                 ("12", "13", "14"), 360, 780, 3.0, 8, 8,
                 "Qualcomm", "Adreno (TM) 730"),
    MobileDevice("Samsung", "Galaxy A54", "SM-A546B", "android",
                 ("13", "14"), 360, 780, 3.0, 8, 8,
                 "ARM", "Mali-G68 MC4"),
    MobileDevice("Samsung", "Galaxy A14", "SM-A145F", "android",
                 ("13", "14"), 360, 800, 3.0, 4, 8,
                 "ARM", "Mali-G52 MC2"),
    MobileDevice("Google", "Pixel 8", "GKWS6", "android",
                 ("14",), 412, 915, 2.625, 8, 9,
                 "ARM", "Mali-G715 MC7"),
    MobileDevice("Google", "Pixel 7", "GVU6C", "android",
                 ("13", "14"), 412, 915, 2.625, 8, 8,
                 "ARM", "Mali-G710 MP7"),
    MobileDevice("Google", "Pixel 6a", "GB17L", "android",
                 ("13", "14"), 412, 915, 2.625, 6, 8,
                 "ARM", "Mali-G78 MP20"),
    MobileDevice("OnePlus", "OnePlus 11", "CPH2449", "android",
                 ("13", "14"), 412, 919, 3.5, 12, 8,
                 "Qualcomm", "Adreno (TM) 740"),
    MobileDevice("OnePlus", "Nord 3", "CPH2493", "android",
                 ("13", "14"), 412, 915, 3.0, 8, 8,
                 "ARM", "Mali-G610 MC6"),
    MobileDevice("Xiaomi", "Redmi Note 13 Pro", "23117RA68G", "android",
                 ("13", "14"), 412, 915, 2.625, 8, 8,
                 "Qualcomm", "Adreno (TM) 710"),
    MobileDevice("Xiaomi", "Mi 13", "2211133C", "android",
                 ("13", "14"), 390, 843, 3.0, 8, 8,
                 "Qualcomm", "Adreno (TM) 740"),
    MobileDevice("Apple", "iPhone 15", "iPhone15,4", "ios",
                 ("17.0", "17.2", "17.4", "18.1"), 393, 852, 3.0, 6, 6,
                 "Apple Inc.", "Apple GPU", touch_points=5),
    MobileDevice("Apple", "iPhone 15 Pro", "iPhone16,1", "ios",
                 ("17.0", "17.2", "17.4", "18.1"), 393, 852, 3.0, 8, 6,
                 "Apple Inc.", "Apple GPU", touch_points=5),
    MobileDevice("Apple", "iPhone 14", "iPhone14,7", "ios",
                 ("16.0", "17.0", "17.4", "18.1"), 390, 844, 3.0, 6, 6,
                 "Apple Inc.", "Apple GPU", touch_points=5),
    MobileDevice("Apple", "iPhone 13", "iPhone14,5", "ios",
                 ("15.0", "16.0", "17.0", "18.1"), 390, 844, 3.0, 4, 6,
                 "Apple Inc.", "Apple GPU", touch_points=5),
    MobileDevice("Apple", "iPhone SE 3", "iPhone14,6", "ios",
                 ("15.0", "16.0", "17.0"), 375, 667, 2.0, 4, 6,
                 "Apple Inc.", "Apple GPU", touch_points=5),
)


DESKTOP_DEVICES: tuple[DesktopDevice, ...] = (
    DesktopDevice("Generic", "windows", ("10.0",), 1920, 1080, 1.0, 16, 8,
                  "Google Inc. (NVIDIA)",
                  "ANGLE (NVIDIA, NVIDIA GeForce RTX 3060 Direct3D11 vs_5_0 ps_5_0, D3D11)"),
    DesktopDevice("Generic", "windows", ("10.0",), 1920, 1080, 1.0, 8, 6,
                  "Google Inc. (Intel)",
                  "ANGLE (Intel, Intel(R) UHD Graphics 630 Direct3D11 vs_5_0 ps_5_0, D3D11)"),
    DesktopDevice("Generic", "windows", ("10.0",), 2560, 1440, 1.25, 16, 8,
                  "Google Inc. (AMD)",
                  "ANGLE (AMD, Radeon RX 6600 Direct3D11 vs_5_0 ps_5_0, D3D11)"),
    DesktopDevice("Generic", "windows", ("10.0",), 1366, 768, 1.0, 8, 4,
                  "Google Inc. (Intel)",
                  "ANGLE (Intel, Intel(R) HD Graphics 620 Direct3D11 vs_5_0 ps_5_0, D3D11)"),
    DesktopDevice("Generic", "windows", ("10.0",), 1920, 1080, 1.0, 32, 12,
                  "Google Inc. (NVIDIA)",
                  "ANGLE (NVIDIA, NVIDIA GeForce RTX 4070 Direct3D11 vs_5_0 ps_5_0, D3D11)"),
    DesktopDevice("Apple", "macos", ("13.6", "14.0", "14.2", "15.0"),
                  1440, 900, 2.0, 16, 8, "Apple Inc.", "Apple M1"),
    DesktopDevice("Apple", "macos", ("14.0", "14.2", "15.0"),
                  1512, 982, 2.0, 16, 10, "Apple Inc.", "Apple M2 Pro"),
    DesktopDevice("Apple", "macos", ("14.0", "14.2", "15.0"),
                  1728, 1117, 2.0, 32, 12, "Apple Inc.", "Apple M3 Pro"),
)
