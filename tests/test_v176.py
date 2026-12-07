"""v176: 🎯 Strategy 4 V2.0 Adaptive Price Action Sniper (krt/sniper4.py) inside JARVIS · 39 candlestick patterns · 📖 JARVIS knowledge base."""
import pathlib

import numpy as np
import pandas as pd

import server as S
from krt import sniper4 as SN, kb as KB

ROOT = pathlib.Path(__file__).resolve().parents[1]
HTML = (ROOT / "web" / "index.html").read_text()
SRC = (ROOT / "server.py").read_text()


def _bars(rows):
    idx = pd.date_range("2026-12-07 09:15", periods=len(rows), freq="5min")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx)


def _names(rows):
    return {c["name"] for c in SN.candles(_bars(rows))}


def test_candles_single_double_triple():
    base = [[110 - k, 111 - k, 108.5 - k, 109 - k] for k in range(8)]          # falling into the pattern
    assert "Hammer" in _names(base + [[100.8, 102, 97, 101.8]])
    assert "Bullish Engulfing" in _names(base + [[102.5, 103, 101.5, 102], [101.8, 104.2, 101.6, 104]])
    assert "Doji" in _names(base + [[101, 102, 100, 101.02]]) or "Long-legged Doji" in _names(base + [[101, 102, 100, 101.02]])
    assert "Morning Star" in _names(base + [[103, 103.2, 99.2, 99.5], [99.4, 99.8, 98.9, 99.45], [99.6, 102.6, 99.5, 102.4]])
    up = [[100 + k, 101.2 + k, 99.8 + k, 101 + k] for k in range(8)]
    assert "Shooting Star" in _names(up + [[109.2, 112, 108, 108.2]])
    assert len(SN.CANDLE_NAMES) >= 35 and set(SN.CANDLE_NAMES) == set(KB.CANDLES)


def _day(seed=1, drift=0.0, days=6, gap=0.0):
    rng = np.random.default_rng(seed)
    out, px = [], 1000.0
    for di, d in enumerate(pd.bdate_range("2026-11-30", periods=days)):
        idx = pd.date_range(d + pd.Timedelta(hours=9, minutes=15), d + pd.Timedelta(hours=15, minutes=25), freq="5min")
        if di == days - 1:
            px *= 1 + gap / 100
        c = px * np.exp(np.cumsum(rng.normal(drift, 0.0012, len(idx))))
        o = np.r_[px, c[:-1]]
        px = c[-1]
        out.append(pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.0007, "low": np.minimum(o, c) * 0.9993, "close": c,
                                 "volume": rng.integers(1000, 5000, len(idx)).astype(float)}, index=idx))
    return pd.concat(out)


def test_regime_and_score_shape():
    a = SN.analyze(_day(3, drift=0.0012), "X")
    assert a["regime"]["code"] in SN.REG_TXT and {"adx", "pdi", "ndi", "structure"} <= set(a["regime"])
    for s in a["setups"]:
        assert len(s["parts"]) == 9 and 0 <= s["score"] <= 100 and s["m"] in SN.MODELS
        if s["ok"]:
            assert s["rr2"] >= 2 and s["dist_atr"] <= SN.CFG["dist_atr"]


def test_mandatory_filters_reject_regardless_of_score():
    d = _day(5, drift=0.001)
    a = SN.analyze(d, "X", {"event": "US CPI"})
    assert all(not s["ok"] and any("event risk" in r for r in s["reasons"]) for s in a["setups"])


def test_monitor_states():
    d = _day(7)
    px = float(d["close"].iloc[-1])
    c = {"side": "CE", "entry": px, "sl": px * 0.9, "targets": [px * 1.1, px * 1.2, px * 1.3], "level": px * 0.95}
    assert SN.monitor(c, d) in ("Entry Zone Active", "Momentum Increasing", "Momentum Weakening")
    assert SN.monitor(dict(c, sl=px * 1.0001), d) == "Stoploss Triggered"
    assert SN.monitor(dict(c, level=px * 1.05), d) == "False Breakout Warning"


def test_backtest_each_model_no_free_lunch():
    bt = SN.backtest({f"S{i}": _day(20 + i) for i in range(4)})
    assert set(bt) == set(SN.MODELS)
    rs = [v["exp_r"] for v in bt.values() if v["n"] >= 5]
    assert all(r < 0.6 for r in rs)                       # random walk + costs → no big positive edge (no look-ahead)


def test_kb_tamil_and_english():
    assert KB.lookup("hammer என்ன?")[0][1] == "Hammer"
    assert KB.lookup("CHOCH na enna")[0][1].startswith("CHOCH")
    assert "Confirmation" in KB.explain("candle", "Bullish Engulfing")
    assert KB.is_question("FVG பத்தி சொல்லு")


def test_jarvis_kb_routes():
    assert "Hammer" in S.jarvis_kb("hammer என்ன?")
    assert "Strategy 4" in S.jarvis_kb("strategy 4 explain")
    assert "Candlestick" in S.jarvis_kb("all strategies") or "candlestick" in S.jarvis_kb("all strategies").lower()
    assert S.jarvis_kb("TATASTEEL levels") is None                          # live questions still go to JARVIS's scan


def test_old_power_oi_sniper_untouched():
    assert (ROOT / "krt" / "sniper.py").read_text().startswith('"""🎯 POWER OI — KRT INSTITUTIONAL SNIPER V2.0')


def test_server_ui():
    assert "def s4_scan" in SRC and "s4_scan(t0)" in SRC and '"/api/s4"' in SRC and "kb_ = jarvis_kb(q_)" in SRC and "Strategy 4 Sniper ·" in SRC
    st = S.s4_state()
    assert {"calls", "watch", "bt", "models", "candle_names", "record"} <= set(st)
    assert "function s4HTML" in HTML and "function kbHTML" in HTML and "${s4HTML(S4D)}" in HTML and "JARVIS knowledge" in HTML


def test_version():
    assert 'APP_VERSION = "v176"' in SRC and 'const APPV="v176"' in HTML
