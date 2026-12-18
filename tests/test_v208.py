"""v208 · GU CLASSIC on GAMMA-UNWIND 0.9.2 gates: zone proximity (not 'must cross'), direction any(VWAP, 25-min drift),
unwind (premium up since the OI peak), liquidity; NIFTY-D20 is info only."""
import numpy as np
import pandas as pd
from krt import gamma_unwind as G


def _df(n=30, base=10.0):
    idx = pd.date_range("2026-12-18 09:15", periods=n, freq="5min")
    c = np.full(n, base)
    c[-6:-1] = base + 0.02                      # quiet base
    c[-1] = base * 1.15                         # premium jump
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) + 0.05
    l = np.minimum(o, c) - 0.05
    v = np.full(n, 3000.0)
    v[-3:] = 9000.0
    return pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": v}, index=idx)


def _c(**k):
    c = {"side": "CE", "edge": 1000.0, "zone": [1000.0, 1020.0], "atr_pct": 3.0, "dte": 8, "oi": 10 ** 6, "lot": 500}
    c.update(k)
    return c


def test_gates_pass_near_zone_without_cross():
    df = _df()
    oi = [100000] * 18 + [100000 - 1500 * i for i in range(1, 13)]      # peak then falling ~18 %
    ul = {"close5": 990.0, "vwap5": 985.0, "drift6": 2.0, "close15": 990.0, "vwap": 985.0}   # 1 % BELOW the resistance edge
    r = G.classic_eval(_c(), df, oi, ul, {}, pd.Timestamp("2026-12-18 11:00"), "DOWN")
    ck = r["checks"]
    zone = [k for k in ck if k.startswith("Zone")][0]
    assert ck[zone] is True and r["zone_lim"] == 1.5
    assert any(k.startswith("Direction") and v for k, v in ck.items())
    assert ck["Unwind · premium OI-peak-க்கு அப்புறம் ஏறியது"] is True
    assert not any("D20" in k for k in ck)                      # info only now
    assert r["info"]["NIFTY-D20 trend (info)"] is False


def test_zone_too_far_and_direction_against():
    df = _df()
    oi = [100000] * 18 + [100000 - 1500 * i for i in range(1, 13)]
    ul = {"close5": 960.0, "vwap5": 970.0, "drift6": -3.0}       # 4 % away, below VWAP, falling
    r = G.classic_eval(_c(), df, oi, ul, {}, pd.Timestamp("2026-12-18 11:00"), "UP")
    ck = r["checks"]
    assert [v for k, v in ck.items() if k.startswith("Zone")] == [False]
    assert [v for k, v in ck.items() if k.startswith("Direction")] == [False]
    assert r["ok"] is False


def test_liquidity_and_cutoff():
    df = _df()
    df["volume"] = 100.0                                         # 0.2 lots avg
    r = G.classic_eval(_c(), df, [5] * 30, {"close5": 1000.0}, {}, pd.Timestamp("2026-12-18 15:10"), None)
    assert [v for k, v in r["checks"].items() if k.startswith("Liquidity")] == [False]
    assert r["checks"]["Time 9:30–3:15"] is True
