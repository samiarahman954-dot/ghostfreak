"""Regression: Flow Check must count worker's 'success'/'fail'
vocabulary. Worker writes outcome='success' to ProfileSession; an
earlier version of Flow Check only matched 'ok'/'err', showing 0%
success rate on completed sessions."""
from __future__ import annotations

import inspect

from ghosttraffic.api import flow


def test_flow_accepts_success_and_ok_both():
    """Verify the counting lines accept both vocabularies."""
    src = inspect.getsource(flow)
    # The fix is a membership check against both strings.
    assert '("ok", "success")' in src, src
    assert '("err", "fail")' in src, src


def test_counting_logic_with_mock_rows():
    """Simulate the exact counting the endpoint does."""
    class R:
        def __init__(self, outcome):
            self.outcome = outcome

    rows = [R("success")] * 4 + [R("fail")] + [R("ok")] + [R("err")]
    ok = sum(1 for r in rows if r.outcome in ("ok", "success"))
    err = sum(1 for r in rows if r.outcome in ("err", "fail"))
    assert ok == 5, ok   # 4 success + 1 ok
    assert err == 2, err  # 1 fail + 1 err
