"""v177: holding fetch no longer dies on high RAM · patterns fall back to full-scan bars · 🕸 suggested calls every 5 min (date/time, tracked)
· Chief alt-strike never blocks a request · yellow + Chief moved to the JARVIS tab · pattern entry plan + click → chart."""
import pathlib
import time

import numpy as np
import pandas as pd

import server as S

ROOT = pathlib.Path(__file__).resolve().parents[1]
HTML = (ROOT / "web" / "index.html").read_text()
SRC = (ROOT / "server.py").read_text()


def test_holding_fetch_survives_high_memory(monkeypatch):
    class AG:
        def paused(self, kind='candle'):
            return 0

        n = 0

        def candles(self, ex, tok, iv, a, b):
            AG.n += 1
            idx = pd.bdate_range(end="2026-12-04", periods=300)
            return pd.DataFrame({"open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": 1.0}, index=idx)
    inst = {"fno": [f"S{i}" for i in range(10)], "eq": {f"S{i}": str(i) for i in range(10)}}
    monkeypatch.setattr(S, "load_inst", lambda p: inst)
    monkeypatch.setattr(S, "get_angel", lambda: AG())
    monkeypatch.setattr(S, "mem_high", lambda: True)
    monkeypatch.setattr(S.time, "sleep", lambda x: None)
    S.HD.update(daily={}, fetch_day=None, fetch_part=None)
    S.holding_fetch(pd.Timestamp("2026-12-07 10:00"))
    assert len(S.HD["daily"]) == 10 and S.HD["fetch_day"] is not None
    assert "not HD[\"busy\"]:      # v177" in SRC


def test_patterns_fallback_to_fullscan_bars(monkeypatch):
    from krt import fullscan as FS
    up = list(np.linspace(800, 1100, 40))
    cup = [1100 - 250 * np.sin(np.pi * i / 70) for i in range(71)]
    c = up + cup + list(np.linspace(1100, 1070, 8)) + [1080, 1112]
    n = len(c)
    FS.C["bars"] = {"XYZ": {"t": [str(d.date()) for d in pd.bdate_range(end="2026-12-04", periods=n)], "o": c, "h": [x * 1.006 for x in c],
                            "l": [x * 0.994 for x in c], "c": c, "v": [1e5] * n}}
    S.HD.update(daily={})
    monkeypatch.setattr(S, "hold_option", lambda *a: (None, "test"))
    S.PT.update(day=None, list=[], bt_day="x")
    S.chartpat_run(pd.Timestamp("2026-12-07 10:00"))
    assert S.PT["src"].startswith("full-scan") and S.PT["day"]


def _cand(sym="TATASTEEL", ok=True, **k):
    t = S.now_ist()
    c = {"id": "c" + sym, "symbol": sym, "side": "CE", "seg": "STOCK", "source": "Chart pattern", "time": t.strftime("%H:%M"), "entry": 5.0, "sl": 4.0,
         "targets": [6.5, 8, 9.5], "ltp": 5.0, "lot": 550, "token": "T1", "exch": "NFO", "expiry": "2026-12-29", "strike": 150, "taken": False,
         "gate": {"ok": ok, "risk": 700 if ok else 4000, "rr2": 2.6 if ok else 1.0}, "score": {"score": 82}, "reasons": [] if ok else ["planned risk ₹4,000 > ₹2,500"]}
    if not ok:
        c.update(entry=12.0, ltp=12.0, sl=5.0, targets=[14, 16, 18])        # v178: Spider re-checks the risk from the call's own numbers
    c.update(k)
    return c


def test_suggestions_every_5_min_with_alt_strike(monkeypatch):
    monkeypatch.setitem(S.SUG_CFG, "min_t1", 0)
    monkeypatch.setitem(S.SUG_CFG, "day_max", 8)          # v198: Suggested is OFF by default — the engine itself still works
    from krt import spider as _SPm
    monkeypatch.setattr(_SPm, "_rec", lambda e, k, key: {"n": 1, "why": "test"})   # v198 rules are keyed by label
    monkeypatch.setattr(S, "market_open", lambda t: True)
    monkeypatch.setattr(S, "opt_quotes", lambda items, **k: {"T1": {"ltp": 6.6}, "T9": {"ltp": 3.0}})
    from krt.calls import STORE
    monkeypatch.setattr(STORE, "load", lambda: {"calls": {}})
    S.SUG.update(day=None, list=[], slot=None, qt=0)
    t = S.now_ist().replace(hour=11, minute=2)                 # v178: fixed clock (after 15:20 the tracker exits NSE calls)
    alt = {"strike": 160, "entry": 3.0, "sl": 2.5, "targets": [3.6, 4.2], "risk": 1375, "token": "T9", "exch": "NFO", "lot": 550, "expiry": "2026-12-29", "otm": 2}
    C = {"cands": [_cand(time="11:00"), _cand("INFY", ok=False, alt=alt, time="11:00"), _cand("HCL", ok=False, time="11:00")]}
    # v180: Spider looks twice (≥ 5 min apart) and the 5-min chart must confirm → pre-seed the first look
    from krt import spider as _SPw
    monkeypatch.setattr(_SPw, "in_wl", lambda k, key: True)        # v182 whitelist
    monkeypatch.setattr(S, "spider_chart", lambda s_, sd, ttl=60: {"verdict": "CONFIRMED", "ok": 6, "text": "chart 6/7"})
    S.SUG["pend"] = {c["id"]: {"t": time.time() - 400, "ltp": float(c.get("ltp") or c["entry"]), "ck": "CONFIRMED"} for c in C["cands"]}
    g = S.spider_suggest(t, C, {})
    syms = {x["symbol"] for x in g["today"]}
    assert syms == {"TATASTEEL", "INFY"}                       # HCL: too big and no smaller strike → not suggested
    inf = [x for x in g["today"] if x["symbol"] == "INFY"][0]
    assert inf["strike"] == 160 and "OTM" in inf["how"] and inf["date"] and inf["time"]
    S.SUG["qt"] = 0
    g = S.spider_suggest(t, C, {})                             # same 5-min slot → no new ones, tracking runs
    assert len(g["today"]) == 2 and [x for x in g["today"] if x["symbol"] == "TATASTEEL"][0]["status"] == "T1 HIT"


def test_chief_alt_never_blocks(monkeypatch):
    def slow(*a, **k):
        time.sleep(3)
        return None
    monkeypatch.setattr(S, "fit_option", slow)
    S.CHF.update(alt={}, alt_busy=False)
    t0 = time.time()
    S._chief_alt({"id": "zz", "symbol": "X", "side": "CE", "ul_price": 100, "ul_sl": 99})
    assert time.time() - t0 < 0.5


def test_ui_moves_and_patterns():
    assert '<div id="jvTop"></div><div id="jvBody"></div>' in HTML and "top.appendChild(y); top.appendChild(c)" in HTML
    assert "function sugBlock" in HTML and "Suggested calls — every 5 min" in HTML and "Spider SUGGESTED calls" in HTML
    assert "function patChart" in HTML and "Entry plan:" in HTML and 'post("/api/spider/ask",{q})' in HTML
    assert 'st_ = SPD["d"] or spider_state()' in SRC


def test_version():
    assert 'APP_VERSION = "v' in SRC and 'const APPV="v' in HTML
