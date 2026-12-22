import json
import os
import sys
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import server as S  # noqa: E402
from krt import fullscan as FS  # noqa: E402


def test_newer_bars_win_over_older_snapshot(monkeypatch):
    monkeypatch.setattr(FS, "C", dict(FS.C))
    FS.C.update(session=pd.Timestamp("2026-12-18"), levels={"OLD": 1}, bars={"OLD": {}}, avgvol={}, swings={}, feat={})
    ok = FS.import_bars({"session": "2026-12-21", "bars": {"A": {"c": [1]}}, "levels": {"A": {"pdh": 1}}, "avgvol": {}, "swings": {}, "feat": {}})
    assert ok and FS.C["session"] == pd.Timestamp("2026-12-21") and "A" in FS.C["levels"] and "OLD" not in FS.C["levels"]
    assert FS.import_bars({"session": "2026-12-17", "bars": {"Z": {}}}) is False          # older one never overwrites


def test_angel_block_backoff_grows():
    from krt import angel_api as AA
    src = open(AA.__file__, encoding="utf-8").read()
    assert "delay = min(120, base * (2 ** (lane.streak - 1)))" in src          # v225 lanes: 15/30/60/120 s candle pause


def test_py_converter():
    o = S._py({"a": np.float64(1.5), "b": np.array([1, 2]), "c": float("nan"), "d": pd.Timestamp("2026-12-21"), "e": [np.int64(3)]})
    assert json.dumps(o) and o["a"] == 1.5 and o["b"] == [1, 2] and o["c"] is None and o["e"] == [3]


def test_fa_restore_from_github_copy(monkeypatch, tmp_path):
    import krt.store as ST
    monkeypatch.setattr(S, "FA_FILE", tmp_path / "none.pkl")
    monkeypatch.setitem(S.FA, "R", None)

    class FakeStore:
        def __init__(self, *a, **k):
            pass

        def load(self):
            return {"R": {"stocks": {"TCS": {"symbol": "TCS"}}, "bt": {}}, "built": "2026-12-20 16:00", "day": "2026-12-20"}
    monkeypatch.setattr(ST, "Store", FakeStore)
    import krt.fnoadv as FAm
    monkeypatch.setattr(FAm, "lists", lambda R: {})
    S.fa_restore()
    assert S.FA["R"] is not None and S.FA["R"]["lib"] == [] and S.FA["built"] == "2026-12-20 16:00"


def test_status_build_marks_interactive():
    src = open(os.path.join(os.path.dirname(__file__), "..", "server.py"), encoding="utf-8").read()
    assert "_iag._TL.fast = True" in src and "_iag._TL.fast = False" in src      # v225: status = fast turn, not the user reserve


def test_v229_features_back():
    src = open(os.path.join(os.path.dirname(__file__), "..", "server.py"), encoding="utf-8").read()
    assert "threading.Thread(target=fa_loop" in src and "F&O Advanced நீக்கப்பட்டது" not in src and "KRT AI Intelligence நீக்கப்பட்டது" not in src
    assert "def _fa_wait():" in src and 'ag_.paused("candle")' in src
