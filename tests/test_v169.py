"""v169: chart right-side labels (entry · LTP · SL · T1–T5 · major S/R) + ⚡ entry light · library TRIAL tier · 📦 Holding engine."""
import pathlib

import numpy as np
import pandas as pd

import server as S
from krt import holding as H, lib200 as L

ROOT = pathlib.Path(__file__).resolve().parents[1]
HTML = (ROOT / "web" / "index.html").read_text()


def _d(n, seed, drift=0.0):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2025-03-03", periods=n)
    c = 1000 * np.exp(np.cumsum(rng.normal(drift, 0.018, n)))
    o = c * np.exp(rng.normal(0, 0.006, n))
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.008, n)))
    lo = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.008, n)))
    return pd.DataFrame({"open": o, "high": h, "low": lo, "close": c, "volume": rng.integers(100000, 500000, n).astype(float)}, index=idx)


def test_chart_labels_and_entry_light():
    assert "function ocT5" in HTML and "function ocEntryState" in HTML and "⚡ ENTRY NOW" in HTML and "@keyframes ocblink" in HTML
    assert "nearest 2 MAJOR support + 2 MAJOR resistance" in HTML
    assert "tag(v,`call T${k+1}" not in HTML and "CALL ENTRY ${call.E.toFixed(2)}`,\"#2563eb\")" not in HTML


def test_library_trial_tier():
    rng = np.random.default_rng(1)
    bt = {"s1": [{"r": 2.0 if i % 20 < 9 else -1.0, "tags": []} for i in range(40)]}    # 45 % at 2:1 → +0.2R net, t ≈ 0.8
    c = L.classify(bt)["s1"]
    assert c["status"] == "TRIAL" and "trial" in c["why"]
    S_ = L.update_status({"s1": c}, {"s1": [{"r": -1.0}] * 12})
    assert S_["s1"]["status"] == "TESTING" and "demoted" in S_["s1"]["why"]
    src = (ROOT / "server.py").read_text()
    assert 'st.get("status") not in ("LIVE", "TRIAL")' in src and "LIB_CAP = 6" in src and "LIB_BT_VER = 169" in src


def test_holding_features_no_lookahead():
    d = _d(320, 3)
    F = H.features(d)
    # weekly values on a Monday must come from the week that ended BEFORE it
    mon = [t for t in F.index if t.weekday() == 0][-3]
    wk = d.resample("W-FRI").last()
    prev_fri = wk.index[wk.index < mon][-1]
    assert abs(F.loc[mon, "wc"] - float(d["close"][d.index <= prev_fri].iloc[-1])) < 1e-6


def test_holding_engines_scan_and_backtest():
    nf = _d(380, 99, 0.0004)
    allT, picks = {}, []
    for s in range(12):
        F = H.features(_d(380, s), nf)
        sig = H.signals(F)
        assert set(sig) >= {("m1", "CE"), ("mv", "CE"), ("pb", "CE"), ("pb", "PE"), ("dc", "CE"), ("dc", "PE")}
        for k, v in H.backtest_symbol(F, sig).items():
            allT.setdefault(k, []).extend(v)
        picks += H.scan_today(F, sig, f"S{s}")
    cl = H.classify(allT)
    assert all(v["status"] in ("LIVE", "TRIAL", "TESTING") for v in cl.values())
    assert sum(len(v) for v in allT.values()) > 50
    for p in picks:
        assert p["score"] >= 75 and p["side"] in ("CE", "PE")
        assert (p["side"] == "CE" and p["ul_sl"] < p["close"] < p["ul_t1"]) or (p["side"] == "PE" and p["ul_sl"] > p["close"] > p["ul_t1"])


def test_holding_random_data_is_not_live():
    nf = _d(380, 7)
    allT = {}
    for s in range(30):
        F = H.features(_d(380, 100 + s), nf)
        for k, v in H.backtest_symbol(F, H.signals(F)).items():
            allT.setdefault(k, []).extend(v)
    assert sum(1 for v in H.classify(allT).values() if v["status"] == "LIVE") == 0


def test_holding_server_ui():
    src = (ROOT / "server.py").read_text()
    assert "def holding_run" in src and "def hold_option" in src and '"/api/holding"' in src and "target=holding_loop" in src
    assert 'data-p="hd"' in HTML and 'id="p-hd"' in HTML and "function holdingHTML" in HTML and "HOLDING JACKPOT" in HTML
    st = S.holding_state()
    assert {"picks", "watch", "calls", "engines", "record"} <= set(st)
    assert S._hd_session_day(pd.Timestamp("2026-12-02 10:00")) == "2026-12-01"
    assert S._hd_session_day(pd.Timestamp("2026-12-02 16:00")) == "2026-12-02"
    assert S._hd_session_day(pd.Timestamp("2026-12-07 10:00")) == "2026-12-04"
