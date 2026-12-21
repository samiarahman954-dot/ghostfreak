from __future__ import annotations

import asyncio

import click
from rich.console import Console
from rich.table import Table
from sqlalchemy import select

from ghosttraffic.campaigns.schema import Campaign
from ghosttraffic.campaigns.store import CampaignStore
from ghosttraffic.config import settings
from ghosttraffic.db.models import Base, Profile
from ghosttraffic.db.session import db_session, get_engine
from ghosttraffic.profiles.generator import ProfileGenerator
from ghosttraffic.profiles.vault import ProfileVault
from ghosttraffic.security.auth import api_token

console = Console()


@click.group()
def cli() -> None:
    """GhostTraffic control CLI."""


@cli.command("init-db")
def init_db() -> None:
    Base.metadata.create_all(get_engine())
    console.print("[green]OK[/green] tables ready")


@cli.command("api-token")
def api_token_cmd() -> None:
    """Print (and persist on first call) the local API token."""
    console.print(api_token())


@cli.command("generate")
@click.option("--count", "-n", type=int, default=None)
@click.option("--seed", type=int, default=None)
def generate(count, seed) -> None:
    gen = ProfileGenerator(seed=seed)
    n = count or settings.generator.total_profiles
    console.print(f"[cyan]->[/cyan] generating {n} profiles ...")
    bps = gen.generate_many(n)
    with db_session() as s:
        ids = ProfileVault(s).bulk_create(bps)
    console.print(f"[green]OK[/green] created {len(ids)} profiles (nursery)")


@cli.command("list")
@click.option("--limit", type=int, default=15)
def list_profiles(limit) -> None:
    with db_session() as s:
        rows = s.execute(
            select(Profile).order_by(Profile.created_at.desc()).limit(limit)
        ).scalars().all()
        counts = ProfileVault(s).count_by_state()
    console.print(f"[bold]State counts:[/bold] {counts}")
    tbl = Table(title="Profiles (newest first)")
    for col in ("label", "state", "device", "os", "browser", "country", "ua_sample"):
        tbl.add_column(col)
    for r in rows:
        tbl.add_row(
            r.label, r.state.value, r.device_type.value,
            f"{r.os_family.value} {r.os_version}",
            f"{r.browser.value} {r.browser_version}",
            f"{r.geo_country}/{r.geo_city}",
            r.user_agent[:48] + "...",
        )
    console.print(tbl)


@cli.command("housekeep")
def housekeep() -> None:
    with db_session() as s:
        v = ProfileVault(s)
        promoted = v.promote_graduates()
        retired = v.retire_exhausted()
    console.print(f"[green]OK[/green] promoted={promoted} retired={retired}")


@cli.command("api")
def api_cmd() -> None:
    """Run the HTTP API (used by the Electron frontend)."""
    from ghosttraffic.api.server import run
    run()


@cli.command("campaign-create")
@click.option("--id", "cid", required=True)
@click.option("--name", required=True)
@click.option("--target-url", required=True)
@click.option("--extra-url", "extra_urls", multiple=True)
@click.option("--smartlink-selector", default=None)
@click.option("--smartlink-url", default=None)
@click.option("--keyword", "keywords", multiple=True, required=True)
@click.option("--placement", "placements", multiple=True)
@click.option("--daily-session-cap", type=int, default=None)
@click.option("--daily-revenue-cap", type=float, default=None)
@click.option("--view-only/--no-view-only", default=False)
@click.option("--referrer-depth", type=int, default=0)
def campaign_create(cid, name, target_url, extra_urls, smartlink_selector,
                    smartlink_url, keywords, placements,
                    daily_session_cap, daily_revenue_cap,
                    view_only, referrer_depth):
    from urllib.parse import urlparse
    host = urlparse(target_url).hostname or ""
    c = Campaign(
        id=cid, name=name, target_url=target_url, target_hostname=host,
        target_urls_extra=list(extra_urls),
        smartlink_selector=smartlink_selector, smartlink_url=smartlink_url,
        target_keywords=list(keywords),
        adsterra_placement_ids=list(placements),
        daily_session_cap=daily_session_cap,
        daily_revenue_cap=daily_revenue_cap,
        view_only_mode=view_only,
        referrer_chain_depth=referrer_depth,
    )
    CampaignStore().save(c)
    console.print(f"[green]OK[/green] campaign saved: {cid}")


