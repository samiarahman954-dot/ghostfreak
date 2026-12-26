"""v0.12.86 — tier-1 bot-detection hosts must never be visited."""
import asyncio
import pathlib


def test_blocked_hosts_defined():
    from ghosttraffic.journeys.warmup import BLOCKED_HOSTS
    required = {"etsy.com", "amazon.com", "ebay.com", "pinterest.com",
                "quora.com", "reddit.com", "linkedin.com", "imdb.com"}
    assert required.issubset(BLOCKED_HOSTS), \
        f"Missing from BLOCKED_HOSTS: {required - BLOCKED_HOSTS}"


def test_is_blocked_detects_hosts():
    from ghosttraffic.journeys.warmup import _is_blocked
    assert _is_blocked("https://etsy.com/")
    assert _is_blocked("https://www.etsy.com/listings")
    assert _is_blocked("https://www.amazon.com/dp/B00")
    # Wikipedia must NOT be blocked
    assert not _is_blocked("https://wikipedia.org/")
    assert not _is_blocked("https://en.wikipedia.org/wiki/Foo")


def test_decoy_sites_free_of_blocked():
    from ghosttraffic.journeys.warmup import DECOY_SITES, _is_blocked
    for url in DECOY_SITES:
        assert not _is_blocked(url), f"DECOY_SITES contains blocked: {url}"


def test_generator_site_pool_clean():
    body = pathlib.Path("src/ghosttraffic/profiles/generator.py").read_text(encoding="utf-8")
    # These used to be in site_pool — must not be now
    gen_block = body.split("site_pool = [")[1].split("]")[0]
    for bad in ["etsy.com", "amazon.com", "ebay.com", "pinterest.com",
                "linkedin.com", "imdb.com", "quora.com", "reddit.com"]:
        assert bad not in gen_block, f"generator still seeds {bad}"


def test_aging_interest_sites_clean():
    body = pathlib.Path("src/ghosttraffic/profiles/aging.py").read_text(encoding="utf-8")
    interest_block = body.split("_INTEREST_SITES")[1].split("}")[0]
    for bad in ["etsy.com", "amazon.com", "ebay.com", "imdb.com",
                "reddit.com", "facebook.com"]:
        assert bad not in interest_block, \
            f"aging interest_sites still seeds {bad}"


def test_scrub_job_defined():
    body = pathlib.Path("src/ghosttraffic/scheduler/maintenance.py").read_text(encoding="utf-8")
    assert "async def job_scrub_blocked_sites" in body
    assert "BLOCKED_HOSTS" in body


def test_scrub_job_registered():
    body = pathlib.Path("src/ghosttraffic/api/server.py").read_text(encoding="utf-8")
    assert "job_scrub_blocked_sites" in body
    assert '"scrub_blocked_sites"' in body


def test_scrub_runs_without_error():
    from ghosttraffic.scheduler.maintenance import job_scrub_blocked_sites
    asyncio.run(job_scrub_blocked_sites())  # must complete
