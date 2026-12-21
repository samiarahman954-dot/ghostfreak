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

        if not self.client.available():
            log.warning("adsterra api key missing; guard running blind")
            return decisions

        all_snaps = self.client.today_snapshots()
        for cid in campaign_ids:
            camp = self.campaign_store.load(cid)
            if not camp:
                decisions[cid] = GuardDecision(paused=False, throttle=1.0,
                                               reasons=["campaign_not_found"])
                continue

            own = _filter_for_campaign(all_snaps, camp.adsterra_placement_ids)
            if camp.adsterra_placement_ids and own:
                store.persist(cid, own)

            window = store.rolling_window(cid, hours=6)
            decision = evaluate(window)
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
