"""v237 — KRT AI Intelligence speed (sessions() re-formatted every candle ~1,450× → 38 s on 120 days of 5-min data)."""
import os
import sys
import time
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from krt import intel as IN  # noqa: E402


def test_analyse_fast_on_120_days():
    rng = np.random.default_rng(3)
    idx = []
    for d in pd.bdate_range(end="2026-12-23", periods=120):
        idx += list(pd.date_range(f"{d.date()} 09:15", periods=75, freq="5min"))
    n = len(idx)
    p = 25000 + np.cumsum(rng.normal(0, 8, n))
    d5 = pd.DataFrame({"open": p + rng.normal(0, 3, n), "close": p, "volume": rng.integers(1000, 5000, n).astype(float)}, index=pd.DatetimeIndex(idx))
    d5["high"] = d5[["open", "close"]].max(axis=1) + abs(rng.normal(0, 4, n))
    d5["low"] = d5[["open", "close"]].min(axis=1) - abs(rng.normal(0, 4, n))
    dd = d5.resample("D").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()
    t = time.time()
    R = IN.analyse("NIFTY", d5, dd, d5.index[-1] + pd.Timedelta(minutes=5), kind="INDEX")
    assert R["ok"] and (R.get("ict") or {}).get("ok")
    assert time.time() - t < 6, time.time() - t
    st = R["session"]["window_stats"]
    assert st and st[0]["n"] == 120
