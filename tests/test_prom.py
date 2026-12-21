from __future__ import annotations

from ghosttraffic.obs.metrics_prom import PromRegistry


def test_counter_and_gauge_render():
    r = PromRegistry()
    r.register("gt_test_counter", "counter", "test counter")
    r.register("gt_test_gauge", "gauge", "test gauge")
    r.inc("gt_test_counter", {"a": "1"})
    r.inc("gt_test_counter", {"a": "1"}, by=3)
    r.inc("gt_test_counter", {"a": "2"})
    r.set_gauge("gt_test_gauge", 7.5, {"env": "dev"})

    txt = r.render()
    assert "# HELP gt_test_counter" in txt
    assert "# TYPE gt_test_counter counter" in txt
    assert 'gt_test_counter{a="1"} 4' in txt
    assert 'gt_test_counter{a="2"} 1' in txt
    assert 'gt_test_gauge{env="dev"} 7.5' in txt


def test_label_escaping():
    r = PromRegistry()
    r.register("gt_bad", "counter", "test")
    r.inc("gt_bad", {"msg": 'he said "hi"\n'})
    txt = r.render()
    assert r'\"hi\"' in txt
    assert "\\n" in txt
