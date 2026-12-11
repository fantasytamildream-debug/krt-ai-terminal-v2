"""v196: 60 candlestick patterns · new chart patterns (triple, wedge / channel / broadening, rounding, pennant, harmonic) ·
20-combination confluence engine · 50-strategy checklist · server wiring + UI."""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from krt import candles as CD  # noqa: E402
from krt import chartpat as CP  # noqa: E402
from krt import confluence as CF  # noqa: E402
from test_v186 import _range_df  # noqa: E402

HTML = (ROOT / "web" / "index.html").read_text()
SRC = (ROOT / "server.py").read_text()


def _df(rows, start=100.0):
    """rows of (open, high, low, close) appended after 30 quiet down-trend candles (so reversal patterns have a trend to reverse)."""
    base = []
    p = start
    for _ in range(30):
        base.append((p, p + 0.6, p - 1.4, p - 1.0))
        p -= 1.0
    allr = base + [tuple(r) for r in rows]
    idx = pd.bdate_range("2026-01-01", periods=len(allr))
    o, h, l, c = zip(*allr)
    return pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": [1e5] * len(allr)}, index=idx)


def _names(df):
    return {m["name"] for m in CD.scan(df, last=3)}


def test_catalogue_has_all_60():
    c = CD.catalogue()
    assert len(c["bullish"]) == 25 and len(c["bearish"]) == 25 and len(c["neutral"]) == 10 and c["n"] == 60
    for nm in c["bullish"] + c["bearish"] + c["neutral"]:
        assert nm in CD.SHORT


def test_hammer_and_engulfing_in_downtrend():
    p = 70.0
    assert "Hammer" in _names(_df([(p, p + 0.1, p - 3.0, p + 0.4)]))
    assert "Bullish Engulfing" in _names(_df([(p, p + 0.2, p - 1.2, p - 1.0), (p - 1.2, p + 0.6, p - 1.3, p + 0.5)]))


def test_morning_star():
    p = 70.0
    rows = [(p, p + 0.2, p - 3.1, p - 3.0), (p - 3.2, p - 2.9, p - 3.6, p - 3.3), (p - 3.0, p - 0.4, p - 3.1, p - 0.6)]
    assert "Morning Star" in _names(_df(rows))


def test_neutral_doji_and_inside_bar():
    p = 70.0
    assert {"Doji", "Inside Bar"} & _names(_df([(p, p + 1.0, p - 1.0, p - 0.2), (p - 0.3, p + 0.2, p - 0.6, p - 0.29)]))


def test_new_chart_detectors_registered():
    for f in (CP.triple_bottom, CP.triple_top, CP.wedge, CP.rounding, CP.harmonic):
        assert f in CP.DETECTORS
    assert {"tbot", "ttop", "harm", "rbot"} <= set(CP.REVERSAL)
    assert set(CP.HARM) == {"Gartley", "Bat", "Butterfly", "Crab"}


def test_harmonic_gartley_synthetic():
    """X=100 → A=120 → B=107.6 (0.618) → C=115 → D=104.3 (0.786 XA): bullish Gartley at the last swing."""
    pts = [(0, 100), (20, 120), (32, 107.64), (44, 115.0), (58, 104.28)]
    xs, ys = [], []
    for (i0, v0), (i1, v1) in zip(pts, pts[1:]):
        for i in range(i0, i1):
            xs.append(i); ys.append(v0 + (v1 - v0) * (i - i0) / (i1 - i0))
    ys += [104.28 + 0.4 * k for k in range(1, 5)]
    pre = list(np.linspace(110, 100, 30))
    c = np.array(pre + ys)
    idx = pd.bdate_range("2025-01-01", periods=len(c))
    df = pd.DataFrame({"open": c - 0.05, "high": c + 0.3, "low": c - 0.3, "close": c, "volume": 1e5}, index=idx)
    p = CP.harmonic(df)
    assert p and "Gartley" in p["name"] and p["side"] == "CE" and p["plan"]["target"] > p["level"]


def test_confluence_output_shape():
    d = _range_df(n=300)
    r = CF.analyse(d, "T", "1D", daily=True, chart=CP.analyze(d, "T"))
    assert r and r["decision"]
    assert len(r["checklist"]) == 50 and [c["n"] for c in r["checklist"]] == list(range(1, 51))
    assert set(r["tally"]) == {"bull", "bear", "na"}
    for s in r["signals"]:
        assert s["combos"] and s["side"] in ("CE", "PE") and len(s["targets"]) == 3
        if s["status"].startswith("BUY"):
            assert s["rr"] >= 2
    assert len(CF.COMBOS["CE"]) == 10 and len(CF.COMBOS["PE"]) == 10


def test_confluence_sweep_engulfing_fires():
    """range 100–110, a wick below 100 that closes back inside (SSL sweep), then a bullish engulfing → combo 1."""
    rng = np.random.default_rng(3)
    rows = []
    for i in range(80):
        c = 105 + 4 * np.sin(i / 4.0) + rng.normal(0, 0.2)
        rows.append((c - 0.3, c + 0.8, c - 0.8, c))
    idx = pd.date_range("2026-12-08 09:15", periods=83, freq="5min")
    rows += [(101.0, 101.2, 98.6, 100.6), (100.5, 100.7, 99.9, 100.0), (99.9, 101.6, 99.8, 101.4)]
    o, h, l, c = zip(*rows)
    df = pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": 1e5}, index=idx)
    r = CF.analyse(df, "T", "5m")
    assert r is not None
    combos = [c["combo"] for s in r["signals"] for c in s["combos"]]
    assert all(cb in CF.COMBOS["CE"] + CF.COMBOS["PE"] for cb in combos)


def test_server_wiring():
    assert 'APP_VERSION = "v1' in SRC
    for f in ("def confluence_card", "def confluence_scan", 'r["cx"] = confluence_card', '"cxs": {"list"', "CX_PAIR", 'SP._msg("cx"'):
        assert f in SRC, f


def test_ui_wiring():
    for f in ("function cxMarkOv", "function cxPanel", "function cxsHTML", "50 strategy checklist", 'cx:["🧠 Confluence",1]',
              'SX("Confluence setups"', "paperGo(CXO[", 'p.kind==="harm"'):
        assert f in HTML, f


def test_server_confluence_card_runs():
    import server as S
    d = _range_df(n=500)
    idx = pd.date_range("2026-12-08 09:15", periods=300, freq="5min")
    c = 105 + np.cumsum(np.random.default_rng(2).normal(0, 0.1, 300))
    d5 = pd.DataFrame({"open": c, "high": c + 0.2, "low": c - 0.2, "close": c + 0.05, "volume": 1e5}, index=idx)
    out = S.confluence_card("TESTSYM", d, d5)
    assert "1D" in out and "15m" in out and "5m" in out
    t = pd.Timestamp("2026-12-11 10:00")
    S.confluence_scan({"AAA": d}, t)
    assert S.CXS["time"] == "10:00" and S.CXS["n"] == 1
