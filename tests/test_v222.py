import os
import sys
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import server as S  # noqa: E402


def test_market_movers_reach_rising(monkeypatch):
    from krt import worldtop as W, bigvol as BV
    monkeypatch.setattr(W, "STATE", {})
    monkeypatch.setattr(BV, "FEED", {})
    monkeypatch.setattr(BV, "EARLY", {})
    monkeypatch.setitem(S.STATE, "full", {})
    monkeypatch.setitem(S.APC, "d", {})
    item = {"symbol": "LAURUSLABS", "strike": 1000, "side": "CE", "token": "123", "exch": "NFO", "expiry": "2026-12-29", "lot": 850,
            "contract": "LAURUSLABS26DEC1000CE", "sl": 10, "targets": [14, 16], "source": "📊 Market mover G1"}
    monkeypatch.setattr(S, "_mover_strikes", lambda t: {"123": item})
    monkeypatch.setattr(S, "opt_quotes", lambda pairs, **k: {"123": {"ltp": 12.0, "vol": 100000}})
    out = S._riser_watch(pd.Timestamp("2026-12-22 10:15", tz="Asia/Kolkata"))
    assert any((o.get("symbol") == "LAURUSLABS") for o in out)


def test_wt_terminal_no_longer_has_broken_mover_block():
    src = open(os.path.join(os.path.dirname(__file__), "..", "server.py"), encoding="utf-8").read()
    i, j = src.index("def _wt_terminal("), src.index("def _wt_terminal(") + 3000
    assert "_mover_strikes" not in src[i:j]
