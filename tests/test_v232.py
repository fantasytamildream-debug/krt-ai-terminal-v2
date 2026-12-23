import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import server as S  # noqa: E402

H = open(os.path.join(os.path.dirname(__file__), "..", "web", "index.html"), encoding="utf-8").read()


class _Ag:
    calls = 0

    def paused(self, k):
        return False

    def quotes(self, req):
        _Ag.calls += 1
        assert list(req) == ["NSE"]
        return {"111": {"ltp": 1249.0, "percentChange": -1.49, "high": 1268.5, "low": 1225.7, "open": 1265, "exchFeedTime": "22-Dec-2026 15:29:59"}}


def test_quote_fallback_when_live_feeds_are_empty(monkeypatch):
    S.FAQ.clear()
    import pandas as pd
    monkeypatch.setattr(S.FF,"clock",lambda:pd.Timestamp("2026-12-22 15:30:01"))
    _Ag.calls = 0
    monkeypatch.setattr(S, "_fa_live", lambda sym: None)
    monkeypatch.setattr(S, "angel_configured", lambda: True)
    monkeypatch.setattr(S, "get_angel", lambda: _Ag())
    import krt.instruments as I
    monkeypatch.setattr(I, "load", lambda p: {"eq": {"360ONE": "111"}})
    out = S.fa_live_all(["360ONE"])
    assert out["360ONE"]["ltp"] == 1249.0 and out["360ONE"]["pct"] == -1.49 and out["360ONE"]["t"] == "15:29:59"
    S.fa_live_all(["360ONE"])
    assert _Ag.calls == 1                      # cached — no second Angel call


def test_quote_fallback_respects_pause(monkeypatch):
    S.FAQ.clear()

    class P(_Ag):
        def paused(self, k):
            return True
    monkeypatch.setattr(S, "_fa_live", lambda sym: None)
    monkeypatch.setattr(S, "angel_configured", lambda: True)
    monkeypatch.setattr(S, "get_angel", lambda: P())
    assert S.fa_live_all(["360ONE"]) == {}


def test_frontend_timeframes_and_ltp():
    assert 'tfb("5","5 min")' in H and 'tfb("15","15 min")' in H and 'tfb("30","30 min")' in H and 'tfb("D","1 Day")' in H
    assert "async function faDrawI()" in H and "/api/candles?symbol=" in H and "function faLiveBarI()" in H
    assert 'c=+((faLP(s.symbol)||{}).ltp||s.close)' in H
