"""v179: paper table P/L + capital · holding PAPER tier + 📐 pattern holding calls · Chief alt-strike actionable · Spider big-lot fallback ·
Spider calls record · intraday patterns (5m / 15m) + 🎰 pattern jackpot · timeframe switch · Mannan Commodity pinned."""
import pathlib
import sys
import time

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import server as S  # noqa: E402
from krt import spider as SP, chartpat as CP, chief as CH  # noqa: E402

SRC = (ROOT / "server.py").read_text()
HTML = (ROOT / "web" / "index.html").read_text()


def test_mannan_commodity_pinned():
    import pytest
    pytest.skip("v182: replaced by the 7-strategy whitelist (test_v182)")
    assert SP.is_pinned("calls", "👑 Mannan Commodity")
    assert SP.is_pinned("calls", "🛢 🔥 MCX Momentum Breakout + 👑 Mannan Commodity")
    assert SP.is_pinned("calls", "👑 Money Machine")


def test_tf_scaling_restores_globals():
    rng = np.random.default_rng(1)
    idx = pd.date_range("2026-12-01 09:15", periods=200, freq="15min")
    c = 1000 * np.exp(np.cumsum(rng.normal(0, 0.003, 200)))
    df = pd.DataFrame({"open": c, "high": c * 1.001, "low": c * 0.999, "close": c, "volume": 1.0}, index=idx)
    p0, c0 = dict(CP.PCFG), dict(CP.CFG)
    a = CP.analyze(df, "X", "15m")
    assert CP.PCFG == p0 and CP.CFG == c0
    assert a is None or (a["tf"] == "15m" and len(a["daily"][0]) == 7 and " " in a["daily"][-1][0])


def test_track_prem():
    S.opt_quotes = lambda items, *a, **k: {"T": {"ltp": 13.0}}
    L = [{"token": "T", "exch": "NFO", "entry": 10, "sl": 8, "targets": [12, 14], "lot": 100, "status": "OPEN"}]
    assert S._track_prem(L, "11:00") and L[0]["status"] == "T1 HIT" and L[0]["sl"] == 10 and L[0]["pnl"] == 300


def test_pattern_jackpot_scan(monkeypatch):
    monkeypatch.setitem(S.PJ_CFG, "min_t1", 0)
    monkeypatch.setitem(S.PJ_CFG, "calls", True)
    monkeypatch.setitem(S.PJ_CFG, "min_prem", 0)
    monkeypatch.setitem(S.PJ_CFG, "open_after", "09:15")
    monkeypatch.setattr(S, "pj_gate", lambda *a, **k: [])
    idx = pd.date_range("2026-12-08 09:15", periods=150, freq="5min")
    df = pd.DataFrame({"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0, "volume": 1000.0}, index=idx)
    df.iloc[-1, df.columns.get_loc("volume")] = 4000.0                 # trigger candle volume 4×
    S.WT["frames"].clear()
    S.WT["frames"]["ZZZ"] = (time.time(), df)
    pat = {"name": "Bull flag", "side": "CE", "status": "BREAKOUT", "dist": 0.5, "score": 92, "since": 1, "level": 99.5,
           "plan": {"stop": 98.0, "target": 104.0, "rr": 3.0}}
    monkeypatch.setattr(CP, "analyze", lambda d, s, tf="1D": {"all": [dict(pat)]})
    monkeypatch.setattr(S, "market_open", lambda t: True)
    monkeypatch.setattr(S, "load_inst", lambda p: {"mcx_fut": {}, "eq": {}})
    monkeypatch.setattr(S, "_wt_daily", lambda s: None)
    monkeypatch.setattr(S, "fit_option", lambda *a, **k: ({"strike": 100, "expiry": "2026-12-29", "token": "9", "exch": "NFO", "lot": 500, "contract": "C"},
                                                         {"ltp": 4}, {"entry": 4.0, "sl": 3.0, "targets": [5.5, 6, 7], "risk_lot": 500}, None, 0))
    monkeypatch.setattr(S, "opt_quotes", lambda *a, **k: {})
    monkeypatch.setattr(S, "spider_chart", lambda s_, sd, ttl=60: {"verdict": "CONFIRMED", "ok": 6, "text": "chart 6/7"})   # v181
    _n = S.now_ist
    monkeypatch.setattr(S, "now_ist", lambda: _n().replace(hour=11, minute=0))
    S.PJ.update(day=None, list=[], t=0)
    S.pat_intraday_scan()
    J = S.pat_jackpot_state()
    assert len(J["today"]) == 1 and J["today"][0]["status"] == "OPEN" and J["today"][0]["strike"] == 100
    assert any(m["kind"] == "jackpot" for m in S.SPD.get("ext", []))
    S.WT["frames"].clear()


def test_chief_qualified_threshold():
    assert CH.CFG["score_qual"] == 75 and 'thr = CFG["score_qual"]' in (ROOT / "krt" / "chief.py").read_text()


def test_wiring():
    for k in ("def pat_holding_calls", '"PAPER"', "alt_strike=True", "def spider_record", '"big_risk"', "def pat_intraday_loop",
              '"/api/patterns/tf"', '"spider_silver"', '"🎰 Pattern jackpots"'):
        assert k in SRC, k
    for k in ("function spRecordBlock", "function patJackBlock", "function patIntraBlock", "function patTF", '"Capital",c=>', "📝 PAPER", ".ptbl"):
        assert k in HTML, k
    assert 'APP_VERSION = "v1' in SRC and 'const APPV="v1' in HTML
