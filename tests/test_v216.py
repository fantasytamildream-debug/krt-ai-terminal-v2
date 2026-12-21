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
    assert "with _interactive():" in src[j:j + 1500]
    h = open(os.path.join(os.path.dirname(__file__), "..", "web", "index.html"), encoding="utf-8").read()
    assert "if(!INT.R&&!INT.sym) intelHome()" in h and "if(sy!==INT.sym) return;" in h and "F.wait" in h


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
