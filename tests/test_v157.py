"""v157: Smart Strike Chart Intelligence (V3.0) — evidence rules."""
import numpy as np
import pandas as pd
from krt import strikechart as SC


def _scenario(seed=11, breakout=True):
    rng = np.random.default_rng(seed)
    idx = []
    for d in pd.bdate_range("2026-11-16", "2026-11-27"):
        idx += list(pd.date_range(d + pd.Timedelta("9h15min"), d + pd.Timedelta("15h25min"), freq="5min"))
    idx = pd.DatetimeIndex(idx)
    n = len(idx)
    c = 170 * np.exp(np.cumsum(rng.normal(0, 0.011, n)))
    last = idx.normalize() == idx[-1].normalize()
    li = np.where(last)[0]
    c = c / c[li[0]] * 170
    for k, i in enumerate(li):
        if k < 40:
            c[i] = 170 + 8 * np.sin(k / 3) + rng.normal(0, 1.2)
        elif k < 52 and breakout:
            c[i] = c[i - 1] * (1 + 0.012 + rng.normal(0, 0.004))
        else:
            c[i] = c[i - 1] * (1 + rng.normal(0.0, 0.006))
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) * (1 + abs(rng.normal(0, 0.004, n)))
    l = np.minimum(o, c) * (1 - abs(rng.normal(0, 0.004, n)))
    v = rng.integers(800, 2500, n).astype(float)
    v[li[40:46]] *= 3.2
    p5 = pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": v}, index=idx)
    u = 3100 * np.exp(np.cumsum(rng.normal(0.00005, 0.0012, n)))
    u[li[40:]] *= np.linspace(1, 1.012, len(li) - 40)
    u5 = pd.DataFrame({"open": u, "high": u * 1.0012, "low": u * 0.9988, "close": u, "volume": v}, index=idx)
    return p5.iloc[:li[47] + 1], u5.iloc[:li[47] + 1]


def _run(p5, u5, **kw):
    now = p5.index[-1] + pd.Timedelta(minutes=6)
    q = {"ltp": float(p5["close"].iloc[-1]), "bid": float(p5["close"].iloc[-1]) - 0.4, "ask": float(p5["close"].iloc[-1]) + 0.4, "oi": 52000}
    args = dict(u5=u5, side="CE", tf="5", lot=175, quote=q, now=now, market_open=True, strike=3100, expiry="2026-12-29",
                oi_first={"oi": 46000, "ltp": 160.0, "t": "11:45"})
    args.update(kw)
    return SC.analyze(p5, None, **args)


def test_breakout_confirmed_with_structural_targets_and_monotone_probabilities():
    p5, u5 = _scenario()
    A = _run(p5, u5)
    assert A["ok"] and A["state"] == "BREAKOUT CONFIRMED" and A["breakout"]["confirmed"]
    pl = A["plan"]
    assert pl and len(pl["targets"]) <= 3 and pl["sl"] < pl["entry_zone"][0] <= pl["entry_zone"][1]
    zone_mids = {z["mid"] for z in A["zones"]} | {t["v"] for t in pl["targets"]}
    assert all(t["v"] > pl["entry_zone"][1] for t in pl["targets"])            # real levels above, never invented below
    ps = [t["p"] for t in pl["targets"] if t["p"] is not None]
    assert ps == sorted(ps, reverse=True)                                        # T1 ≥ T2 ≥ T3
    assert all(t["samples"] >= SC.CFG["min_n"] for t in pl["targets"] if t["p"] is not None)
    assert 0 <= A["quality"]["score"] <= 100 and A["quality"]["possible"] == 100


def test_market_closed_disables_signals_and_jackpot():
    p5, u5 = _scenario()
    A = _run(p5, u5, market_open=False)
    assert A["status"].startswith("MARKET CLOSED") and not A["signals_on"] and not A["jackpot"]["ok"]


def test_stale_data_and_insufficient():
    p5, u5 = _scenario()
    A = _run(p5, u5, now=p5.index[-1] + pd.Timedelta(minutes=40))
    assert A["status"].startswith("STALE DATA")
    B = SC.analyze(p5.tail(30), None)
    assert B["ok"] is False and B["status"] == "INSUFFICIENT DATA"


def test_risk_limit_skip_never_tightens_stop():
    p5, u5 = _scenario()
    A = _run(p5, u5, lot=5000)
    pl = A["plan"]
    assert pl["risk_lot"] > 2500 and pl["skip"] == "SKIP — RISK LIMIT EXCEEDED"
    B = _run(p5, u5)
    assert B["plan"]["sl"] == pl["sl"]                                           # same technical stop, only the verdict changes
    assert A["jackpot"]["ok"] is False


def test_structure_does_not_repaint():
    p5, _ = _scenario()
    atr = SC._atr(p5)
    full = SC.structure(p5, atr)
    cut = p5.iloc[:-15]
    part = SC.structure(cut, SC._atr(cut))
    known_full = {(e["t"], e["kind"]) for e in full["events"]}
    for e in part["events"]:
        if e["i"] < len(cut) - 6:
            assert (e["t"], e["kind"]) in known_full or e["t"] < min(t for t, _ in known_full)


