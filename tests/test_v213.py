import json
import os
import sys
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from test_v209 import mk  # noqa: E402
from krt import intel as IN, fnoadv as FA  # noqa: E402


def five(days=7, seed=1, start="2026-12-09", base=100.0, drift=0.0003, mcx=False):
    r = np.random.default_rng(seed)
    idx = []
    d = pd.Timestamp(start)
    while len({i.normalize() for i in idx}) < days:
        if d.weekday() < 5:
            a, b = ("9h", "23h25min") if mcx else ("9h15min", "15h25min")
            idx += list(pd.date_range(d + pd.Timedelta(a), d + pd.Timedelta(b), freq="5min"))
        d += pd.Timedelta(days=1)
    n = len(idx)
    c = base * np.exp(np.cumsum(r.normal(drift, 0.002, n)))
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) * (1 + np.abs(r.normal(0, 0.001, n)))
    lo = np.minimum(o, c) * (1 - np.abs(r.normal(0, 0.001, n)))
    return pd.DataFrame({"open": o, "high": h, "low": lo, "close": c, "volume": r.uniform(1e4, 5e4, n)}, index=pd.DatetimeIndex(idx))


def _daily(base=100):
    dd = mk(3, 900)
    dd.index = pd.bdate_range(end="2026-12-17", periods=900)
    return dd * (base / float(dd["close"].iloc[-1]))


SMC = lambda m: FA.smc(FA.with_rs(FA.frame(m), None), look=min(160, len(m)))
TL = lambda h: FA.trendlines(FA.frame(h), look=min(180, len(h)))


def test_profile_value_area_and_poc():
    idx = pd.date_range("2026-12-15 09:15", periods=60, freq="5min")
    c = np.r_[np.full(40, 100.0), np.linspace(100, 110, 20)]
    df = pd.DataFrame({"open": c, "high": c + 0.2, "low": c - 0.2, "close": c, "volume": 1000.0}, index=idx)
    p = IN.profile(df, 99, 111)
    assert 99.5 < p["poc"] < 100.8                       # most volume traded around 100
    assert p["val"] <= p["poc"] <= p["vah"] and p["estimated"]
    assert abs(sum(b[1] + b[2] for b in p["bins"]) - 60000) < 5


def test_basis_shift_moves_profile():
    idx = pd.date_range("2026-12-15 09:15", periods=30, freq="5min")
    c = np.full(30, 200.0)
    df = pd.DataFrame({"open": c, "high": c + 0.3, "low": c - 0.3, "close": c, "volume": 1000.0}, index=idx)
    p = IN.profile(df, 145, 155, shift=50)               # futures 200 − basis 50 → spot 150
    assert 149 < p["poc"] < 151


def test_premium_discount_edges():
    assert IN.premium_discount(110, 100, 109, "1H")["zone"] == "Deep premium"
    assert IN.premium_discount(110, 100, 101, "1H")["zone"] == "Deep discount"
    assert IN.premium_discount(110, 100, 105, "1H")["zone"] == "Equilibrium"
    assert IN.premium_discount(110, 100, 112, "1H")["zone"] == "Above range"
    assert IN.premium_discount(100, 100, 100, "1H")["zone"] == "ZERO-WIDTH RANGE"
    assert IN.premium_discount(None, None, 1, "1H")["zone"] == "INSUFFICIENT DATA"


def test_mcx_dst_session():
    assert IN.us_dst(pd.Timestamp("2026-06-21")) and not IN.us_dst(pd.Timestamp("2026-12-21"))
    assert IN.mcx_session(pd.Timestamp("2026-12-21"))["close"] == "23:55"
    assert IN.mcx_session(pd.Timestamp("2026-06-21"))["close"] == "23:30"
    q = IN.mcx_session(pd.Timestamp("2026-12-21"))["quarters"]
    assert q[0][1] == "09:00" and q[-1][2] == "23:55" and len(q) == 4


def test_zones_count_distinct_families():
    Z = IN.zones([(100, "vp", "1H POC"), (100.05, "vp", "15M POC"), (100.1, "lvl", "PDH"), (120, "vp", "x")], 110, 1.0)
    z = [z for z in Z if z["lo"] < 101][0]
    assert z["score"] == 2 and len(z["reasons"]) == 3     # two VP items count once


def test_analyse_full_stock():
    d5 = five()
    R = IN.analyse("TCS", d5, _daily(float(d5["close"].iloc[-1])), d5.index[-1] + pd.Timedelta(minutes=5), smc_fn=SMC, trend_fn=TL)
    json.dumps(R, default=str)
    assert R["ok"] and len(R["mtf"]) == 9 and R["mtf"][-1]["color"] == "grey"
    assert len(R["checklist"]) == 22 and sum(c["mandatory"] for c in R["checklist"]) >= 6
    assert R["final"] in ("STRONG BULLISH SETUP", "BULLISH SETUP", "WAIT FOR RETRACEMENT", "WAIT FOR MSS", "WAIT FOR RETEST", "NO TRADE",
                          "BEARISH SETUP", "STRONG BEARISH SETUP", "SETUP INVALIDATED", "INSUFFICIENT DATA")
    assert R["vp1"]["estimated"] and R["vp1"]["val"] <= R["vp1"]["poc"] <= R["vp1"]["vah"]
    for s in (R["bull"], R["bear"]):
        if s.get("zone"):
            assert s["status"] in ("WAITING", "PRICE APPROACHING", "ZONE TOUCHED", "CONFIRMATION PENDING", "CONFIRMED", "INVALIDATED", "EXPIRED")
            assert (s["sl"] < s["entry"][0]) if s["side"] == "BULL" else (s["sl"] > s["entry"][1])
    assert len(R["conclusion"]) == 10 and all("ta" in v and "en" in v for v in R["conclusion"].values())
    assert R["backtest"]["status"] == "DATA UNAVAILABLE"
    assert "KRT AI INTELLIGENCE" in IN.telegram_text(R)


