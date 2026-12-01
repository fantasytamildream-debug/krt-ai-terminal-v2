"""v168: 🟡 YELLOW — one take light. Record per strategy+market from the real tracked calls; fresh; with direction; capped."""
import pathlib
import threading

import pandas as pd

import server as S

ROOT = pathlib.Path(__file__).resolve().parents[1]
HTML = (ROOT / "web" / "index.html").read_text()


def _hist(src, seg_sym, n, wins, start="2026-11-01"):
    out = {}
    days = pd.bdate_range(start, periods=20)
    for i in range(n):
        out[f"{src}{i}"] = {"id": f"{src}{i}", "source": src, "symbol": seg_sym, "exch": "MCX" if seg_sym == "CRUDEOIL" else "NFO",
                            "date": str(days[i % 20].date()), "time": "10:00", "status": "T1 HIT" if (i * wins) % n < wins else "SL HIT",
                            "pnl_lot": 1500 if (i * wins) % n < wins else -1000}
    for c in out.values():
        if c["status"] == "T1 HIT":
            c["status"] = "T3 DONE"
    return out


class _St:
    def __init__(self, d):
        self.d, self.dirty = d, False

    def load(self):
        return self.d


def _setup(monkeypatch, calls, md=None):
    import krt.calls as CL
    monkeypatch.setattr(CL, "STORE", _St({"calls": calls}))
    monkeypatch.setattr(CL, "CALLS_LOCK", threading.Lock())
    monkeypatch.setattr(S, "now_ist", lambda: pd.Timestamp("2026-12-01 10:03"))
    monkeypatch.setattr(S, "master_dir", lambda: md or {"dir": "DOWN", "side": "PE", "why": "NIFTY -0.8%"})
    monkeypatch.setattr("krt.notify.both", lambda *a, **k: None)
    S.YL.update(day=None, list=[], rec=None, rec_t=0, seen=set())


def _new(i, **k):
    c = {"id": f"n{i}", "source": "Index OI", "symbol": "NIFTY", "exch": "NFO", "date": "2026-12-01", "time": "10:01",
         "signal_time": "2026-12-01 10:01", "status": "OPEN", "side": "PE", "entry": 100.0, "ltp": 101.0, "sl": 85.0, "targets": [115, 130, 145], "risk": 975}
    c.update(k)
    return c


def test_proven_record_needed(monkeypatch):
    calls = {**_hist("Index OI", "NIFTY", 20, 13), **_hist("Rising", "TCS", 20, 7)}
    calls["n1"] = _new(1)
    calls["n2"] = _new(2, source="Rising", symbol="TCS")
    _setup(monkeypatch, calls)
    Y = S.yellow_state()
    assert [x["id"] for x in Y["list"]] == ["n1"]
    assert Y["list"][0]["rec"]["win"] == 65 and Y["proven"][0]["src"] == "Index OI"


def test_direction_fresh_risk_cap(monkeypatch):
    calls = _hist("Index OI", "NIFTY", 20, 13)
    calls["a"] = _new(1, id="a", side="CE")                                     # against the day
    calls["b"] = _new(2, id="b", signal_time="2026-12-01 09:50", time="09:50")    # 13 min old
    calls["c"] = _new(3, id="c", ltp=110.0)                                       # premium ran +10 %
    calls["d"] = _new(4, id="d", risk=3200)                                       # risk too big
    calls["e"] = _new(5, id="e", symbol="BANKNIFTY")
    calls["f"] = _new(6, id="f", symbol="BANKNIFTY")                              # same symbol again
    calls["g"] = _new(7, id="g", symbol="SENSEX")
    calls["h"] = _new(8, id="h", symbol="FINNIFTY")
    calls["i"] = _new(9, id="i", symbol="MIDCPNIFTY")                             # 4th → over the cap of 3
    _setup(monkeypatch, calls)
    ids = [x["id"] for x in S.yellow_state()["list"]]
    assert ids == ["e", "g", "h"]


def test_ui_yellow_everywhere():
    assert 'id="ylBar"' in HTML and "function ylShow" in HTML and "TAKE ONLY YELLOW" in HTML and "ylShow(T.yl)" in HTML
    assert "🟡 YELLOW — TAKE THIS" in HTML and "NOT a 🟡 yellow setup — practice only" in HTML and "open positions — more trades = more loss" in HTML
    src = (ROOT / "server.py").read_text()
    assert '"yl": _yl_cached()' in src and "_yl_cached()                           # 🟡" in src
