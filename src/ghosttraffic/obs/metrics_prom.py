from __future__ import annotations

import threading
from collections import defaultdict


class PromRegistry:
    """Minimal zero-dep Prometheus text-exposition registry. Enough for a
    /metrics endpoint scrape; drop `prometheus_client` in later if you need
    histograms with native percentiles."""

    def __init__(self) -> None:
        self._counters: defaultdict[tuple[str, tuple], float] = defaultdict(float)
        self._gauges: dict[tuple[str, tuple], float] = {}
        self._help: dict[str, str] = {}
        self._kind: dict[str, str] = {}
        self._lock = threading.Lock()

    def _key(self, name: str, labels: dict | None) -> tuple:
        items = tuple(sorted((labels or {}).items()))
        return (name, items)

    def register(self, name: str, kind: str, help_text: str) -> None:
        self._help[name] = help_text
        self._kind[name] = kind

    def inc(self, name: str, labels: dict | None = None, by: float = 1.0) -> None:
        with self._lock:
            self._counters[self._key(name, labels)] += by
            self._kind.setdefault(name, "counter")

    def set_gauge(self, name: str, value: float,
                  labels: dict | None = None) -> None:
        with self._lock:
            self._gauges[self._key(name, labels)] = value
            self._kind.setdefault(name, "gauge")

    def render(self) -> str:
        with self._lock:
            lines: list[str] = []
            seen: set[str] = set()
            for ((name, labels), val) in sorted(self._counters.items()):
                if name not in seen:
                    lines.append(f"# HELP {name} {self._help.get(name, name)}")
                    lines.append(f"# TYPE {name} counter")
                    seen.add(name)
                lines.append(_fmt_line(name, labels, val))
            for ((name, labels), val) in sorted(self._gauges.items()):
                if name not in seen:
                    lines.append(f"# HELP {name} {self._help.get(name, name)}")
                    lines.append(f"# TYPE {name} gauge")
                    seen.add(name)
                lines.append(_fmt_line(name, labels, val))
        return "\n".join(lines) + "\n"


def _fmt_line(name: str, labels: tuple, val: float) -> str:
    if not labels:
        return f"{name} {val}"
    body = ",".join(f'{k}="{_escape(str(v))}"' for k, v in labels)
    return f"{name}{{{body}}} {val}"


def _escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


prom = PromRegistry()

# Default series
prom.register("gt_jobs_completed_total", "counter",
              "Jobs that reached ack state")
prom.register("gt_sessions_total", "counter",
              "ProfileSession rows written")
prom.register("gt_campaign_paused", "gauge",
              "1 if the campaign is paused by the guard")
prom.register("gt_campaign_throttle", "gauge",
              "Guard throttle factor per campaign (1.0 = full speed)")
prom.register("gt_queue_pending", "gauge", "Pending jobs")
prom.register("gt_queue_inflight", "gauge", "In-flight jobs")
prom.register("gt_proxy_canary_total", "counter",
              "Canary outcomes per provider+country")
