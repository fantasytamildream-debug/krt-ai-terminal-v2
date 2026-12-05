"""v173 KRT V3 P0/P1: Chief Trader decision layer — universal Risk Manager (MCX too) · costs · regime with hysteresis · 100-pt score ·
qualified strategies after costs · daily protection · realistic audit · champion vs challenger (human approval)."""
import pathlib

import numpy as np
import pandas as pd

import server as S
from krt import chief as CH

ROOT = pathlib.Path(__file__).resolve().parents[1]
HTML = (ROOT / "web" / "index.html").read_text()
SRC = (ROOT / "server.py").read_text()


def _c(**k):
    c = {"id": "c1", "date": "2026-12-07", "time": "10:00", "symbol": "TATASTEEL", "side": "CE", "strike": 150, "entry": 5.0, "sl": 4.0,
         "targets": [6.5, 8.0, 9.5], "lot": 550, "exch": "NFO", "status": "OPEN", "ltp": 5.0, "source": "Chart pattern", "grade": "A"}
    c.update(k)
    return c


def test_costs_reasonable():
    x = CH.costs(5.0, 6.0, 550, "NFO")
    assert 50 < x < 200
    assert CH.costs(5.0, 6.0, 550, "NFO", spread_pct=0.2) < x


def test_risk_gate_worst_entry_and_rr():
    g = CH.risk_gate(_c())
    assert g["ok"], g                                   # (5.1-4)×550 = 605 + costs · R:R T2 (8-5.1)/1.1 = 2.6
    assert g["worst"] == 5.1 and g["rr2"] > 2
    bad = CH.risk_gate(_c(targets=[5.5, 5.9, 6.5]))
    assert not bad["ok"] and any("R:R" in r for r in bad["reasons"])
    assert not CH.risk_gate(_c(sl=5.2))["ok"]          # plan order


def test_mcx_oversized_lot_is_vetoed_not_tightened():
    zinc = _c(symbol="ZINC", exch="MCX", entry=4.18, sl=3.0, targets=[5.5, 6.8, 8.0], lot=5000)
    g = CH.risk_gate(zinc)
    assert not g["ok"] and g["risk"] > 2500 and any("planned risk" in r for r in g["reasons"])
    assert zinc["sl"] == 3.0                            # stop never moved


def test_stale_data_and_expiry_fail_closed():
    assert not CH.risk_gate(_c(), data_age=200)["ok"]
    assert not CH.risk_gate(_c(expiry="2026-12-01"), now=pd.Timestamp("2026-12-07 10:00"))["ok"]


def _nifty(trend=0.0, vol=0.0008, seed=1):
    rng = np.random.default_rng(seed)
    idx = []
    for d in pd.bdate_range("2026-11-30", periods=5):
        idx += list(pd.date_range(d + pd.Timedelta(hours=9, minutes=15), d + pd.Timedelta(hours=15, minutes=25), freq="5min"))
    n = len(idx)
    c = 26000 * np.exp(np.cumsum(rng.normal(trend, vol, n)))
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.0003, "low": np.minimum(o, c) * 0.9997, "close": c}, index=pd.DatetimeIndex(idx))


def test_regime_trend_and_hysteresis():
    up = _nifty(trend=0.0009)
    code, side, f = CH.regime_raw(up, (150, 50))
    assert code in ("STRONG_BULL", "HIGH_VOL") and f["adx15"] > 0
    st = {}
    assert CH.regime(up, st)["code"] == code
    flat = _nifty(trend=0.0, vol=0.0002, seed=3)
    r1 = CH.regime(flat, st)
    assert r1["code"] == code and r1["pending"]          # one check is not enough to switch
    CH.regime(flat, st)
    assert CH.regime(flat, st)["code"] != code
    assert CH.regime(up, {}, crash={"level": "REVERSAL", "side": "UP"})["code"] == "REVERSAL"


def test_master_score_normalised_and_parts():
    sc = CH.master_score(_c(vol_ratio=1.6, spread_pct=0.8), {"md": {"side": "CE"}, "regime": {"code": "STRONG_BULL"},
                                                             "gate": CH.risk_gate(_c()), "strat": {"all": {"n": 40, "pf": 1.6}}})
    assert sc["score"] >= 90 and sc["band"] == "ELITE" and len(sc["parts"]) == 9
    low = CH.master_score(_c(grade="C", side="PE"), {"md": {"side": "CE"}, "regime": {"code": "STRONG_BULL"}, "gate": CH.risk_gate(_c())})
    assert low["score"] < 70 and low["band"] == "REJECT"


