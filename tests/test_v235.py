"""v235 — KRT AI Market Intelligence (ICT / SMC engine) + Goki 🐘 INTRA ELEPHANT / 📅 MON + Goki in Rising NOW."""
import os
import sys
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
sys.path.insert(0, os.path.dirname(__file__))
from ict_fixture import build  # noqa: E402
from krt import intel as IN, ictsmc as ICT, goki as G  # noqa: E402

H = open(os.path.join(os.path.dirname(__file__), "..", "web", "index.html"), encoding="utf-8").read()


def _eng(cut, htf="BULL", px=None):
    d5, dd = build(True)
    d5 = d5[d5.index <= pd.Timestamp(f"2026-12-21 {cut}")]
    m15, h1 = IN.resample(d5, "15min"), IN.resample(d5, "60min")
    ses = IN.sessions(d5, d5.index[-1] + pd.Timedelta(minutes=5))
    return ICT.engine(d5, m15, h1, dd, htf, htf, ses, [], last_px=px or float(d5["close"].iloc[-1]))


def test_full_chain_on_confirmed_candles():
    s = _eng("10:55")["setups"]["BULL"]
    st = {x["n"]: x for x in s["steps"]}
    assert s["status"] == "ENTRY CONFIRMED"
    assert st[4]["t"][11:] == "10:25" and st[5]["t"][11:] == "10:25"           # sweep of PDL 98.50 + reclaim
    assert st[6]["t"][11:] == "10:35" and st[7]["t"][11:] == "10:35"           # displacement + MSS
    assert s["fvg"] == {"lo": 98.9, "hi": 99.5, "ce": 99.2, "t": "2026-12-21 10:35"}
    assert st[9]["t"][11:] == "10:50" and st[10]["t"][11:] == "10:55"          # retest, confirmation
    assert s["sl"] < 98.30 and s["sweep"]["extreme"] == 98.3                   # stop beyond the swept low
    assert s["targets"] == [100.0, 101.0]                                      # real liquidity (15M swing high · PDH)


def test_no_future_candles_and_no_repaint():
    early = _eng("10:35")["setups"]["BULL"]
    assert early["status"] == "FVG READY" and {x["n"]: x for x in early["steps"]}[9]["status"] == "pend"
    late = _eng("11:20")["setups"]["BULL"]
    a = {x["n"]: x["t"] for x in _eng("10:55")["setups"]["BULL"]["steps"] if x["n"] in (4, 5, 6, 7, 8, 9, 10)}
    b = {x["n"]: x["t"] for x in late["steps"] if x["n"] in (4, 5, 6, 7, 8, 9, 10)}
    assert a == b                                                              # confirmed steps keep their candle time
    assert late["status"].startswith("TARGET") and late["outcome"] == "T2"


def test_targets_only_from_liquidity():
    d5, dd = build(True)
    d5 = d5[d5.index <= pd.Timestamp("2026-12-21 10:55")]
    m15, h1 = IN.resample(d5, "15min"), IN.resample(d5, "60min")
    ses = IN.sessions(d5, d5.index[-1] + pd.Timedelta(minutes=5))
    E = ICT.engine(d5, m15, h1, dd, "BULL", "BULL", ses, [])
    prices = {p["price"] for p in E["pools"] if p["side"] == "BSL"}
    assert set(E["setups"]["BULL"]["targets"]) <= prices
    # remove every buy-side pool → no draw on liquidity → no setup (never an R-multiple filler)
    S = ICT.chain("BULL", d5, ICT._atr(d5), ICT._atr(m15), "BULL", [p for p in E["pools"] if p["side"] == "SSL"], None, 99.3, True, d5.index[-1].normalize())
    assert S["status"] in ("NO TARGET", "WAITING", "SWEPT", "MSS", "FVG READY") and not S["targets"]


def test_to_scenario_keeps_old_fields():
    E = _eng("10:55")
    sc = ICT.to_scenario(E["setups"]["BULL"], E["atr15"])
    assert sc["status"] == "CONFIRMED" and sc["entry"] == [98.9, 99.5] and sc["targets"] == [100.0, 101.0] and sc["zone"]["mid"] == 99.2
    assert ICT.to_scenario(_eng("10:35")["setups"]["BULL"], 1)["status"] == "CONFIRMATION PENDING"


