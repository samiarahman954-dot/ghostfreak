"""v0.12.63 — worker_id attribute fix."""
import pathlib


def test_no_self_worker_id_reference():
    """Worker class stores its ID as self.id (not self.worker_id).
    v0.12.57 live_trace integration used self.worker_id and crashed
    every job in production. Guard against regression."""
    src = pathlib.Path("src/ghosttraffic/scheduler/worker.py").read_text(encoding="utf-8")
    assert "self.worker_id" not in src, \
        "worker attribute is 'id', not 'worker_id' — use self.id"


def test_worker_has_id_attribute():
    """Smoke: Worker() exposes .id after construction."""
    from ghosttraffic.scheduler.worker import Worker
    w = Worker(worker_id="w0", headless=True)
    assert hasattr(w, "id")
    assert w.id == "w0"


def test_live_trace_uses_worker_id():
    """live_trace.set_step must be called with worker's id."""
    src = pathlib.Path("src/ghosttraffic/scheduler/worker.py").read_text(encoding="utf-8")
    assert "live_trace.set_step(self.id" in src
    assert "live_trace.clear(self.id)" in src
