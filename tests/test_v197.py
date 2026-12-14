"""v197: gold-zone engine + history check · Chart Room PRO (index cards, all-stock strip, bias, jackpot, gold-zone block, recommendation,
history table, CE/PE plans, gold-zone call box) · full-screen + pinch zoom · line-break glow · cleaner candle tags · index volume KeyError fix."""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from krt import goldzone as GZ  # noqa: E402
from krt import master as M  # noqa: E402
from test_v186 import _range_df  # noqa: E402

HTML = (ROOT / "web" / "index.html").read_text()
SRC = (ROOT / "server.py").read_text()


def _swings(final_cross=True):
    rng = np.random.default_rng(7)
    seg, p = [], 25600.0
    for _ in range(30):
        seg += list(np.linspace(p, p + 300, 40)) + list(np.linspace(p + 300, p + 140, 15)) + list(np.linspace(p + 140, p + 420, 30))
        p = p + 160
        seg += list(np.linspace(p + 260, p, 20))
    p0 = seg[-1]
    seg += list(np.linspace(p0, p0 + 330, 45)) + list(np.linspace(p0 + 330, p0 + 150, 22)) + [p0 + 150, p0 + 185]
    c = np.array(seg) + rng.normal(0, 3, len(seg))
    o = np.r_[c[0], c[:-1]]
    if final_cross:
        c[-1] = o[-1] + 45
    idx = pd.date_range("2026-11-01 09:15", periods=len(c), freq="5min")
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) + 5, "low": np.minimum(o, c) - 5, "close": c}, index=idx)


def test_levels_math():
    lv = GZ.levels(200.0, 100.0, True)
    assert lv["zone"] == [138.2, 150.0] and lv["t1"] == 200.0 and abs(lv["t2"] - 227.2) < 1e-9 and abs(lv["t3"] - 261.8) < 1e-9
    assert abs(lv["sl"] - (200 - 78.6 - 5)) < 1e-9
    dn = GZ.levels(200.0, 100.0, False)
    assert dn["zone"] == [150.0, 161.8] and dn["t1"] == 100.0 and dn["t2"] < 100


def test_strong_buy_with_history_and_no_index_volume():
    g = GZ.analyse(_swings(), "NIFTY")                  # no volume column (index spot)
    assert g["state"] == "STRONG BUY" and g["side"] == "CE" and g["rec"].startswith(("STRONG BUY", "BUY", "MISSED"))
    st = g["stats"]
    assert st["n"] >= 5 and st["CE"]["n"] >= 5 and st["t1"] is not None
    assert g["t1"] > g["entry"] > g["sl"] and g["t3"] > g["t2"] > g["t1"]
    for e in g["history"]:
        assert e["side"] in ("CE", "PE") and e["result"]
    if g["jackpot"]:
        assert g["rr"] >= 1.2 and st["CE"]["t1"] >= 65


def test_history_never_looks_ahead():
    df = _swings()
    ev_full, _ = GZ.history(df)
    ev_cut, _ = GZ.history(df.iloc[:-100])
    cut_i = {e["i"] for e in ev_cut}
    for e in ev_full:
        if e["i"] < len(df) - 101 - 40:                  # signals whose outcome window ends before the cut are identical
            assert e["i"] in cut_i


def test_wait_state_when_no_pullback():
    n = 200
    c = np.linspace(100, 160, n)
    df = pd.DataFrame({"open": c - 0.1, "high": c + 0.3, "low": c - 0.3, "close": c}, index=pd.date_range("2026-12-01 09:15", periods=n, freq="5min"))
    g = GZ.analyse(df, "X")
    assert g["rec"] == "WAIT"


def test_master_handles_missing_volume():
    d = _range_df(n=900).drop(columns=["volume"])
    df5 = _swings().tail(300)
    r = M.decide({"symbol": "NIFTY", "px": float(df5["close"].iloc[-1]), "_daily": d, "intra": {}}, df5, d, live=True, data_age_s=10)
    assert r["intraday"]["decision"]


def test_server_wiring():
    for f in ("def gold_zone_card", "def gold_zone_charts", "def gold_zone_df", "def stock_strip", '"strip": stock_strip()', 'SP._msg("gz"',
              'r["gz"] = gold_zone_card', "gold_zone_charts(CR, t)"):
        assert f in SRC, f


def test_server_gold_zone_card_runs():
    import server as S
    g = S.gold_zone_card("TESTGZ", pd.Timestamp("2026-12-14 10:00"), _swings(), opt=False)
    assert g and "ago" in g and all("ago" in e for e in g["history"])
    rows = S.stock_strip()
    assert isinstance(rows, list)


def test_ui_wiring():
    for f in ("function crProHTML", "function gzSideHTML", "function gzCallBox", "function gzMarkOv", "function gzToFib", "function gzActive",
              "MARKET BIAS", "JACKPOT SETUP ALERT", "GOLD ZONE (Entry Block)", "TRADE RECOMMENDATION", "HISTORICAL ANALYSIS (same rule",
              "CE (Buy plan)", "PE (Sell plan)", "function advFS", "⛶ பெரிசா", "v197 pinch = zoom", "function advBreakGlow", "BREAKOUT ↑ CE",
              "gzstrip", "@keyframes gzmq", 'gz:["🟡 Gold zone",1]', '"cx","gz"].includes(m.kind)', "gold zone ${esc(G0.side)} side-க்கு எதிர்",
              "best[m.j]", "gzSideHTML({gz:h.gz"):
        assert f in HTML, f
