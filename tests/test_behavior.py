from __future__ import annotations

import random

from ghosttraffic.behavior.dwell import choose_dwell_seconds
from ghosttraffic.behavior.mouse import bezier_path, steps_for_distance
from ghosttraffic.behavior.read import partition_dwell, typo_plan
from ghosttraffic.behavior.scroll import scroll_chunks
from ghosttraffic.behavior.timing import micro_pause_ms, type_delay_ms


def test_micro_pause_bounds():
    rng = random.Random(0)
    for _ in range(200):
        v = micro_pause_ms(rng)
        assert 60 <= v <= 900


def test_type_delay_matches_wpm():
    rng = random.Random(0)
    fast = sum(type_delay_ms(rng, 80) for _ in range(500)) / 500
    slow = sum(type_delay_ms(rng, 25) for _ in range(500)) / 500
    assert slow > fast * 2


def test_bezier_path_hits_target():
    rng = random.Random(0)
    src, dst = (10.0, 20.0), (400.0, 600.0)
    steps = steps_for_distance(800.0, 900.0)
    path = bezier_path(src, dst, rng, steps=steps)
    assert len(path) == steps
    ex, ey = path[-1]
    assert abs(ex - dst[0]) < 0.5 and abs(ey - dst[1]) < 0.5


def test_scroll_chunks_signed_and_sums():
    rng = random.Random(0)
    down = scroll_chunks(1200, rng)
    up = scroll_chunks(-800, rng)
    assert sum(d for d, _ in down) > 0
    assert sum(d for d, _ in up) < 0
    assert all(p > 0 for _, p in down + up)


def test_partition_dwell_covers_total():
    rng = random.Random(0)
    blocks = partition_dwell(12.0, rng)
    total_ms = sum(b.dwell_ms for b in blocks)
    assert abs(total_ms - 12_000) < 400


def test_typo_plan_includes_corrections():
    rng = random.Random(1)
    plan = typo_plan("keyboard", rng, typo_rate=1.0)
    typo_count = sum(1 for _, is_typo in plan if is_typo)
    assert typo_count > 0
    letters_total = sum(1 for _, _ in plan)
    assert letters_total == len("keyboard") + typo_count


def test_dwell_beta_in_range():
    rng = random.Random(0)
    vals = [choose_dwell_seconds(rng, 10, 120) for _ in range(500)]
    assert all(10 <= v <= 120 for v in vals)
    assert sum(vals) / len(vals) < 60  # beta(2,5) skews short