def _hist(n=30, win=0.6, src="Chart pattern"):
    out = []
    for i in range(n):
        w = i % 10 < win * 10
        out.append({"id": f"h{i}", "date": f"2026-11-{10 + i % 18:02d}", "time": "10:00", "symbol": "X", "side": "CE", "entry": 5.0, "sl": 4.0,
                    "targets": [6.5, 8, 9.5], "lot": 550, "exch": "NFO", "source": src, "status": "T3 DONE" if w else "SL HIT",
                    "pnl_lot": 1600 if w else -560, "exit": 7.9 if w else 3.98})
    return out


def test_strategy_table_after_costs_and_qualification():
    T = CH.strategy_table(_hist(), "2026-12-07")
    r = T["stk:chart pattern"]
    assert r["qualified"] and r["all"]["net"] < r["all"]["gross"] and r["l10"]["n"] == 10
    bad = CH.strategy_table(_hist(win=0.2, src="Volume+OI"), "2026-12-07")["stk:volume+oi"]
    assert not bad["qualified"] and "not qualified" in bad["why"]


def test_decide_actionable_and_protection():
    now = pd.Timestamp("2026-12-07 10:05")
    T = CH.strategy_table(_hist(), "2026-12-07")
    ctx = {"md": {"side": "CE"}, "regime": {"code": "STRONG_BULL"}, "table": T, "data_age": 3}
    c = _c(vol_ratio=1.6, spread_pct=0.8)
    cands, new, prot = CH.decide([c], [], ctx, now, {"c1": c})
    assert new and new["id"] == "c1" and prot["ok"]
    late = _c(id="c2", time="09:30")
    cands, new, _ = CH.decide([late], [], ctx, now, {"c2": late})
    assert new is None and any("late" in r for r in cands[0]["reasons"])
    acts = [{"id": "a1", "symbol": "Y", "side": "CE", "risk": 900}]
    _, new, prot = CH.decide([c], acts, ctx, now, {"a1": {"status": "OPEN"}, "c1": c})
    assert new is None and not prot["ok"] and any("open" in r for r in prot["reasons"])
    sl2 = [{"id": "a1", "risk": 900}, {"id": "a2", "risk": 900}]
    p = CH.protection(sl2, {"a1": {"status": "SL HIT", "pnl_lot": -900}, "a2": {"status": "SL HIT", "pnl_lot": -900}})
    assert not p["ok"] and p["sl_streak"] == 2


def test_audit_and_challengers():
    H = _hist() + [dict(x, id="m" + x["id"], source="🛢 Commodity · 🔥 MCX Momentum Breakout", exch="MCX", symbol="ZINC", lot=5000,
                        entry=4.18, sl=3.0, exit=0.96, status="SL HIT", pnl_lot=-16100) for x in _hist(5)]
    A = CH.audit(H, d0="2026-11-01")
    assert A["groups"]["All scanner calls"]["n"] == 35 and A["gap"]["n"] >= 1 and A["oversize"]["n"] >= 5
    R = {r["id"]: r for r in CH.challenger_report(H)}
    m = R["mcx:mcx momentum breakout@v2"]
    assert m["champ_replay"]["n"] == 5 and m["chal_replay"].get("n", 0) == 0 and m["status"] == "SHADOW TEST"


def test_server_and_ui_wiring():
    assert "def chief_state" in SRC and '"/api/chief"' in SRC and '"/api/v3audit"' in SRC and '"/api/chief/approve"' in SRC
    assert '"chief": _chief_tick()' in SRC and "_CHq.risk_gate(c, t)" in SRC
    assert 'id="chiefBox"' in HTML and 'data-p="v3"' in HTML and 'id="p-v3"' in HTML and "function chiefHTML" in HTML and "function v3HTML" in HTML
    assert "NO TRADE now" in HTML and "Champion vs challenger" in HTML
    st = S.chief_state(force=True)
    assert {"regime", "prot", "actionable", "cands", "no_trade", "cfg"} <= set(st)


def test_version():
    assert 'APP_VERSION = "v17' in SRC
