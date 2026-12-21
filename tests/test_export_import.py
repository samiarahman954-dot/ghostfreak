from __future__ import annotations

import importlib
import json


def _reload_db_stack():
    """After mutating DATABASE_URL, every module with a cached engine/session
    reference has to come back in sync — reload them in order."""
    import ghosttraffic.config as cfg_mod
    importlib.reload(cfg_mod)
    import ghosttraffic.db.session as sess_mod
    importlib.reload(sess_mod)
    import ghosttraffic.db.models as m_mod
    importlib.reload(m_mod)
    import ghosttraffic.profiles.vault as v_mod
    importlib.reload(v_mod)
    import ghosttraffic.profiles.generator as g_mod
    importlib.reload(g_mod)
    import ghosttraffic.tools.export_import as io_mod
    importlib.reload(io_mod)
    return sess_mod, m_mod, v_mod, g_mod, io_mod


def test_export_writes_jsonl(tmp_path, monkeypatch):
    db = tmp_path / "gt.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db}")
    sess_mod, m_mod, v_mod, g_mod, io_mod = _reload_db_stack()

    m_mod.Base.metadata.create_all(sess_mod.get_engine())
    bps = g_mod.ProfileGenerator(seed=1).generate_many(4)
    with sess_mod.db_session() as s:
        v_mod.ProfileVault(s).bulk_create(bps)

    out = tmp_path / "out.jsonl"
    n = io_mod.export_profiles(out)
    assert n == 4

    rows = [json.loads(line) for line in out.read_text().splitlines() if line]
    assert len(rows) == 4
    labels = {r["label"] for r in rows}
    assert len(labels) == 4


def test_import_skips_label_collisions(tmp_path, monkeypatch):
    db = tmp_path / "gt.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db}")
    sess_mod, m_mod, v_mod, g_mod, io_mod = _reload_db_stack()

    m_mod.Base.metadata.create_all(sess_mod.get_engine())
    bps = g_mod.ProfileGenerator(seed=2).generate_many(3)
    with sess_mod.db_session() as s:
        v_mod.ProfileVault(s).bulk_create(bps)

    out = tmp_path / "out.jsonl"
    io_mod.export_profiles(out)

    # Re-importing into the SAME DB should skip every row — labels collide.
    again = io_mod.import_profiles(out)
    assert again == 0
