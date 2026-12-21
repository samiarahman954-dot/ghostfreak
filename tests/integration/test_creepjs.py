"""Opt-in integration test: scores N stealth sessions against creepjs.com.
The scoring logic lives in `ghosttraffic.stealth_native.creepjs` so the CLI can
reuse it. Set GT_INTEGRATION=1 to enable; otherwise skipped."""
from __future__ import annotations

import json
import os

import pytest

from ghosttraffic.stealth_native.creepjs import score_profiles


def _should_run() -> bool:
    return os.environ.get("GT_INTEGRATION") == "1"


@pytest.mark.skipif(not _should_run(), reason="set GT_INTEGRATION=1 to run CreepJS")
def test_creepjs_baseline_score():
    results = score_profiles(count=2)
    assert results, "no profiles scored"
    for r in results:
        # Loose floor — CreepJS adds detectors over time. Below 35 is wrong.
        assert r["score"] >= 35, f"creepjs score too low: {json.dumps(r)}"