def test_alerts_dedupe_and_memory(tmp_path):
    E = _eng("11:20")
    A = ICT.alerts_for("NIFTY", E, 101.0, True, "2026-12-21 11:20:00")
    types = {a["type"] for a in A if a["side"] == "BULL"}
    assert {"Liquidity Sweep Detected", "Market Structure Shift Confirmed", "FVG Formed", "Entry Confirmation", "Target Reached"} <= types
    M = ICT.Memory(str(tmp_path / "m.json"))
    n1 = M.ingest("NIFTY", E, A, "2026-12-21 11:20:00")
    n2 = M.ingest("NIFTY", E, A, "2026-12-21 11:20:30")
    assert n1 and not n2                                                       # no duplicate alerts
    st = M.stats("NIFTY")
    assert st["entries"] == 1 and st["wins"] == 1 and st["paper_pts"] > 0
    assert ICT.Memory(str(tmp_path / "m.json")).stats("NIFTY")["wins"] == 1     # persisted


def test_answer_uses_only_computed_numbers():
    d5, dd = build(True)
    d5 = d5[d5.index <= pd.Timestamp("2026-12-21 10:55")]
    R = IN.analyse("NIFTY", d5, dd, d5.index[-1] + pd.Timedelta(minutes=5), kind="INDEX")
    t = ICT.answer("entry confirmation SL எங்க?", R)
    assert "98.27" in t or "98.26" in t
    assert "₹98.90–₹99.50" in t


def _mon_df(close_mult=1.02):
    idx = pd.bdate_range(end="2026-12-21", periods=119)
    c = list(np.linspace(100, 118, 113) + 4 * np.sin(np.arange(113) / 2.5))
    lv = c[-1]
    c += [lv + 0.2, lv - 0.6, lv - 0.2, lv - 0.8, lv - 0.4, lv - 0.5]          # 6-day base under the 5-day high
    o = [x - 0.3 for x in c]
    h = [x + 0.6 for x in c]
    l_ = [x - 0.6 for x in c]
    v = [1e6] * len(c)
    last = c[-1] * close_mult
    c.append(last); o.append(c[-2] * 1.003); h.append(last + 0.05); l_.append(c[-2] * 1.001); v.append(1.6e6)
    return pd.DataFrame({"open": o, "high": h, "low": l_, "close": c, "volume": v}, index=idx.append(pd.DatetimeIndex([pd.Timestamp("2026-12-22")])))


def test_mon_rules():
    r, info = G.mon_rules(_mon_df())
    assert len(r) == 17
    bad = [k for k, v in r.items() if not v]
    assert not bad, bad
    r2, _ = G.mon_rules(_mon_df(1.07))                                        # +7 % day → "< prev close +6 %" fails
    assert not r2["Close < prev close +6%"]
    assert "MON" in G.daily_scanners(_mon_df())


def _eleph(wave):
    idx = pd.bdate_range(end="2026-12-18", periods=260)
    c = np.linspace(100, 160, 260)
    dd = pd.DataFrame({"open": c - 0.3, "high": c + 0.8, "low": c - 0.8, "close": c, "volume": 1e6}, index=idx)
    rows = []
    for d in ("2026-12-17", "2026-12-18"):
        t = pd.Timestamp(f"{d} 09:15")
        for k in range(25):
            p = 159.8 + wave * np.sin(k / 3)
            rows.append((t, p - 0.05, p + 0.15, p - 0.15, p, 10000))
            t += pd.Timedelta(minutes=15)
    t = pd.Timestamp("2026-12-21 09:15")
    for o, h, l_, cc, v in [(160.2, 160.5, 160.1, 160.45, 12000), (160.45, 160.6, 160.3, 160.55, 11000), (160.55, 160.7, 160.4, 160.6, 10000),
                            (160.6, 160.62, 160.35, 160.4, 9000), (160.4, 160.5, 160.3, 160.45, 9000), (160.45, 160.55, 160.35, 160.5, 9000),
                            (160.5, 160.6, 160.42, 160.55, 9000), (160.55, 160.62, 160.45, 160.5, 9000), (160.5, 160.93, 160.48, 160.9, 40000)]:
        rows.append((t, o, h, l_, cc, v))
        t += pd.Timedelta(minutes=15)
    df15 = pd.DataFrame(rows, columns=["t", "open", "high", "low", "close", "volume"]).set_index("t")
    dd2 = pd.concat([dd, pd.DataFrame({"open": [160.2], "high": [160.93], "low": [160.1], "close": [160.9], "volume": [2e6]}, index=[pd.Timestamp("2026-12-21")])])
    return df15, t, dd2


