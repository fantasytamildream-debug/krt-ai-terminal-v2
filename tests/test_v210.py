import numpy as np
import pandas as pd
import server as S
from krt import fnoadv as FA
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from test_v209 import mk  # noqa: E402


def test_trendline_resistance():
    n = 120
    idx = pd.bdate_range(end="2026-12-18", periods=n)
    x = np.arange(n)
    c = 100 + 5 * np.sin(x / 6) - 0.05 * x                 # falling swing highs
    d = pd.DataFrame({"open": c, "high": c + 1, "low": c - 1, "close": c, "volume": 1e5}, index=idx)
    T = FA.trendlines(FA.frame(d))
    assert T["res"] and T["res"]["slope_pct"] < 0 and T["sup"]


def test_targets_realistic():
    d = FA.with_rs(FA.frame(mk(5)), None)
    P = FA.targets(d, "BULL")
    a = P["atr"]
    assert P["targets"][0] - P["trigger"] <= 2.2 * a and P["targets"][2] - P["trigger"] <= 5.7 * a          # snap ≤ 0.6 ATR
    assert P["stop"] < P["trigger"]


def test_persist_and_restore(monkeypatch, tmp_path):
    D = {f"S{i}": mk(i) for i in range(4)}
    D["NIFTY"] = mk(77)
    monkeypatch.setattr(S, "FA_FILE", tmp_path / "fa.pkl")
    monkeypatch.setattr(S, "_fa_hist", lambda s, inst: (D.get(s), False))
    monkeypatch.setattr(S, "load_inst", lambda p: {"fno": sorted(D), "eq": {k: "1" for k in D}})
    S.FA.update(R=None, busy=False)
    monkeypatch.setattr(S, "_mkt_hours", lambda t=None: False)        # v235: the test must not depend on the clock (fa_build waits in market hours)
    S.fa_build()
    assert (tmp_path / "fa.pkl").exists()
    S.FA.update(R=None, lists=None)
    v = S.fa_view()                                        # restored from disk, no rebuild
    assert v["n"] == 4 and "soon" in v["lists"] and "bigmovers" in v["lists"]


def test_picks_drop_losing_sources(monkeypatch):
    import time
    monkeypatch.setattr(S, "_agent_doc", lambda: [{"name": "OPT · Footprint", "decision": "PAUSE", "n": 30}])
    S.SPD["t"] = time.time()
    S.SPD["d"] = {"flowset": {"best": [{"symbol": "A", "side": "CE", "tier": "BEST", "src": "Footprint"},
                                       {"symbol": "B", "side": "CE", "tier": "BEST", "src": "Breakout CE"}]}}
    p = S.agent_picks()
    assert [x["symbol"] for x in p] == ["B"] and S.AGT["dropped"]
    S.SPD["d"] = None


def test_tab_order_and_chart():
    h = open("web/index.html").read()
    i = [h.index(f'data-p="{k}"') for k in ("cl", "pt", "tri", "cc")]
    assert i == sorted(i)
    assert "function faDraw(" in h and "/lwc.js" in h
    import os
    assert os.path.getsize("web/lwc.js") > 100000
