"""v0.12.87 — challenge solver + runner integration."""
import pathlib


def test_solver_module_imports():
    from ghosttraffic.behavior import challenge_solver
    assert hasattr(challenge_solver, "ChallengeSolver")
    assert hasattr(challenge_solver, "get_solver")
    assert hasattr(challenge_solver, "SolveResult")


def test_solver_singleton():
    from ghosttraffic.behavior.challenge_solver import get_solver
    a = get_solver()
    b = get_solver()
    assert a is b


def test_solver_no_provider_returns_false():
    import os
    old = (os.environ.pop("GT_CAPSOLVER_API_KEY", None),
           os.environ.pop("GT_2CAPTCHA_API_KEY", None))
    try:
        from ghosttraffic.behavior.challenge_solver import ChallengeSolver
        s = ChallengeSolver()
        assert not s.has_any_provider()
    finally:
        if old[0]:
            os.environ["GT_CAPSOLVER_API_KEY"] = old[0]
        if old[1]:
            os.environ["GT_2CAPTCHA_API_KEY"] = old[1]


def test_solver_detects_provider_via_env():
    import os
    os.environ["GT_CAPSOLVER_API_KEY"] = "test-dummy-key-123"
    try:
        from ghosttraffic.behavior.challenge_solver import ChallengeSolver
        s = ChallengeSolver()
        assert s.has_any_provider()
    finally:
        os.environ.pop("GT_CAPSOLVER_API_KEY", None)


def test_runner_has_solve_helper():
    body = pathlib.Path("src/ghosttraffic/journeys/runner.py").read_text(encoding="utf-8")
    assert "async def _try_solve_challenge" in body
    assert "from ghosttraffic.behavior.challenge_solver import" in body


def test_runner_wires_solver_before_abort():
    body = pathlib.Path("src/ghosttraffic/journeys/runner.py").read_text(encoding="utf-8")
    # Solver attempt must happen before outcome = challenge_block
    assert "get_solver()" in body
    assert "solver.has_any_provider()" in body
    # Reload after solve
    assert "await actor.page.reload" in body


def test_solve_result_dataclass():
    from ghosttraffic.behavior.challenge_solver import SolveResult
    r = SolveResult(ok=True, token="abc", provider="capsolver", cost_usd=0.001)
    assert r.ok is True
    assert r.token == "abc"
    assert r.provider == "capsolver"


def test_dispatch_by_challenge_type():
    """Verify runner routes challenge types correctly."""
    body = pathlib.Path("src/ghosttraffic/journeys/runner.py").read_text(encoding="utf-8")
    helper = body.split("async def _try_solve_challenge")[1].split("\nclass ")[0]
    # Each major challenge family has a routing branch
    assert "turnstile" in helper.lower()
    assert "hcaptcha" in helper.lower()
    assert "akamai" in helper.lower()
    # Has site_key extraction
    assert "data-sitekey" in helper
