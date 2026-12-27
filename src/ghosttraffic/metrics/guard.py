from __future__ import annotations

import logging
from dataclasses import dataclass

from ghosttraffic.campaigns.store import CampaignStore
from ghosttraffic.db.models import MetricSnapshot
from ghosttraffic.metrics.adsterra import AdsterraClient
from ghosttraffic.metrics.models import AdsterraSnapshot
from ghosttraffic.metrics.store import MetricsStore
from ghosttraffic.obs.alerts import alert_sink
from ghosttraffic.obs.metrics_prom import prom

log = logging.getLogger(__name__)


@dataclass
class GuardDecision:
    paused: bool
    throttle: float
    reasons: list[str]


def _avg(nums: list[float]) -> float:
    return sum(nums) / len(nums) if nums else 0.0


def evaluate(snaps: list[MetricSnapshot]) -> GuardDecision:
    reasons: list[str] = []
    paused = False
    throttle = 1.0

    if not snaps:
        return GuardDecision(paused=False, throttle=1.0, reasons=["no_data"])

    if any(s.ivt_flagged for s in snaps[-6:]):
        reasons.append("ivt_flagged")
        paused = True

    ctrs = [s.ctr for s in snaps if s.impressions > 50]
    if ctrs:
        avg_ctr = _avg(ctrs)
        if avg_ctr > 0.06:
            reasons.append(f"ctr_too_high:{avg_ctr:.3f}")
            paused = True
        elif avg_ctr > 0.04:
            reasons.append(f"ctr_warn:{avg_ctr:.3f}")
            throttle = min(throttle, 0.5)

    cpms = [s.cpm for s in snaps if s.impressions > 100]
    if len(cpms) >= 6:
        early = _avg(cpms[: len(cpms) // 2])
        late = _avg(cpms[len(cpms) // 2:])
        if early > 0 and late < early * 0.5:
            reasons.append(f"cpm_drop:{early:.2f}->{late:.2f}")
            throttle = min(throttle, 0.3)

    by_geo: dict[str, int] = {}
    for s in snaps:
        if s.country:
            by_geo[s.country] = by_geo.get(s.country, 0) + s.impressions
    total = sum(by_geo.values())
    if total > 500:
        top = max(by_geo.values())
        if top / total > 0.85:
            reasons.append("geo_concentration")
            throttle = min(throttle, 0.6)

    return GuardDecision(paused=paused, throttle=throttle, reasons=reasons)


def _filter_for_campaign(snaps: list[AdsterraSnapshot],
                         placement_ids: list[str]) -> list[AdsterraSnapshot]:
    if not placement_ids:
        return []
    wanted = set(str(p) for p in placement_ids)
    return [s for s in snaps if s.placement_id in wanted]


class MetricsGuard:
    def __init__(self, client: AdsterraClient | None = None,
                 campaign_store: CampaignStore | None = None) -> None:
        self.client = client or AdsterraClient()
        self.campaign_store = campaign_store or CampaignStore()

    async def sweep(self, session, campaign_ids: list[str]) -> dict[str, GuardDecision]:
        store = MetricsStore(session)
        decisions: dict[str, GuardDecision] = {}

        # v0.12.109 — per-tenant snapshot cache. When chef runs 3-5
        # publisher accounts, each with its own ADSTERRA_API_KEY_<T>,
        # cache the daily snapshots per tenant so we only hit each
        # tenant's API once per sweep even if N campaigns share it.
        tenant_snaps: dict[str | None, list] = {}
        shared_available = self.client.available()
        if shared_available:
            tenant_snaps[None] = self.client.today_snapshots()

        # v0.12.109 — prolonged-outage safe mode. If the last successful
        # Adsterra sync was > 6h ago AND there's been at least one fail
        # since, the guard switches EVERY campaign to safe-mode
        # throttle=0.5 to contain damage until sync recovers.
        _OUTAGE_SAFE_SEC = 6 * 3600
        try:
            from ghosttraffic.metrics.adsterra import sync_status
            snap = sync_status.snapshot()
            ok_age = snap.get("last_ok_age_s")
            outage = (ok_age is not None and ok_age >= _OUTAGE_SAFE_SEC
                      and snap.get("consecutive_fails", 0) > 0)
        except Exception:
            outage = False
        if outage:
            log.warning("adsterra sync prolonged outage; safe-mode engaged")

        for cid in campaign_ids:
            camp = self.campaign_store.load(cid)
            if not camp:
                decisions[cid] = GuardDecision(paused=False, throttle=1.0,
                                               reasons=["campaign_not_found"])
                continue

            tenant = getattr(camp, "publisher_tenant", None) or None
            if tenant not in tenant_snaps:
                try:
                    tclient = type(self.client)(tenant=tenant)
                    tenant_snaps[tenant] = (tclient.today_snapshots()
                                              if tclient.available() else [])
                except Exception as _e:
                    log.warning("adsterra tenant %s fetch failed: %r",
                                tenant, _e)
                    tenant_snaps[tenant] = []
            if not tenant_snaps[tenant] and not shared_available:
                # v0.12.109 — local-fallback guard. When Adsterra API is
                # unreachable or we have no key, derive a coarse decision
                # from LOCAL signals so chef isn't running at full throttle
                # blind. Safe mode:
                #   - consecutive_failures >= cooldown_fail_threshold → pause
                #   - consecutive_block_hits >= 2 → half-throttle
                #   - otherwise run at 0.75× throttle (soft safety margin)
                local_state = MetricsStore(session).get_state(cid)
                local_reasons = ["adsterra_api_unavailable:local_fallback"]
                paused = False
                throttle = 0.75
                if (local_state.consecutive_failures >=
                        camp.cooldown_fail_threshold):
                    paused = True
                    local_reasons.append("local:consecutive_failures")
                elif getattr(local_state, "consecutive_block_hits", 0) >= 2:
                    throttle = 0.5
                    local_reasons.append("local:block_hits")
                decisions[cid] = GuardDecision(
                    paused=paused, throttle=throttle,
                    reasons=local_reasons,
                )
                continue
            all_snaps = tenant_snaps[tenant] or tenant_snaps.get(None, [])

            own = _filter_for_campaign(all_snaps, camp.adsterra_placement_ids)
            if camp.adsterra_placement_ids and own:
                store.persist(cid, own)

            window = store.rolling_window(cid, hours=6)
            decision = evaluate(window)
            # v0.12.109 — apply prolonged-outage safe mode. We don't
            # pause (chef wants ad fills continuing) but we cap throttle
            # at 0.5× until sync comes back.
            if outage and not decision.paused:
                decision.throttle = min(decision.throttle, 0.5)
                decision.reasons = list(decision.reasons) + [
                    "sync_outage_safe_mode"
                ]
            prev = store.get_state(cid)
            was_paused = prev.paused

            store.set_state(cid,
                            paused=decision.paused,
                            throttle=decision.throttle,
                            alert=",".join(decision.reasons) or None)
            decisions[cid] = decision

            prom.set_gauge("gt_campaign_paused",
                           1.0 if decision.paused else 0.0, {"campaign": cid})
            prom.set_gauge("gt_campaign_throttle",
                           float(decision.throttle), {"campaign": cid})

            if decision.paused:
                log.warning("GUARD PAUSED %s reasons=%s", cid, decision.reasons)
                if not was_paused:
                    await alert_sink.emit(
                        "guard_pause", cid,
                        f"paused: {', '.join(decision.reasons)}",
                    )
            elif decision.throttle < 1.0:
                log.info("GUARD THROTTLED %s factor=%.2f reasons=%s",
                         cid, decision.throttle, decision.reasons)
        return decisions
