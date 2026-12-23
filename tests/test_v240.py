"""v240 — Rising NOW top box fed by every strategy (+ institution early) without Spider; 🏅 high-win strategies always on."""
import os
import sys
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import server as S  # noqa: E402
from krt import calls as CL, bigvol as BV, riser as RS  # noqa: E402

DAY = "2026-12-23"


def _setup(monkeypatch, calls, tiers, recent):
    monkeypatch.setattr(S, "now_ist", lambda: pd.Timestamp(f"{DAY} 11:10", tz="Asia/Kolkata"))
    monkeypatch.setattr(CL.STORE, "load", lambda: {"calls": calls})
    monkeypatch.setattr(CL, "PROVEN", {"t": 9e18, "set": {"x"}, "rows": {}, "tiers": tiers, "recent": recent})
    BV.EARLY.clear()
    monkeypatch.setattr(S.FF, "clock", lambda: pd.Timestamp(f"{DAY} 11:10"))
    monkeypatch.setattr(S,"_observed",lambda ex,tk: {"11": {"ltp": 104}, "12": {"ltp": 24.8}, "13": {"ltp": 41}, "14": {"ltp": 3.1}, "15": {"ltp": 79}}.get(tk,{}).get("ltp"))
    monkeypatch.setattr(S, "rise_ctx", lambda syms: {"nifty": -0.5, "n15": -0.25, "n30": -0.35, "nfx": {"off_hi": -0.55},
                                                    "symsec": {"TCS": "IT"}, "sec": {"IT": {"pct": -0.8, "up": 2, "n": 10}}, "pct": {"TCS": -1.1}})
    RS.STATE["live"] = [{"token": "11", "state": "STRONG", "chg3m": 6}]
    S.TCC["d"] = None


def test_top_calls_all_strategies(monkeypatch):
    c = lambda i, sym, side, e, sl, T, tok, src, **k: {"id": i, "date": DAY, "status": "OPEN", "symbol": sym, "strike": 1, "side": side, "entry": e, "sl": sl, "expiry": "2026-12-29",
                                                        "targets": T, "token": tok, "exch": "NFO", "time": "11:02", "source": src, "lot": 65, **k}
    calls = {"a": c("a", "NIFTY", "PE", 101.3, 80, [130, 150], "11", "Index Jackpot"),
             "b": c("b", "PIIND", "CE", 23.0, 19.5, [32], "12", "Chart pattern"),                  # against direction and outside entry window
             "c": c("c", "TCS", "PE", 40, 30, [45, 55], "13", "MCXOF", shadow=True),              # negative P/L → paper review
             "d": c("d", "NIFTY", "PE", 60, 50, [75], "15", "Index Jackpot")}                     # T1 already hit → not chased
    tiers = {"Index Jackpot": {"win": 90, "n": 10, "net": 37610, "tier": "STAR"}, "Chart pattern": {"win": 42, "n": 130, "net": -176369, "tier": "RETIRED"},
             "MCXOF": {"win": 70, "n": 30, "net": -20590, "tier": None}}
    recent = {"Index Jackpot": {"n": 10, "win": 90, "net": 37610}, "Chart pattern": {"n": 25, "win": 40, "net": -23960}, "MCXOF": {"n": 30, "win": 70, "net": -20590}}
    _setup(monkeypatch, calls, tiers, recent)
    BV.EARLY["X|11:05"] = {"symbol": "TATASTEEL", "date": DAY, "time": "11:05", "full": f"{DAY} 11:05", "side": "SELL", "mult": 4.2, "move": -0.6,
                           "price": 150, "opt": {"token": "14", "expiry":"2026-12-29", "strike": 150, "lot": 5500, "exch": "NFO"}, "early": True}
    R = S.top_calls(list(calls.values()))
    got = {r["symbol"]: r for r in R["rows"]}
    assert "PIIND" not in got
    assert got["NIFTY"]["q"] >= 9 and got["NIFTY"]["tier"] == "FIRE" and got["NIFTY"]["token"] == "11"
    assert not got["TCS"]["hw"] and got["TCS"]["watch"] and got["TCS"]["q"] <= 7.9 and "negative P/L" in got["TCS"]["warn"]
    assert got["TATASTEEL"]["kind"] == "EARLY" and got["TATASTEEL"]["side"] == "PE"
    assert [r["q"] for r in R["rows"]] == sorted([r["q"] for r in R["rows"]], reverse=True)


def test_high_win_always_on(monkeypatch):
    monkeypatch.setattr(CL, "PROVEN", {"t": 9e18, "set": set(), "rows": {}, "tiers": {"Big Player Advance": {"win": 30, "n": 40, "net": -20000, "tier": "RETIRED"}},
                                       "recent": {"Big Player Advance": {"n": 5, "win": 80, "net": 27495, "w": 30000, "l": 2505}}})
    monkeypatch.setattr(CL, "proven_sources", lambda d, now_ts=None: set())
    assert CL.high_win("Big Player Advance") and not CL.high_win("Other")
    c = {"symbol": "TCS", "side": "PE", "source": "Big Player Advance", "kind": "X", "date": DAY, "vol_ratio": 0.5}
    r = CL.best_gate(c, {"calls": {}}, pd.Timestamp(f"{DAY} 11:00"))
    assert r is None or r[0] not in ("Q_RETIRED", "Q_WEAK_MODULE", "Q_LOW_VOL", "Q_STOCK_PE")
    assert c["highwin"] and c["star"]
