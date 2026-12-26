"""v0.12.95 — human arrival pacing + pre-nav cursor."""
import pathlib
import random
import sys
sys.path.insert(0, "src")


def test_human_pacing_module_exists():
    from ghosttraffic.behavior.human_pacing import human_arrival, micro_decoy_action
    assert callable(human_arrival)
    assert callable(micro_decoy_action)


def test_human_arrival_has_phase_structure():
    body = pathlib.Path("src/ghosttraffic/behavior/human_pacing.py").read_text(encoding="utf-8")
    # 4 phases: freeze, cursor, read, nudge
    assert "Phase 1" in body
    assert "Phase 2" in body
    assert "Phase 3" in body
    assert "Phase 4" in body


def test_human_arrival_default_1500_4000_ms():
    """Default pause 1.5-4s hits well above PerimeterX's <500ms bot threshold."""
    body = pathlib.Path("src/ghosttraffic/behavior/human_pacing.py").read_text(encoding="utf-8")
    assert "min_total_ms: int = 1500" in body
    assert "max_total_ms: int = 4000" in body


def test_runner_calls_human_arrival_before_target_dwell():
    body = pathlib.Path("src/ghosttraffic/journeys/runner.py").read_text(encoding="utf-8")
    # Must call human_arrival in target step before challenge detect
    assert "from ghosttraffic.behavior.human_pacing import" in body
    assert "human_arrival" in body
    # Order check: human_arrival must appear before "challenge detection"
    arr_idx = body.find("human_arrival(actor")
    chal_idx = body.find("challenge detection")
    assert arr_idx != -1
    assert chal_idx != -1
    assert arr_idx < chal_idx, "arrival pause must happen before challenge check"


def test_controller_pre_seeds_cursor_in_viewport():
    body = pathlib.Path("src/ghosttraffic/browser/controller.py").read_text(encoding="utf-8")
    assert "pre-seed cursor" in body or "pre_seed" in body
    assert "mouse.move" in body
    assert "viewport_size" in body


def test_human_arrival_respects_no_viewport():
    """Should not crash if viewport_size returns None."""
    from ghosttraffic.behavior.human_pacing import human_arrival
    import asyncio

    class _FakePage:
        viewport_size = None
        url = "http://example.com"
        async def wait_for_timeout(self, ms): pass
        async def evaluate(self, *a, **k): return None
        class _Mouse:
            async def move(self, *a, **k): pass
        mouse = _Mouse()

    class _FakeActor:
        page = _FakePage()

    asyncio.run(human_arrival(_FakeActor(), rng=random.Random(42)))


def test_human_arrival_uses_rng_deterministically():
    """Given the same seed, two runs must behave identically."""
    from ghosttraffic.behavior.human_pacing import human_arrival
    import asyncio

    class _Rec:
        def __init__(self):
            self.timeouts = []
            self.moves = []
        viewport_size = {"width": 1280, "height": 800}
        url = "http://example.com"
        async def wait_for_timeout(self, ms): self.timeouts.append(ms)
        async def evaluate(self, *a, **k): return None
        class _Mouse:
            async def move(self, *a, **k): pass
        mouse = _Mouse()

    class _Actor:
        def __init__(self, page): self.page = page
        async def move_to(self, x, y, target_w=100):
            self.page.moves.append((x, y))

    p1 = _Rec()
    p2 = _Rec()
    asyncio.run(human_arrival(_Actor(p1), rng=random.Random(42)))
    asyncio.run(human_arrival(_Actor(p2), rng=random.Random(42)))
    assert p1.timeouts == p2.timeouts
    assert p1.moves == p2.moves


def test_micro_decoy_action_silent_on_failure():
    """Must swallow all exceptions and not raise."""
    from ghosttraffic.behavior.human_pacing import micro_decoy_action
    import asyncio

    class _BrokenPage:
        viewport_size = {"width": 1280, "height": 800}
        async def wait_for_timeout(self, ms): raise RuntimeError("broken")
        async def evaluate(self, *a): raise RuntimeError("broken")

    class _Actor:
        page = _BrokenPage()
        async def move_to(self, *a, **k): raise RuntimeError("broken")

    # Should not raise
    asyncio.run(micro_decoy_action(_Actor(), rng=random.Random(42)))
