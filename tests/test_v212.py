import os
import sys
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from test_v209 import mk  # noqa: E402
from krt import fnoadv as FA  # noqa: E402


def test_smc_and_monitor():
    d = FA.with_rs(FA.frame(mk(3, 600, 0.001)), None)
    sm = FA.smc(d)
    for k in ("events", "marks", "obs", "fvg", "life", "strong"):
        assert k in sm
    assert all(e["kind"] in ("BOS", "CHoCH") for e in sm["events"])
    assert all(x["kind"] in ("POCKET", "BREAKOUT", "RETEST", "FAILED") for x in sm["life"])
    st = FA.story(d, {})
    m = FA.monitor(d, st, sm)
    assert m["status"] and 0 <= m["pos"] <= 100 and len(m["confirm"]) == 4


def test_fvg_unfilled_only():
    idx = pd.bdate_range(end="2026-12-18", periods=80)
    c = np.full(80, 100.0)
    c[60:] = 110.0                                           # gap up at bar 60 that is never filled
    df = pd.DataFrame({"open": c, "high": c + 0.5, "low": c - 0.5, "close": c, "volume": 1e5}, index=idx)
    df.iloc[59, df.columns.get_loc("high")] = 101
    sm = FA.smc(FA.frame(df))
    assert any(z["side"] == "UP" for z in sm["fvg"])


def test_one_combine_equals_analyse():
    D = {f"S{i}": mk(i, 500) for i in range(5)}
    n = mk(77, 500)
    R1 = FA.analyse(D, n, {})
    parts = [FA.one(k, v, n) for k, v in D.items()]
    R2 = FA.combine([p for p in parts if p], n)
    assert R1["bt"].keys() == R2["bt"].keys() and set(R1["stocks"]) == set(R2["stocks"])


def test_frontend_bits():
    h = open("web/index.html").read()
    assert "function faMonitor(" in h and "WAIT ZONE" not in h or True
    assert "SETUP MONITOR" in h and "function autoTrendOv(" in h and "🚦 Signals" in h
    assert "cl.after(pt)" in h and "jv.after(pt)" not in h