@cli.command("campaign-list")
def campaign_list():
    tbl = Table(title="Campaigns")
    for col in ("id", "name", "target", "keywords", "placements",
                "daily_cap", "view_only"):
        tbl.add_column(col)
    for c in CampaignStore().list():
        tbl.add_row(c.id, c.name, c.target_hostname,
                    str(len(c.target_keywords)),
                    str(len(c.adsterra_placement_ids)),
                    str(c.daily_session_cap or "-"),
                    "yes" if c.view_only_mode else "no")
    console.print(tbl)


@cli.command("plan-day")
@click.argument("campaign_id")
@click.option("--sessions", type=int, default=200)
def plan_day_cmd(campaign_id, sessions):
    from ghosttraffic.scheduler.planner import commit_plan
    camp = CampaignStore().load(campaign_id)
    if not camp:
        console.print(f"[red]no campaign {campaign_id}[/red]")
        return
    n = commit_plan(camp, target_sessions=sessions)
    console.print(f"[green]OK[/green] enqueued {n} jobs for {campaign_id}")


@cli.command("queue-stats")
def queue_stats() -> None:
    from ghosttraffic.scheduler.queue import JobQueue
    console.print(JobQueue().stats())


@cli.command("queue-purge")
def queue_purge() -> None:
    from ghosttraffic.scheduler.queue import JobQueue
    JobQueue().purge()
    console.print("[green]OK[/green] queue cleared")


@cli.command("run-pool")
@click.option("--concurrency", default="auto",
              help="Number of concurrent sessions, or 'auto' to let the RAM governor pick.")
@click.option("--headed/--headless", default=False)
def run_pool(concurrency, headed):
    import logging
    from ghosttraffic.scheduler.pool import WorkerPool
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    # Accept "auto" or an int; the pool handles the resolution via governor.
    c = concurrency
    if isinstance(c, str) and c.isdigit():
        c = int(c)
    pool = WorkerPool(concurrency=c, headless=not headed)
    try:
        asyncio.run(pool.run())
    except KeyboardInterrupt:
        pass


@cli.command("guard-sweep")
def guard_sweep() -> None:
    from ghosttraffic.metrics.guard import MetricsGuard
    camps = [c.id for c in CampaignStore().list()]
    if not camps:
        console.print("[yellow]no campaigns[/yellow]")
        return

    async def run():
        with db_session() as s:
            decisions = await MetricsGuard().sweep(s, camps)
        for cid, d in decisions.items():
            tag = ("[red]PAUSED[/red]" if d.paused
                   else (f"[yellow]x{d.throttle:.2f}[/yellow]" if d.throttle < 1
                         else "[green]OK[/green]"))
            console.print(f"{cid}: {tag}  {d.reasons}")

    asyncio.run(run())


@cli.command("proxy-test")
@click.option("--country", default="US")
@click.option("--profile-id", default="cli-test")
def proxy_test(country, profile_id):
    from ghosttraffic.proxies.router import ProxyRouter, ProxyUnavailable
    try:
        router = ProxyRouter.default()
    except RuntimeError as e:
        console.print(f"[red]no providers:[/red] {e}")
        return
    try:
        lease = router.acquire(profile_id=profile_id, country=country)
    except ProxyUnavailable as e:
        console.print(f"[red]ProxyUnavailable:[/red] {e}")
        return
    ep = lease.endpoint
    console.print(
        f"[green]OK[/green] {ep.provider} host={ep.host}:{ep.port} "
        f"country={ep.country} ip={lease.verified_ip} "
        f"asn={lease.verified_asn} isp={lease.verified_isp}"
    )


@cli.command("fingerprint-dry-run")
@click.option("--limit", type=int, default=3)
def fingerprint_dry_run(limit):
    from ghosttraffic.browser.fingerprint import derive
    from ghosttraffic.browser.stealth import build_init_script
    with db_session() as s:
        rows = s.execute(select(Profile).limit(limit)).scalars().all()
    for p in rows:
        fp = derive(p)
        js = build_init_script(p, fp)
        console.print(
            f"[cyan]{p.label}[/cyan] "
            f"ua='{p.user_agent[:52]}...' webgl={fp.webgl_vendor}/{fp.webgl_renderer} "
            f"unmasked='{fp.webgl_unmasked_renderer}' "
            f"canvas_r/g/b/a={fp.canvas_noise_r}/{fp.canvas_noise_g}/"
            f"{fp.canvas_noise_b}/{fp.canvas_noise_a} "
            f"tz={p.timezone} langs={p.languages} "
            f"init_js_bytes={len(js)}"
        )


@cli.command("export-profiles")
@click.option("--out", type=click.Path(), required=True)
@click.option("--state", type=click.Choice(["nursery", "active", "resting", "retired"]),
              default=None)
