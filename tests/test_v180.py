"""v180: 2-step + 📊 chart check before Spider calls · no big-lot · losing strategies auto-dropped from 🥈 · commodity guidance ·
natural Tamil voice · pattern hold days · intraday strike buttons · 📰 news digest."""
import pathlib
import sys
import time

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import server as S  # noqa: E402
from krt import spider as SP, newsradar as NR  # noqa: E402

SRC = (ROOT / "server.py").read_text()
HTML = (ROOT / "web" / "index.html").read_text()


def _trend(up=True, n=200):
    idx = pd.date_range("2026-12-08 09:15", periods=n, freq="5min")
    c = 100 + np.arange(n) * (0.05 if up else -0.05) + np.sin(np.arange(n)) * 0.02
    v = np.full(n, 1000.0)
    v[-2:] = 3000
    return pd.DataFrame({"open": c - 0.01, "high": c + 0.05, "low": c - 0.05, "close": c, "volume": v}, index=idx)


def test_chart_check_sides():
    up = _trend(True)
    assert SP.chart_check(up, "CE")["verdict"] == "CONFIRMED"
    assert SP.chart_check(up, "PE")["verdict"] == "AGAINST"
    assert SP.chart_check(None, "CE")["verdict"] == "NO DATA"
    v = SP.commodity_view("GOLD", up)
    assert v["bias"] == "BULLISH" and "GOLD" in v["line"]


def test_losing_pinned_strategy_dropped():
    import pytest
    pytest.skip("v182: replaced by the 7-strategy whitelist (test_v182)")
    calls = [{"source_label": "👑 Mannan Commodity", "pnl_lot": p, "status": "SL HIT", "date": "2026-12-0%d" % (i % 9 + 1), "time": "10:00", "kind": "X"}
             for i, p in enumerate([500, -400, -400, -400, -400, -400, -400, 300])]
    E = SP.elite_sources(calls, [], "2026-12-08")
    e = E["calls|👑 Mannan Commodity"]
    assert e.get("drop") and SP._rec(E, "calls", "👑 Mannan Commodity") is None


def test_suggest_needs_second_look_and_chart(monkeypatch):
    monkeypatch.setitem(S.SUG_CFG, "min_t1", 0)
    monkeypatch.setitem(S.SUG_CFG, "day_max", 8)          # v198: Suggested OFF by default
    from krt import spider as _SPm
    monkeypatch.setattr(_SPm, "_rec", lambda e, k, key: {"n": 1, "why": "test"})   # v198 rules are keyed by label
    S.SUG.update(day=None, list=[], slot=None, qt=time.time(), pend={})
    t = S.now_ist().replace(hour=11, minute=2)
    x = {"id": "c1", "symbol": "TCS", "side": "CE", "seg": "STOCK", "source": "X", "score": {"score": 80}, "reasons": [], "time": "11:00",
         "entry": 10.0, "ltp": 10.0, "sl": 9.0, "lot": 100, "targets": [11, 12, 13], "strike": 100, "token": "1", "exch": "NFO", "expiry": "2026-12-29",
         "gate": {"risk": 120, "rr2": 2}, "agree": []}
    monkeypatch.setattr(S, "market_open", lambda t: True)
    monkeypatch.setattr(SP, "in_wl", lambda k, key: True)          # v182: only the owner's strategies are suggested
    monkeypatch.setattr(S, "spider_chart", lambda s, sd, ttl=60: {"verdict": "CONFIRMED", "ok": 6, "text": "chart 6/7"})
    monkeypatch.setattr(S, "_S_save", lambda *a: None, raising=False)
    d = {"calls": {}}
    S.spider_suggest(t, {"cands": [x]}, d)
    assert not S.SUG["list"]                                         # 1st look only
    S.SUG["pend"]["c1"]["t"] -= 400
    S.spider_suggest(t, {"cands": [x]}, d)
    assert len(S.SUG["list"]) == 1 and S.SUG["list"][0]["chart"] == "chart 6/7"


def test_news_digest():
    NR.CACHE.update(q_t=time.time(), q_items=[])
    D = NR.digest([{"title": "Infosys net profit jumps 12%, beats estimates", "link": "l", "source": "MC", "ts": time.time(), "time": "now",
                    "symbols": ["INFY"]}], ["INFY"], {"INFY": "IT"})
    assert D["stocks"][0]["symbol"] == "INFY" and D["stocks"][0]["impact"] == "STRONG +" and D["sectors"][0]["sector"] == "IT"


def test_wiring():
    assert '"big_risk": 0' in SRC and '"confirm_s": 290' in SRC and "def spider_chart" in SRC and "CHART_WAIT" in SRC and 'NEWS["digest"]' in SRC
    for k in ("function spSay", "function spComBlock", "Intraday strike (nearest expiry)", "எத்தனை நாள் hold", "News Impact", 'const SAY='):
        assert k in HTML, k
    assert SP.intent("gold eppadi irukku") == "commodity"
    assert 'APP_VERSION = "v1' in SRC and 'const APPV="v1' in HTML