def test_call_plan_never_rewritten_and_timeline():
    p5, u5 = _scenario()
    call = {"entry": 171.0, "sl": 154.0, "targets": [188.0, 205.0], "time": str(p5.index[-30])[:16]}
    A = _run(p5, u5, call=dict(call))
    C = A["call"]
    assert C["entry"] == 171.0 and C["sl"] == 154.0 and C["targets"] == [188.0, 205.0]
    assert C["events"] and C["events"][0]["s"] == "ENTRY TRIGGERED"


def test_calibration_table():
    log = [{"done": True, "targets": [{"p": 70, "hit": i % 3 != 0}]} for i in range(60)]
    t = SC.calib_table(log)
    assert t["ok"] and t["rows"][0]["bucket"] == "60–80%" and t["rows"][0]["n"] == 60
    assert SC.calib_apply(t, 70) == round(0.5 * 70 + 0.5 * t["rows"][0]["actual"])


def test_endpoint_wires_analysis(monkeypatch):
    import server as S
    p5, u5 = _scenario()

    class A:
        def candles(self, ex, tok, iv, frm, to):
            return u5 if tok == "UL" else p5
    monkeypatch.setattr(S, "get_angel", lambda: A())
    monkeypatch.setattr(S, "angel_configured", lambda: True)
    monkeypatch.setattr(S, "load_inst", lambda p: {"eq": {"ENRIN": "UL"}, "mcx_fut": {}})
    monkeypatch.setattr(S, "opt_quotes", lambda items: {"123": {"ltp": 186.0, "bid": 185.6, "ask": 186.4, "oi": 50000}})
    S.SCX["an"].clear()
    r = S.strike_analysis("123", "NFO", "5", "ENRIN", "CE", 175, 3100, "2026-12-29", None)
    assert r["ok"] and r["an"]["ok"] and len(r["candles"]) > 50 and "calib" in r


def test_v158_zoom_pan_summary_present():
    h = open("web/index.html", encoding="utf-8").read()
    for k in ("function ocZoom(", "function ocPan(", "function ocBind(", "pinch", "What this chart says", "function ocSummary(", "RISK · SL", 'clip-path="url(#ocClip)"'):
        assert k in h, k


def test_v159_tech_sl_goes_under_major_support_and_outside_noise():
    sup = [{"lo": 160.8, "hi": 161.5, "mid": 161.15, "major": True}, {"lo": 159.0, "hi": 159.6, "mid": 159.31, "major": True}]
    sl, why = SC.tech_sl(164.0, sup, 3.5, 165.06)
    assert sl < 160.8 and "major support ₹161.15" in why          # stop not parked right above a major support
    assert sl > 158.0                                               # one step only, not a chain through every support
    sl2, why2 = SC.tech_sl(164.0, [], 3.5, 165.06)
    assert 165.06 - sl2 >= 3.5 - 1e-9 and "1 ATR" in why2           # never inside normal noise


def test_v159_fib_trend_projection_agents():
    p5, u5 = _scenario()
    A = _run(p5, u5)
    if A.get("fib"):
        g0, g1 = A["fib"]["golden"]
        assert g0 <= g1 and A["fib"]["dir"] in ("up", "down")
    for t in A.get("trend") or []:
        assert t["t2"] <= str(p5.index[-1])[:16]                     # anchors are past, confirmed swings
    pj = A["proj"]
    if pj["p_up"] is not None:
        assert pj["p_up"] + pj["p_dn"] + pj["p_none"] in (99, 100, 101) and pj["n"] >= SC.CFG["min_n"]
    ag = A["agents"]
    assert len(ag["agents"]) == 10 and ag["verdict"] in ("BUY (paper)", "WAIT FOR DIP", "WAIT", "AVOID", "REVIEW ONLY")
    B = dict(A, traps=["BULL TRAP DETECTED"])
    v = SC.agents(B, A.get("fib"), A.get("trend"), A.get("proj"), A["px"], A["atr"])
    assert v["verdict"] == "AVOID" and "Trap guard" in v["veto"]
    C = _run(p5, u5, market_open=False)
    assert C["agents"]["verdict"] == "REVIEW ONLY"


def test_v160_call_plan_drives_box_and_path():
    p5, u5 = _scenario()
    px = float(p5["close"].iloc[-1])
    call = {"entry": 171.0, "sl": 150.0, "targets": [px + 5, px + 20], "time": str(p5.index[-30])[:16]}
    A = _run(p5, u5, call=dict(call))
    C = A["call"]
    assert C["sl"] == 150.0 and [t["v"] for t in C["probs"]] == [round(px + 5, 2), round(px + 20, 2)]
    ps = [t["p"] for t in C["probs"] if t["p"] is not None]
    assert ps == sorted(ps, reverse=True)
    assert A["proj"]["up"] == round(px + 5, 2) and A["proj"]["dn"] == 150.0
    h = open("web/index.html", encoding="utf-8").read()
    assert "function ocWithCall(o)" in h and "useCall" in h