def export_profiles_cmd(out, state):
    from ghosttraffic.db.models import ProfileState
    from ghosttraffic.tools.export_import import export_profiles
    st = ProfileState(state) if state else None
    n = export_profiles(out, state=st)
    console.print(f"[green]OK[/green] exported {n} profiles -> {out}")


@cli.command("import-profiles")
@click.option("--in", "in_path", type=click.Path(exists=True), required=True)
def import_profiles_cmd(in_path):
    from ghosttraffic.tools.export_import import import_profiles
    n = import_profiles(in_path)
    console.print(f"[green]OK[/green] imported {n} profiles from {in_path}")


@cli.command("alerts-test")
@click.argument("message", nargs=-1)
def alerts_test(message):
    """Fire a test alert through every configured sink."""
    from ghosttraffic.obs.alerts import alert_sink
    text = " ".join(message) or "GhostTraffic alert pipeline smoke test"

    async def run():
        await alert_sink.emit("test", "cli", text, force=True)
    asyncio.run(run())
    console.print("[green]OK[/green] alert queued")


@cli.command("postback-url")
@click.argument("campaign_id")
@click.option("--host", default="http://localhost:8000",
              help="Public base URL where /postback is reachable.")
def postback_url_cmd(campaign_id: str, host: str):
    """Print the exact Postback URL to paste into Adsterra for a campaign.

    If GT_POSTBACK_SECRET is set, the per-campaign HMAC `sig` is appended; if not,
    no signature is added and anyone with the URL can post. Pick one."""
    from ghosttraffic.postback.receiver import expected_secret_for
    sig = expected_secret_for(campaign_id)
    base = f"{host.rstrip('/')}/postback/{campaign_id}"
    macros = (
        "click_id={subid}"
        "&payout={sum}"
        "&status={status}"
        "&offer_id={offer}"
        "&country={country}"
    )
    url = f"{base}?{macros}" + (f"&sig={sig}" if sig else "")
    console.print(f"[bold cyan]Postback URL for {campaign_id}:[/bold cyan]\n{url}")
    if not sig:
        console.print("[yellow]WARN:[/yellow] no GT_POSTBACK_SECRET — URL is unsigned.")


@cli.command("creepjs-score")
@click.option("--profiles", default=5, show_default=True,
              help="Number of fresh profiles to score.")
@click.option("--headed/--headless", default=False)
def creepjs_score(profiles: int, headed: bool):
    """Launch N stealth sessions against creepjs and print each trust score.
    Needs Playwright + a chromium install; counts as an integration test."""
    from ghosttraffic.stealth_native.creepjs import score_profiles
    results = score_profiles(count=profiles, headed=headed)
    for row in results:
        color = "green" if row["score"] >= 65 else ("yellow" if row["score"] >= 45 else "red")
        console.print(f"[{color}]{row['profile']} → {row['score']}[/{color}]  {row['notes']}")


@cli.command("stealth-native-status")
def stealth_native_status():
    """Report whether curl-impersonate and rebrowser-patched Chromium are ready."""
    from ghosttraffic.stealth_native import (
        curl_impersonate_available, chromium_is_patched, patched_chromium_path,
    )
    ci_ok = curl_impersonate_available()
    cp = patched_chromium_path()
    cp_patched = chromium_is_patched()
    console.print(f"curl-impersonate: {'[green]ready[/green]' if ci_ok else '[red]missing[/red]'}")
    console.print(f"playwright chromium: {cp if cp else '[red]not installed[/red]'}")
    console.print(f"rebrowser-patched:   {'[green]yes[/green]' if cp_patched else '[yellow]no[/yellow]'}")
    if not (ci_ok and cp_patched):
        console.print("\n[dim]Run: bash scripts/install_stealth_native.sh[/dim]")


@cli.command("ram-check")
def ram_check_cmd():
    """Report RAM headroom and recommended concurrency. Run before starting
    the pool to see what the governor will pick."""
    from ghosttraffic.browser.resource_governor import governor
    st = governor.status()
    tbl = Table(title="RAM status")
    for k, v in st.items():
        tbl.add_row(str(k), str(v))
    console.print(tbl)
    tip = (
        "\n[dim]Tips to lower per-session RAM further:\n"
        "  GT_RAM_MODE=low        — disables GPU, WebGL, caps V8 heap at 192MB\n"
        "  GT_RESOURCE_BLOCK_MODE=aggressive — also blocks CSS/XHR 'other'\n"
        "  GT_RAM_PER_SESSION_MB=300 — tell governor to pack tighter[/dim]"
    )
    console.print(tip)


if __name__ == "__main__":
    cli()
