"""v164: KRT Top-10 strategies (6 new rules in the World-Top engine) · Top-10 GOOD filter + log · expert box fixes."""
import pathlib

import numpy as np
import pandas as pd

import server as S
from krt import worldtop as W

ROOT = pathlib.Path(__file__).resolve().parents[1]
HTML = (ROOT / "web" / "index.html").read_text()


def _d5(closes, start="2026-11-20 09:15", vol=None):
    idx = []
    t = pd.Timestamp(start)
    while len(idx) < len(closes):
        if t.weekday() < 5 and "09:15" <= t.strftime("%H:%M") <= "15:25":
            idx.append(t)
        t += pd.Timedelta(minutes=5)
    c = np.array(closes, dtype=float)
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) + 0.3, "low": np.minimum(o, c) - 0.3, "close": c,
                         "volume": vol if vol is not None else np.full(len(c), 1000.0)}, index=pd.DatetimeIndex(idx))


def test_top10_list_and_methods_registered():
    assert W.TOP10 == ["rsi2", "vwap_mr", "ict", "fib_gp", "wyckoff", "silver", "vp_poc", "vcp", "cup_handle", "orb_retest"]
    for k in W.TOP10:
        assert k in W.FN and k in W.MKEY
    allowed = set().union(*W.REGIME_OK.values())
    assert all(k in allowed for k in W.TOP10)


def test_new_rules_run_without_error_on_real_shapes():
    rng = np.random.default_rng(3)
    c = 1000 + np.cumsum(rng.normal(0, 1.2, 75 * 8))
    X = W.context(_d5(c, vol=rng.integers(500, 3000, len(c)).astype(float)))
    for k in ("rsi2", "fib_gp", "silver", "vp_poc", "cup_handle", "orb_retest"):
        r = W.FN[k](X)
        assert r is None or (r["side"] in ("CE", "PE") and r["why"])


def test_rsi2_fires_on_oversold_pullback_in_uptrend():
    up = list(np.linspace(1000, 1150, 75 * 7))
    dip = [up[-1] - i * 2.5 for i in range(1, 13)]           # sharp 1-hour drop → RSI-2 extreme
    rec = [dip[-1] + 3, dip[-1] + 5, dip[-1] + 6]
    X = W.context(_d5(up + dip + [dip[-1] - 1] * 3 + rec))
    r = W.m_rsi2(X)
    assert r and r["side"] == "CE" and "RSI-2" in r["why"]


def test_top10_good_filter_and_log(monkeypatch):
    sent = []
    monkeypatch.setattr("krt.notify.both", lambda *a, **k: sent.append(a[1]))
    S.T10.update(day=None)
    W.STATE["enabled"] = {"rsi2": "on", "vp_poc": "weak"}
    base = {"side": "CE", "market": "INDEX", "regime": "TRENDING", "spot": 100.0, "ul_sl": 98.0, "ul_target": 104.0, "strike": 25000.0,
            "expiry": "2026-12-08", "token": "1", "exch": "NFO", "contract": "X", "lot": 65, "ltp": 50.0, "plan_bad": None,
            "plan": {"entry": 50.0, "sl": 40.0, "targets": [60, 70, 80]}, "max_risk": 650, "warn": [], "time": "10:05"}
    rows = [dict(base, symbol="NIFTY", score=82, reject=None, methods=["rsi2", "turtle"], msig={"rsi2": {"why": "x"}}),
            dict(base, symbol="ABC", score=70, reject=None, methods=["rsi2"], msig={"rsi2": {"why": "y"}}),
            dict(base, symbol="XYZ", score=90, reject=None, methods=["vp_poc"], msig={"vp_poc": {"why": "z"}}),
            dict(base, symbol="QQQ", score=90, reject=None, methods=["holy_grail"], msig={})]
    S.top10_update(rows, pd.Timestamp("2026-12-01 10:05"), {})
    st = S.top10_state()
    good = [x["symbol"] for x in st["live"] if x["good"]]
    assert good == ["NIFTY"]                                  # 70 too low · vp_poc backtest weak · holy_grail not a Top-10 rule
    assert {x["symbol"] for x in st["live"]} == {"NIFTY", "ABC", "XYZ"}
    assert len(st["log"]) == 1 and st["log"][0]["time"] == "10:05" and len(sent) == 1
    S.top10_update(rows, pd.Timestamp("2026-12-01 10:10"), {"NIFTY": {"ltp": 104.5}})
    st = S.top10_state()
    assert len(st["log"]) == 1 and st["log"][0]["status"] == "TARGET 2R" and len(sent) == 1
    assert st["today"]["wins"] == 1 and len(st["methods"]) == 10


def test_ui_top10_box():
    assert "function top10HTML" in HTML and "${top10HTML(E.top10)}" in HTML and "BEST PICK NOW — take this one" in HTML
    assert ".t10best{" in HTML and "function t10Voice" in HTML


def test_expert_box_fixes():
    src = (ROOT / "server.py").read_text()
    assert "never an index pick against a clear NIFTY day trend" in src and "an SL on the wrong side of price" in src
    assert "no last-night READY cards before MCX opens" in src
