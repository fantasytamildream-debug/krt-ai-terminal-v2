"""v183: chart check works without volume (indices) · intraday triggered patterns carry their option · jackpot P/L first ·
bright BUY / SELL block with strike · holding download progress."""
import pathlib
import sys
import time

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import server as S  # noqa: E402
from krt import spider as SP, chartpat as CP  # noqa: E402

SRC = (ROOT / "server.py").read_text()
HTML = (ROOT / "web" / "index.html").read_text()


def test_chart_check_index_without_volume():
    idx = pd.date_range("2026-12-09 09:15", periods=120, freq="5min")
    c = 25900 - np.arange(120) * 2.0
    r = SP.chart_check(pd.DataFrame({"open": c, "high": c + 3, "low": c - 3, "close": c}, index=idx), "PE")
    assert r["verdict"] == "CONFIRMED" and "error" not in r["text"]


def test_intraday_row_gets_option(monkeypatch):
    idx = pd.date_range("2026-12-09 09:15", periods=150, freq="5min")
    df = pd.DataFrame({"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0, "volume": 1000.0}, index=idx)
    S.WT["frames"].clear()
    S.WT["frames"]["UPL"] = (time.time(), df)
    pat = {"name": "Bear flag", "side": "PE", "status": "BREAKOUT", "dist": 0.1, "score": 89, "since": 1, "level": 100.5,
           "plan": {"stop": 101.5, "target": 97.0, "rr": 3.4}}
    monkeypatch.setattr(CP, "analyze", lambda d, s, tf="1D": {"all": [dict(pat)]})
    monkeypatch.setattr(S, "market_open", lambda t: True)
    monkeypatch.setattr(S, "load_inst", lambda p: {"mcx_fut": {}, "eq": {}})
    monkeypatch.setattr(S, "_wt_daily", lambda s: None)
    monkeypatch.setattr(S, "spider_chart", lambda s_, sd, ttl=60: {"verdict": "WAIT", "ok": 3, "text": "chart 3/7"})
    monkeypatch.setattr(S, "fit_option", lambda *a, **k: ({"strike": 545, "expiry": "2026-12-29", "token": "9", "exch": "NFO", "lot": 1300, "contract": "C"},
                                                         {"ltp": 9.6}, {"entry": 9.6, "sl": 7.84, "targets": [12.2, 13.1, 14.9], "risk_lot": 2288}, None, 0))
    monkeypatch.setattr(S, "opt_quotes", lambda *a, **k: {})
    S.PJ.update(day=None, list=[], t=0, optc={})
    S.pat_intraday_scan()
    r = S.PJ["scan"][0]
    assert r["opt"]["strike"] == 545 and r["opt"]["ltp"] == 9.6
    S.WT["frames"].clear()


def test_wiring():
    assert 'HD["total"] = len(names)' in SRC and 'PJ.setdefault("optc", {})' in SRC
    for k in ("<th>P/L 1 lot</th><th>Status</th><th>Buy → now</th>", "▼ BUY PE", "1.5 வருஷ daily candles download"):
        assert k in HTML, k
    assert 'APP_VERSION = "v183"' in SRC and 'const APPV="v183"' in HTML
