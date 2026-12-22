import json
import os
import sys
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
sys.path.insert(0, os.path.dirname(__file__))
import server as S  # noqa: E402

H = open(os.path.join(os.path.dirname(__file__), "..", "web", "index.html"), encoding="utf-8").read()


def test_fa_live_from_feed_and_state(monkeypatch):
    from krt import fullscan as FSm
    now = S.FF.clock()
    monkeypatch.setitem(FSm.C, "rising_spot", (str(now), {"360ONE": {"ltp": 1249.0, "pct": -1.49, "high": 1268.5, "low": 1225.7}}))
    from krt.pulse import LIVE
    monkeypatch.setattr(LIVE, "view", lambda t: ({}, []))
    lp = S._fa_live("360ONE")
    assert lp and lp["ltp"] == 1249.0 and lp["pct"] == -1.49
    s = {"side": "BULL", "jackpot": True, "plan": {"trigger": 1296.9, "stop": 1228.55}}
    st = S._fa_live_state(s, lp)
    assert st["state"] == "WAIT" and abs(st["dist"] - 3.84) < 0.05
    st2 = S._fa_live_state(s, {"ltp": 1300.0})
    assert st2["state"] == "CROSSED" and "JACKPOT" in st2["jackpot"]
    assert S._fa_live_state(s, {"ltp": 1220.0})["state"] == "STOP"
    assert S._fa_live_state({"side": "BEAR", "plan": {"trigger": 100, "stop": 110}}, {"ltp": 99})["state"] == "CROSSED"
    assert S._fa_live("NOPE") is None


def test_fa_live_route_and_strike_uses_live():
    src = open(os.path.join(os.path.dirname(__file__), "..", "server.py"), encoding="utf-8").read()
    assert 'if qq.get("live"):' in src and '"live": fa_live_all(' in src
    assert 'px_ = float((_fa_live(sym) or _fa_quote_fill([sym]).get(sym) or {}).get("ltp") or s["close"])' in src


def test_intel_never_suggests_expired_today_contract(monkeypatch):
    from test_v216 import _R
    today = str(S.now_ist().date())
    calls = []

    def plan(sym, side, spot, sl, t1, expiry=None, near=True, **k):
        calls.append(expiry)
        e = expiry or today
        return {"expiry": e, "expiries": [today, "2099-01-01"], "sel": {"ltp": 0.05 if e == today else 80.0, "delta": 0.5, "strike": 101, "lot": 65, "atm": True}}
    monkeypatch.setitem(S.TICK, "items", {"NIFTY": {"ltp": 101.0}})
    monkeypatch.setattr(S, "pat_option_plan", plan)
    R = _R(live=False)
    S.intel_live(R, "NIFTY", {"fno": []})
    bull = next(c for c in R["calls"] if c["side"] == "BULL")
    assert bull["option"]["expiry"] == "2099-01-01" and "அடுத்த expiry" in bull["expiry_note"] and bull["option"]["money"] == "ATM"
    assert R["guide"]["text"] and R["guide"]["level"] in ("wait", "ready", "take", "no")


def test_intel_guide_no_trade():
    R = {"ok": True, "atr15": 1.0, "final": "NO TRADE", "reason": "HTF mixed", "next": "wait",
         "header": {"symbol": "TCS", "kind": "STOCK", "price": 100, "time": "x", "htf": "SIDE", "live": True},
         "bull": {"status": "NO TRADE"}, "bear": {"status": "NO TRADE"}}
    S.TICK["items"] = {"TCS": {"ltp": 100.0}}
    S.intel_live(R, "TCS", {"fno": []})
    assert R["guide"]["level"] == "no" and "எடுக்க வேண்டாம்" in R["guide"]["text"]


def test_intel_k5_bars():
    from test_v213 import five, SMC, TL
    from krt import intel as IN
    d5 = five()
    R = IN.analyse("TCS", d5, None, d5.index[-1] + pd.Timedelta(minutes=5), smc_fn=SMC, trend_fn=TL)
    assert len(R["k5"]) >= 200 and len(R["k5"][0]) == 6 and len(R["k15"][0]) == 6
    json.dumps(R, default=str, allow_nan=False)


def test_frontend_pieces():
    assert "function intelDraw()" in H and 'id="intLC"' in H and "addCandlestickSeries" in H[H.index("function intelDraw"):]
    assert "function pageAlert(T)" in H and "body.pg-danger::before" in H and "body.pg-jackpot::before" in H
    assert "try{ pageAlert(T); }catch(e){}" in H and "if(b.mcx&&b.crash) return;" in H
    assert "function faLiveTick()" in H and 'data-fa-sym="' in H and 'id="faMon"' in H
    i = H.index("function rnContent")
    body = H[i:H.index("function riseNowBar")]
    assert "rnAdaptive(D)" not in body and "இன்னும் entry confirm" not in body
