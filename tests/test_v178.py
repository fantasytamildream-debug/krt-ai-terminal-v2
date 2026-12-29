"""v178: 🥈 high-win silver box · Spider suggestions re-planned (1R/2R/3R) · 20-min coaching pulse · advanced chart (zoom / crosshair /
auto BUY-SELL) · more real daily patterns (double top/bottom, H&S, triangles, flags) with BUY/SELL blink + trade-plan panel."""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import server as S  # noqa: E402
from krt import spider as SP, chartpat as CP  # noqa: E402

SRC = (ROOT / "server.py").read_text()
HTML = (ROOT / "web" / "index.html").read_text()


def _c(src, pnl, day="2026-12-01", st="T3 DONE"):
    return {"source_label": src, "pnl_lot": pnl, "status": st, "date": day, "kind": "X"}


def test_elite_sources_auto_and_pinned():
    import pytest
    pytest.skip("v182: the high-win box is now ONLY the owner's 7 strategies — see test_v182.test_whitelist")
    calls = [_c("👑 Money Machine", 1000)] * 4 + [_c("👑 Money Machine", -500)] + [_c("Bad", -100)] * 5 + [_c("🟠 Strong Break", -200)] * 3
    tri = [{"engine": "INDEX", "lead": "Support & resistance §3.14", "status": "T2 HIT", "pnl": 3000, "date": "2026-12-02"}] * 5
    E = SP.elite_sources(calls, tri, "2026-12-07")
    assert E["calls|👑 Money Machine"]["auto"] and E["calls|👑 Money Machine"]["win"] == 80
    assert "calls|Bad" not in E
    assert E["calls|🟠 Strong Break"]["pinned"] and not E["calls|🟠 Strong Break"]["auto"] and "pinned" in E["calls|🟠 Strong Break"]["why"]
    assert E["trident|INDEX · Support & resistance §3.14"]["pinned"]
    assert SP.is_pinned("calls", "V4 ⚡ ICT Silver Bullet + Index OI") and not SP.is_pinned("calls", "Top Movers")


def test_silver_calls_and_entry_advice():
    E = {}
    c = {"date": "d", "time": "10:00", "source_label": "🔮 Index Jackpot", "status": "OPEN", "entry": 10, "sl": 8, "targets": [12, 14], "ltp": 10.1,
         "exch": "NFO", "token": "1", "symbol": "NIFTY", "side": "CE"}
    S_ = SP.silver_calls([c], [], E, "d", "10:05")
    assert len(S_) == 1 and S_[0]["state"] == "ENTRY" and S_[0]["token"] == "1"
    assert SP.silver_calls([c], [], E, "d", "15:45") == []                    # NSE call after the close → not shown
    assert SP.entry_advice(10, 8, [12], 11.0, "OPEN")[0] == "LATE"
    assert SP.entry_advice(10, 8, [12], 9.0, "OPEN")[0] == "WEAK"
    assert SP.entry_advice(10, 11, [12], 11.5, "OPEN")[0] == "DONE"              # trailed SL above entry


def test_sug_plan_replans_targets_not_stop():
    g, T, rp = SP.sug_plan(10, 9, 100, [10.5, 11])
    assert rp and T[1] >= 12 and g["ok"] and g["rr2"] >= 1.5
    g, T, rp = SP.sug_plan(10, 9, 100, [12, 14, 16])
    assert not rp and T == [12, 14, 16]


def test_pulse_every_20_min_and_answer():
    now = pd.Timestamp("2026-12-07 12:50")
    m = SP.pulse({"nifty_pct": 0.3, "coach_good": ["X 100 CE"], "silver_n": 1}, now)
    assert m and m[0]["kind"] == "pulse" and "X 100 CE" in m[0]["text"] and m[0]["key"].endswith("|38")
    assert SP.pulse({}, pd.Timestamp("2026-12-06 12:50")) == []                  # Sunday
    assert SP.intent("entha call edukalam") == "which_call"
    good, avoid = SP.coach_lines([{"symbol": "A", "strike": 100, "side": "CE", "entry": 10, "sl": 8, "targets": [12], "ltp": 10.1, "status": "OPEN"},
                                  {"symbol": "B", "strike": 50, "side": "PE", "entry": 10, "sl": 8, "targets": [12], "ltp": 13, "status": "OPEN"}])
    assert "A 100 CE" in good[0] and "B 50 PE" in avoid[0]


def _df(c):
    c = np.asarray(c, float)
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.004, "low": np.minimum(o, c) * 0.996, "close": c, "volume": 1e5},
                        index=pd.bdate_range("2025-01-01", periods=len(c)))


def test_double_bottom_and_head_shoulders_found():
    down = np.linspace(130, 100, 30)
    w = np.r_[down, np.linspace(100, 112, 12), np.linspace(112, 100.5, 12), np.linspace(100.5, 110, 10)]
    p = CP.double_bottom(_df(np.r_[np.full(40, 130), w]))
    assert p and p["side"] == "CE" and p["kind"] == "dbot" and 110 <= p["level"] <= 114
    up = np.linspace(80, 100, 30)
    hs = np.r_[np.full(40, 80), up, np.linspace(100, 92, 8), np.linspace(92, 110, 10), np.linspace(110, 92, 10), np.linspace(92, 101, 8), np.linspace(101, 95, 5)]
    q = CP.head_shoulders(_df(hs))
    assert q and q["side"] == "PE" and q["kind"] == "hs" and len(q["pts"]) == 5


def test_status_is_side_aware():
    df = _df(np.r_[np.full(60, 100), np.linspace(100, 90, 5)])
    p = CP._status({"kind": "dtop", "side": "PE", "level": 95.0}, df)
    assert p["status"] == "BREAKOUT" and p["dist"] > 0 and p["reversal"]


def test_server_and_ui_wiring():
    assert "def pat_option_plan" in SRC and '"/api/patterns/plan"' in SRC and "SP.silver_calls" in SRC and "SP.pulse(cur, t)" in SRC
    assert "\"min_score\": 6" in SRC and "SP.sug_plan" in SRC
    for k in ("function advChart", "function advSignals", "function silverBlock", "function patPlanOpen", "TRADE PLAN", "BUY SIGNAL",
              "blinkbuy", "blinksell", ".silverbox", "advChart(\"lk\"", "HIGH-WIN CALLS"):          # v255: Spider ask chips removed (user request)
        assert k in HTML, k


def test_version():
    assert 'APP_VERSION = "v' in SRC and 'const APPV="v' in HTML
