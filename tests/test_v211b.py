"""v211 📈 Stocks — penny / illiquid filtered, holding lists, detail with news, no alerts."""
import json
import os
import sys
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
import server as S  # noqa: E402
from test_v209 import mk  # noqa: E402


class FakeAngel:
    def __init__(self, D):
        self.D = D
        self.calls = 0

    def quotes(self, et):
        return {t: {"ltp": float(self.D[t]["close"].iloc[-1]), "tradeVolume": float(self.D[t]["volume"].iloc[-1]),
                    "open": 1, "high": 1, "low": 1} for t in et["NSE"] if t in self.D}

    def candles(self, ex, tok, iv, a, b):
        self.calls += 1
        return self.D[tok]


def test_stocks_build(monkeypatch, tmp_path):
    D = {}
    for i in range(8):
        df = mk(i, 800, 0.0015 if i % 2 else 0.0003)
        df["volume"] = 2e6                                   # liquid
        D[f"T{i}"] = df
    p = mk(20, 800) * 0.1                                    # penny (< ₹50)
    p["volume"] = 1e7
    D["T8"] = p
    il = mk(21, 800)
    il["volume"] = 10.0                                      # illiquid
    D["T9"] = il
    eq = {f"STK{i}": f"T{i}" for i in range(10)}
    eq["GOLDBEES"] = "T0"                                    # ETF skipped
    fa = FakeAngel(D)
    monkeypatch.setattr(S, "get_angel", lambda: fa)
    monkeypatch.setattr(S, "load_inst", lambda p_: {"eq": eq, "fno": ["STK1"]})
    monkeypatch.setattr(S, "stk_meta", lambda: {"STK1": {"name": "Stock One Ltd", "industry": "Capital Goods", "idx": ["NIFTY 500"]}})
    monkeypatch.setattr(S, "_fa_hist", lambda s_, inst: (mk(77, 800), False))
    monkeypatch.setattr(S, "STK_DIR", tmp_path / "stk")
    monkeypatch.setattr(S, "STK_FILE", tmp_path / "stk.pkl")
    monkeypatch.setattr(S.time, "sleep", lambda x: None)
    S.STK.update(R=None, busy=False, day=None)
    S.stk_build()
    assert S.STK["err"] is None, S.STK["err"]
    names = set(S.STK["R"]["stocks"])
    assert "STK8" not in names and "STK9" not in names and "GOLDBEES" not in names and len(names) == 8
    v = S.stk_view()
    json.dumps(v)
    assert set(v["lists"]) == {"multi", "soon", "fresh", "leaders", "bases", "pullback"}
    monkeypatch.setattr(S, "stk_news", lambda sym, name=None: [{"title": "x", "src": "y", "time": "", "url": None}])
    d = S.stk_stock("STK1")
    json.dumps(d, default=str)
    assert d["ok"] and d["strike"] is None and d["news"] and d["stock"]["company"] == "Stock One Ltd" and d["stock"]["fno"] is True
    assert "hold_checks" in d["stock"] and len(d["bars"]) == 500


def test_no_alerts_in_stocks_code():
    src = open("server.py").read()
    i, j = src.index("def stk_meta():"), src.index("def hist_daily(sym):")
    assert "notify" not in src[i:j] and "tg(" not in src[i:j] and "push" not in src[i:j].lower()


def test_frontend():
    h = open("web/index.html").read()
    # v214: 📈 Stocks tab removed on request (heavy load)
    assert 'data-p="st"' not in h and 'id="p-st"' not in h and "function faSwitch(" in h
