"""v239 — NIFTY 30-min change + day high/low for the page light (a slow −140 → 0 grind must light up)."""
import os
import sys
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import server as S  # noqa: E402


def test_rise_ctx_has_n30_and_day_range(monkeypatch):
    idx = pd.date_range("2026-12-23 09:15", periods=40, freq="5min")
    c = np.r_[np.linspace(25465, 25320, 25), np.linspace(25320, 25440, 15)]
    nf = pd.DataFrame({"open": c, "high": c + 5, "low": c - 5, "close": c, "volume": 1.0}, index=idx)
    monkeypatch.setitem(S.WT["frames"], "NIFTY", (0, nf))
    monkeypatch.setitem(S.TICK, "items", {"NIFTY": {"ltp": 25440, "pct": -0.1}})
    monkeypatch.setitem(S.TICK, "t", "12:35:00")
    monkeypatch.setattr(S.FF, "clock", lambda: pd.Timestamp("2026-12-23 12:35:10"))
    x = S.rise_ctx(["TCS"])
    assert x["n15"] > 0 and x["n30"] > 0
    assert x["nfx"]["lo"] == 25315.0 and x["nfx"]["off_lo"] >= 0.4      # 0.49 % off the day's low → the UP light condition
    monkeypatch.setitem(S.TICK, "t", "09:00:00")                          # stale tick → no day-range (never light on old data)
    assert S.rise_ctx(["TCS"])["nfx"] is None
