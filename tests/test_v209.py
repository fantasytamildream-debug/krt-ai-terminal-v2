"""v209 🚀 F&O Advanced Level — engine is causal (no look-ahead), every list / detail builds from real-shaped daily data."""
import json
import numpy as np
import pandas as pd
import server as S
from krt import fnoadv as FA


def mk(seed, n=1100, drift=0.0004):
    r = np.random.default_rng(seed)
    idx = pd.bdate_range(end="2026-12-18", periods=n)
    c = 100 * np.exp(np.cumsum(r.normal(drift, 0.02, n)))
    o = c * (1 + r.normal(0, 0.005, n))
    h = np.maximum(o, c) * (1 + np.abs(r.normal(0, 0.01, n)))
    l = np.minimum(o, c) * (1 - np.abs(r.normal(0, 0.01, n)))
    return pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": r.uniform(1e5, 3e5, n)}, index=idx)


def test_no_lookahead():
    d = FA.with_rs(FA.frame(mk(1)), mk(99))
    s1 = FA.signals(d)
    d2 = FA.with_rs(FA.frame(mk(1).iloc[:-50]), mk(99).iloc[:-50])
    s2 = FA.signals(d2)
    assert (s1.iloc[:-50].values == s2.values).all()              # cutting the future never changes a past signal


def test_breakout_detected():
    df = mk(3, 400)
    c = df["close"].values.copy()
    c[-60:-1] = c[-61]                                            # flat base
    df.loc[df.index[-60:-1], ["open", "close"]] = c[-61]
    df.loc[df.index[-60:-1], "high"] = c[-61] * 1.01
    df.loc[df.index[-60:-1], "low"] = c[-61] * 0.99
    df.loc[df.index[-1], ["open", "low", "close", "high"]] = [c[-61] * 1.0, c[-61] * 0.995, c[-61] * 1.06, c[-61] * 1.065]
    df.loc[df.index[-1], "volume"] = 2e6
    d = FA.with_rs(FA.frame(df), None)
    today = [k for k, v in FA.signals(d).iloc[-1].items() if v]
    assert "Flat base breakout" in today and "Darvas box breakout" in today


def test_server_build_and_views(monkeypatch):
    D = {f"S{i}": mk(i) for i in range(6)}
    D["NIFTY"] = mk(77)
    monkeypatch.setattr(S, "hist_daily", lambda s: (D.get(s), "test"))
    monkeypatch.setattr(S, "load_inst", lambda p: {"fno": sorted(list(D) + ["BANKNIFTY"]), "eq": {k: "1" for k in D}})
    monkeypatch.setattr(S.time, "sleep", lambda x: None)
    S.FA.update(R=None, busy=False)
    monkeypatch.setattr(S, "_mkt_hours", lambda t=None: False)        # v235: the test must not depend on the clock (fa_build waits in market hours)
    S.fa_build()
    assert S.FA["R"] and S.FA["err"] is None and S.FA["total"] == 6
    v = S.fa_view()
    json.dumps(v)
    assert v["n"] == 6 and v["bt"] and "NIFTY" not in v["all"]
    d = S.fa_stock("S1")
    json.dumps(d)
    assert d["ok"] and len(d["bars"]) == 500 and "trend" in d and "jackpot_checks" in d["stock"] and d["projection"]["horizons"] and d["match"]["n"] > 0


def test_frontend():
    h = open("web/index.html").read()
    assert 'data-p="fa"' in h and 'id="p-fa"' in h            # v229: back
