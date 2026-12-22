import os
import sys
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from krt import mcxwatch as MW, commodity as CM, riser as RS  # noqa: E402

H = open(os.path.join(os.path.dirname(__file__), "..", "web", "index.html"), encoding="utf-8").read()


def test_mcx_atm_and_otm_can_alert(monkeypatch):
    M = pd.Timestamp("2026-12-22 19:30")
    monkeypatch.setattr(MW, "FUTURES", {"CRUDEOIL": (M, 7850.0)})
    monkeypatch.setattr(MW, "recent", lambda a, b, s: True)
    monkeypatch.setitem(CM.CFG, "watch", ["CRUDEOIL"])
    rows = [[f"{k}{sd}", f"CRUDEOIL{k}{sd}", "2027-01-15", k, sd, 100, "MCX"] for k in (7750, 7800, 7850, 7900, 7950) for sd in ("CE", "PE")]
    out = MW.contracts({"mcx_opt": {"CRUDEOIL": rows, CM.CFG["trade_mini"].get("CRUDEOIL", "CRUDEOIL"): rows}}, CM, M)
    got = sorted((r["side"], r["strike"]) for r in out.values())
    assert ("CE", 7850.0) in got and ("CE", 7900.0) in got and ("PE", 7850.0) in got and ("PE", 7800.0) in got
    assert all(r["observe"] is False and r["mcx_watch"] for r in out.values())


def test_watch_row_without_observe_reaches_alerts():
    RS.STATE.clear(); RS.H.clear(); RS.LAST.clear()
    day = "2026-12-22"
    t0 = pd.Timestamp(f"{day} 19:40:00")
    c = {"id": "W|1", "date": day, "status": "OPEN", "kind": "WATCH", "symbol": "CRUDEOIL", "strike": 7900, "side": "CE", "entry": 100, "sl": 85, "targets": []}
    new = []
    for i, p in enumerate([100, 101.5, 103, 105.5]):
        new += RS.scan([], t0 + pd.Timedelta(seconds=30 * i), extra=[dict(c, ltp=p)])
    assert new and new[0]["state"] in ("RISING", "STRONG")


def test_frontend_v233():
    assert 'SX("MCX",()=>rnCommodity(v.mcx))' not in H
    assert "function intelPick(R)" in H and "🟥 SL" in H and "T4" in H and 'ov:{vp:false,zone:false,q:false,sc:true,vol:true}, side:""' in H
    assert "const JK_FRESH=30;" in H and "பழையது — இப்போ எடுக்க வேண்டாம்" in H
    css = H[H.index("body.pg-danger::before"):H.index("#pgBanner{")]
    assert "pgRed 1s ease-in-out infinite" in css