def test_intra_elephant_rules():
    df15, t, dd = _eleph(0.6)
    r, info = G.elephant_rules(df15, "2026-12-21", t, dd)
    assert len(r) == 19 and all(r.values()), [k for k, v in r.items() if not v]
    assert G.elephant_daily_ok(dd, "2026-12-21", 160.9)
    df15b, t, dd = _eleph(0.25)                                               # too steep → RSI > 75 fails, nothing else
    r2, _ = G.elephant_rules(df15b, "2026-12-21", t, dd)
    assert [k for k, v in r2.items() if not v] == ["15m RSI < 75"]
    # the forming candle is never used: cut the clock inside the breakout bar → it is not [0]
    r3, i3 = G.elephant_rules(df15, "2026-12-21", t - pd.Timedelta(minutes=5), dd)
    assert i3["bar"] == "11:00"


def test_goki_alerts_in_rising(monkeypatch):
    import server as S
    today = str(S.now_ist().date())
    row = {"symbol": "TITAN", "side": "CE", "scanner": "INTRA ELEPHANT", "score": 72, "found": "10:01", "full": True, "action": "ENTRY",
           "rules": {"a": True, "b": True}, "rp": {"entry": 50, "sl": 40, "targets": [60, 70, 80]}, "price": 4800, "pct": 1.2,
           "option": {"token": "77", "strike": 4800, "expiry": "2026-12-29", "lot": 175}}
    weak = dict(row, symbol="X", score=30, action="WATCH", full=False, rules={"a": True, "b": False, "c": False})
    monkeypatch.setitem(S.STATE, "full", {"goki": {"date": today, "top": [row], "rows": [row, weak]}})
    g = S.goki_alerts()
    assert [x["symbol"] for x in g] == ["TITAN"] and g[0]["level"] == "ENTRY" and g[0]["opt"]["token"] == "77"
    monkeypatch.setitem(S.STATE, "full", {"goki": {"date": "2000-01-01", "top": [row], "rows": [row]}})
    assert S.goki_alerts() == []                                              # yesterday's radar never shows


def test_frontend_v235():
    for k in ("01 · MARKET OVERVIEW", "03 · INSTITUTIONAL PRICE MAPPING", "04 · LIQUIDITY MAPPING", "07 · IMPORTANT FVG FINDINGS",
              "08 · CONDITIONAL BULLISH SCENARIO", "09 · CONDITIONAL BEARISH SCENARIO", "10 · ENTRY STRUCTURE WITH CMP",
              "11 · NEXT CONFIRMATION CHECKLIST", "12 · TRADE INVALIDATION CONDITIONS", "13 · DYNAMIC MARKET PROJECTION", "14 · AI MARKET EXPLANATION"):
        assert k in H, k
    assert "function intelDrawMap()" in H and "function ictAlertPoll()" in H and "function intelAsk(q)" in H and "function iReplay()" in H
    assert 'color:"#f8fafc"' in H and 'title:"CMP"' in H and "NOW ▸ projection" in H
    assert "function rnGoki(G,RMT)" in H and "👑 GOKI MANNAN ALERT" in H and "🐘 INTRA ELEPHANT" in H
    assert "T4 = T3" not in H and 'T.push(+(T[T.length-1]' not in H                # no fabricated target
