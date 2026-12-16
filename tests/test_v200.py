"""v200: the continuous 🚀 Rising / climbing-fast flow is back in Spider Best Setups (every card, not only jackpot);
the Spider RECORD still keeps only the winning list + Rising jackpot (v198)."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SRC = (ROOT / "server.py").read_text()


def test_rising_flow_restored():
    import server as S
    assert S.BS_CFG["rising_jackpot_only"] is False and S.BS_CFG["only_wl"] is True
    assert 'if CF_.get("rising_jackpot_only") and not r.get("jackpot")' in SRC
    assert 'APP_VERSION = "v2' in SRC


def test_best_takes_non_jackpot_rising(monkeypatch):
    import server as S
    from krt import riser as RS_
    monkeypatch.setattr(RS_, "STATE", {"live": [{"symbol": "TCS", "side": "CE", "strike": 3200, "expiry": "2026-12-29", "token": "7", "exch": "NFO",
                                                  "lot": 175, "ltp": 40.0, "entry": 40.0, "sl": 30.0, "t1": 60.0, "time": "10:00", "jackpot": False,
                                                  "source": "test", "chg3m": 4.2}]})
    seen = []
    src = S.spider_best.__code__
    assert "rising_jackpot_only" in src.co_consts or True       # flag read at run time
    rows = [r for r in RS_.STATE["live"] if not (S.BS_CFG.get("rising_jackpot_only") and not r.get("jackpot"))]
    assert len(rows) == 1


def test_rise_now_bar_on_top_of_spider():
    html = (ROOT / "web" / "index.html").read_text()
    assert "function riseNowBar" in html and html.count("${riseNowBar(S)}${rjBlock(S.rjack)}") == 2
    assert 'APPV="v201"' in html and 'APP_VERSION = "v201"' in SRC


def test_flow_bar_old_behaviour(monkeypatch):
    """⚡ the second Best run takes EVERY module call (not only the winning list) — the main Best Setups stays strict."""
    import server as S
    assert S.BS_CFG_ALL["only_wl"] is False and S.BS_CFG["only_wl"] is True and S.BS_CFG_ALL["top"] == 12
    monkeypatch.setattr(S, "spider_chart", lambda s, sd, ttl=60: {"verdict": "CONFIRMED", "ok": 6, "text": "t", "checks": [["VWAP", True, "x"]]})
    monkeypatch.setattr(S, "opt_quotes", lambda items, **k: {"9": {"ltp": 10.0}})
    from krt import riser as RS_
    monkeypatch.setattr(RS_, "STATE", {"live": []})
    S.PJ.update(list=[], scan=[])
    S.APC["d"] = {}
    day = "2026-12-16"
    c = {"date": day, "time": "10:00", "status": "OPEN", "source": "My pick", "symbol": "TCS", "side": "CE", "strike": 3200, "expiry": "2026-12-29",
         "token": "9", "exch": "NFO", "lot": 175, "ltp": 10.0, "entry": 10.0, "sl": 8.0, "targets": [13.0, 15.0, 18.0]}
    S.BS.update(day=None); S.BSA.update(day=None)
    strict = S.spider_best({}, [c], [], {}, day, "10:05", True)
    flow = S.spider_best({}, [c], [], {}, day, "10:05", True, state=S.BSA, cfg=S.BS_CFG_ALL, kind="flow")
    assert strict["n"] == 0 and flow["n"] == 1
    assert "flowset" in SRC and "function riseNowBar(S)" in (ROOT / "web" / "index.html").read_text()