def test_replay_no_lookahead():
    d5 = five(seed=4)
    cut = d5.index[-40]
    R1 = IN.analyse("X", d5[d5.index <= cut], None, cut + pd.Timedelta(minutes=5))
    R2 = IN.analyse("X", d5[d5.index <= cut], None, cut + pd.Timedelta(minutes=5))
    assert R1["header"]["price"] == round(float(d5.loc[cut, "close"]), 2) and R1["vp15"] == R2["vp15"]


def test_short_data_and_mcx():
    assert IN.analyse("X", five().head(20), None, pd.Timestamp("2026-12-17 10:00"))["status"] == "INSUFFICIENT DATA"
    d5 = five(mcx=True, days=4)
    R = IN.analyse("CRUDEOIL", d5, None, d5.index[-1] + pd.Timedelta(minutes=5))
    assert R["ok"] and R["header"]["exchange"] == "MCX" and R["session"]["model"].startswith("MCX")


def test_server_intel_get(monkeypatch):
    import server as S
    d5 = five()
    dd = _daily(float(d5["close"].iloc[-1]))
    monkeypatch.setattr(S, "load_inst", lambda p_: {"eq": {"TCS": ["1"]}, "fno": [], "fut": {}})
    monkeypatch.setattr(S, "_wt_frame", lambda sym, t0, inst: d5)
    monkeypatch.setattr(S, "hist_daily", lambda sym: (dd, None))
    monkeypatch.setattr(S, "now_ist", lambda: pd.Timestamp("2026-12-17 16:00", tz="Asia/Kolkata"))
    S.INTEL["cache"].clear()
    R = S.intel_get("TCS")
    assert R["ok"] and R["telegram"] and "options" not in R          # not F&O → no options block
    assert S.intel_get("NOPE")["ok"] is False
    R2 = S.intel_get("TCS", asof="2026-12-16 11:00")
    assert R2["header"]["time"] <= "2026-12-16 11:00" and R2["asof"]


def test_frontend_and_safety():
    h = open(os.path.join(os.path.dirname(__file__), "..", "web", "index.html"), encoding="utf-8").read()
    assert h.count("🧠 KRT AI INTELLIGENCE") >= 3 and "function intelOpen" in h and "/api/intel/shot" in h
    src = open(os.path.join(os.path.dirname(__file__), "..", "krt", "intel.py"), encoding="utf-8").read()
    assert "place_order" not in src and "placeOrder" not in src and "notify" not in src
    js = h[h.index("const INT={"):]
    js = js[:js.index("</script>")]
    assert "place_order" not in js and "/api/notify" not in js


def test_scenario_status_flow():
    idx = pd.date_range("2026-12-17 09:15", periods=18, freq="5min")
    c = np.array([105, 104.5, 104, 103.5, 103, 102.5, 102, 101.2, 100.6, 100.4, 100.9, 101.5, 102.3, 103.2, 104, 105.2, 105.6, 105.9])
    df = pd.DataFrame({"open": c - 0.1, "high": c + 0.3, "low": c - 0.3, "close": c, "volume": 1e4}, index=idx)
    z = {"lo": 100.0, "hi": 101.0, "mid": 100.5, "score": 3}
    s = IN.scenario("BULL", z, 105.9, 0.5, 1.0, df, [108, 110, 112], "10:45", "10:40", None)
    assert s["status"] == "CONFIRMED" and s["sl"] == 99.75 and s["targets"][0] >= 108 and s["ok"]
    df2 = df.copy()
    df2.iloc[-1, df2.columns.get_loc("close")] = 99.0
    assert IN.scenario("BULL", z, 99.0, 0.5, 1.0, df2, [108], "10:45", "10:40", None)["status"] == "INVALIDATED"
    assert IN.scenario("BEAR", None, 1, 1, 1, df, [], "", "", None)["status"] == "NO TRADE"


def test_v214_button_everywhere():
    h = open(os.path.join(os.path.dirname(__file__), "..", "web", "index.html"), encoding="utf-8").read()
    # v221: KRT AI Intelligence + F&O Advanced removed on request (speed)
    assert 'data-p="ki"' not in h and 'id="p-ki"' not in h and 'data-p="fa"' not in h and 'id="p-fa"' not in h
    assert 'function intelB(sym){ return "";' in h
    assert "${intelB(o.symbol||o.underlying||o.name)}" in h          # option chart popup
    assert "${intelB(SMSEL)}" in h and "${intelB(c.symbol)}" in h and "${intelB((D.stock||{}).symbol)}" in h and "${intelB(o.sym)}" in h


def test_index_without_volume_column():
    d5 = five(seed=9).drop(columns=["volume"])            # spot index frames have no volume
    R = IN.analyse("NIFTY", d5, None, d5.index[-1] + pd.Timedelta(minutes=5))
    json.dumps(R, default=str, allow_nan=False)
    assert R["ok"] and "TPO" in R["header"]["volume_source"] and R["vp1"]
    fut = five(seed=9)
    fut[["open", "high", "low", "close"]] += 50                # futures 50 above spot
    R2 = IN.analyse("NIFTY", d5, None, d5.index[-1] + pd.Timedelta(minutes=5), vol5=fut, basis=50.0)
    assert "futures" in R2["header"]["volume_source"] and abs(R2["vp1"]["poc"] - R["vp1"]["poc"]) < 2


def test_stocks_removed_server():
    src = open(os.path.join(os.path.dirname(__file__), "..", "server.py"), encoding="utf-8").read()
    assert 'threading.Thread(target=stk_loop' not in src
