import os
import sys
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import server as S  # noqa: E402


def test_market_hours_helper():
    tz = "Asia/Kolkata"
    assert S._mkt_hours(pd.Timestamp("2026-12-21 09:33", tz=tz))
    assert not S._mkt_hours(pd.Timestamp("2026-12-21 16:00", tz=tz))
    assert not S._mkt_hours(pd.Timestamp("2026-12-20 10:00", tz=tz))          # Sunday


def test_fa_no_autobuild_in_market_hours():
    src = open(os.path.join(os.path.dirname(__file__), "..", "server.py"), encoding="utf-8").read()
    i = src.index("def fa_loop():")
    body = src[i:i + 900]
    assert "if _mkt_hours(t):" in body and "stale = False" in body
    assert "_core_ready()" in src[src.index("def holding_loop"):src.index("def holding_state")]


def test_core_ready(monkeypatch):
    monkeypatch.setitem(S.STATE, "full", None)
    assert not S._core_ready()


def test_intel_interactive_and_tab_fix():
    src = open(os.path.join(os.path.dirname(__file__), "..", "server.py"), encoding="utf-8").read()
    j = src.index('if self.path.startswith("/api/intel"):')
    assert "with _interactive():" in src[j:j + 4000]
    h = open(os.path.join(os.path.dirname(__file__), "..", "web", "index.html"), encoding="utf-8").read()
    assert "if(sy!==INT.sym) return;" in h and "F.wait" in h


def test_speed_doctor():
    sp = S.speed_state()
    for k in ("threads", "cpu_limit", "cpu_pct", "throttled_pct", "busy", "tips"):
        assert k in sp
    assert "speed" in S.sys_state()
    h = open(os.path.join(os.path.dirname(__file__), "..", "web", "index.html"), encoding="utf-8").read()
    assert "⚡ Speed: CPU" in h


def test_mem_high_follows_real_limit():
    assert S.MEM_HIGH >= 400
    if S.MEM_LIMIT and S.MEM_LIMIT >= 600 and not os.environ.get("KRT_MEM_HIGH"):
        assert S.MEM_HIGH == int(S.MEM_LIMIT * 0.78)
    assert "mem_limit" in S.sys_state()


def _R(price=100.0, live=True):
    z = {"lo": 98.0, "hi": 99.0, "mid": 98.5, "score": 3}
    zb = {"lo": 103.0, "hi": 104.0, "mid": 103.5, "score": 3}
    return {"ok": True, "atr15": 1.0, "final": "WAIT FOR RETRACEMENT",
            "header": {"symbol": "NIFTY", "kind": "INDEX", "price": price, "time": "2026-12-21 10:55", "htf": "BULL", "live": live},
            "bull": {"zone": z, "entry": [98.0, 99.0], "sl": 97.5, "targets": [102.0, 104.0, 106.0], "status": "WAITING", "why": "", "confirm": "MSS"},
            "bear": {"zone": zb, "entry": [103.0, 104.0], "sl": 104.5, "targets": [100.0, 98.0, 96.0], "status": "WAITING", "why": "", "confirm": "MSS"}}


def _live(monkeypatch):
    """v242: v241 intel_live needs a fresh, stamped tick inside market hours."""
    t0 = pd.Timestamp("2026-12-21 10:58:00")
    monkeypatch.setattr(S.FF, "clock", lambda: t0)
    monkeypatch.setattr(S, "market_open", lambda t: True)
    return str(t0)


def test_intel_live_wait_far_and_take_at_zone(monkeypatch):
    st = _live(monkeypatch)
    monkeypatch.setitem(S.TICK, "items", {"NIFTY": {"ltp": 101.0, "stamp": st}})
    monkeypatch.setattr(S, "pat_option_plan", lambda *a, **k: {"expiry": "2026-12-30", "sel": {"ltp": 50.0, "delta": 0.5, "strike": 101, "lot": 75}})
    R = S.intel_live(_R(), "NIFTY", {"fno": []})
    bull = next(c for c in R["calls"] if c["side"] == "BULL")
    assert bull["verdict"].startswith("⏳") and bull["dist"] == 2.0 and "2.00 points" in bull["why"]
    assert bull["option"]["at_zone"] and bull["option"]["entry"][1] < 50          # premium estimated at the zone, not today's LTP
    bear = next(c for c in R["calls"] if c["side"] == "BEAR")
    assert bear["verdict"].startswith("❌")                                       # against the HTF
    R2 = _R()
    R2["bull"]["status"] = "CONFIRMED"
    monkeypatch.setitem(S.TICK, "items", {"NIFTY": {"ltp": 98.6, "stamp": st}})
    c = next(c for c in S.intel_live(R2, "NIFTY", {"fno": []})["calls"] if c["side"] == "BULL")
    assert c["verdict"].startswith("✅") and c["option"]["entry"][0] <= 50 <= c["option"]["entry"][1] * 1.0001 + 1
    t = S.intel_telegram(S.intel_live(R2, "NIFTY", {"fno": []}))
    assert "BUY NIFTY 101 CE" in t and "Buying Range" in t and "Stoploss" in t


def test_intel_live_sl_broken(monkeypatch):
    st = _live(monkeypatch)
    monkeypatch.setitem(S.TICK, "items", {"NIFTY": {"ltp": 97.0, "stamp": st}})
    monkeypatch.setattr(S, "pat_option_plan", lambda *a, **k: {})
    c = next(c for c in S.intel_live(_R(), "NIFTY", {"fno": []})["calls"] if c["side"] == "BULL")
    assert "DON'T" in c["verdict"]


def test_angel_hour_guard():
    from krt.angel_api import Angel
    assert Angel.CANDLE_PER_HOUR <= 4800 and Angel.HOUR_RESERVE > 0
    src = open(os.path.join(os.path.dirname(__file__), "..", "server.py"), encoding="utf-8").read()
    assert 'qq.get("build") and not FA["busy"] and not _mkt_hours()' in src and "elif not _bg_heavy_ok():" in src
