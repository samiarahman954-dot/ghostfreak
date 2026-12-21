from __future__ import annotations

import random

DEFAULT_SHAPE_LOCAL_HOUR = {
    0: 0.5, 1: 0.3, 2: 0.2, 3: 0.15, 4: 0.1, 5: 0.15,
    6: 0.4, 7: 0.9, 8: 1.3, 9: 1.5, 10: 1.6, 11: 1.6,
    12: 2.0, 13: 2.1, 14: 1.7, 15: 1.7, 16: 1.9, 17: 2.4,
    18: 2.8, 19: 3.0, 20: 3.2, 21: 3.0, 22: 2.2, 23: 1.2,
}


def hourly_weights_utc(total_sessions: int, tz_offset_hours: int,
                        shape: dict[int, float] | None = None) -> dict[int, int]:
    shape = shape or DEFAULT_SHAPE_LOCAL_HOUR
    total_weight = sum(shape.values())
    per_hour: dict[int, int] = {h: 0 for h in range(24)}

    for local_h, w in shape.items():
        n = int(round(total_sessions * (w / total_weight)))
        utc_h = (local_h - tz_offset_hours) % 24
        per_hour[utc_h] += n

    diff = total_sessions - sum(per_hour.values())
    if diff != 0:
        hours = sorted(per_hour.keys(), key=lambda h: -per_hour[h])
        for h in hours:
            if diff == 0:
                break
            per_hour[h] += (1 if diff > 0 else -1)
            diff += -1 if diff > 0 else 1
    return per_hour


def jitter_within_hour(count: int, hour: int,
                        rng: random.Random | None = None) -> list[int]:
    rng = rng or random.Random()
    if count <= 0:
        return []
    gaps = [rng.expovariate(1.0) for _ in range(count)]
    total = sum(gaps) or 1.0
    scale = 60.0 / total
    cur = 0.0
    out: list[int] = []
    for g in gaps:
        cur += g * scale
        out.append(min(59, int(cur)))
    return out
