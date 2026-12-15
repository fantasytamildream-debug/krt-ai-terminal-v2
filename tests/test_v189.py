"""v189: intraday targets in R · pattern jackpot calls off · Spider never stops · Trident §3.14/§3.1 straight through · Rising jackpot lane."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import server as S  # noqa: E402

HTML = (ROOT / "web" / "index.html").read_text()
SRC = (ROOT / "server.py").read_text()


def test_intraday_targets_are_r_multiples_not_far_zones():
    T = S._t5r(83839.77, 84621.05, "PE", [76975.52, 70077.41, 69100.0])          # SENSEX bug: daily zones 8 % away
    R = 84621.05 - 83839.77
    assert len(T) == 5 and T == sorted(T, reverse=True)
    assert all(83839.77 - t <= 3.6 * R for t in T) and T[0] >= 83839.77 - 1.3 * R
    T2 = S._t5r(100.0, 99.0, "CE", [101.55])                                      # zone 1.55 R snaps T2 (1.5 R)
    assert 101.55 in T2


def test_pattern_jackpot_calls_off_and_spider_never_stops():
    assert S.PJ_CFG["calls"] is False and S.PJ_CFG["ready_alerts"] is False
    assert S.SPIDER_STOP is False and S._spider_paused("jackpot") is None


def test_rise_jackpot_lane(monkeypatch):
    from krt import riser as RS_
    monkeypatch.setattr(RS_, "STATE", {"live": [
        {"symbol": "NIFTY", "side": "PE", "strike": 25700, "expiry": "2026-12-15", "token": "1", "exch": "NFO", "lot": 65, "ltp": 130.0, "entry": 128,
         "sl": 106.0, "t1": 160.0, "from_entry": 1.5, "jackpot": True, "ai_against": False, "lots3m": 59427, "source": "Index ATM"},
        {"symbol": "VBL", "side": "PE", "strike": 425, "token": "2", "exch": "NFO", "lot": 1000, "ltp": 12.0, "sl": 10.5, "t1": 12.2,
         "from_entry": 20, "jackpot": True, "ai_against": False}]})
    monkeypatch.setattr(S, "spider_chart", lambda *a, **k: {"ok": 6, "verdict": "CONFIRMED", "text": "6/7"})
    monkeypatch.setattr(S, "_track_prem", lambda *a, **k: False)
    monkeypatch.setitem(S.RJ_CFG, "min_t1", 1000)        # v198 adds T1 ≥ ₹2,500 · sector · volume — this test checks the lane itself
    monkeypatch.setitem(S.RJ_CFG, "vol", 0)
    monkeypatch.setitem(S.RJ_CFG, "day_max", 6)
    monkeypatch.setattr(S, "_sector_check", lambda *a: (True, "test"))
    S.RJ.update(day=None, list=[], seen={}, why={}, t=0)
    d = {}
    out = S.rise_jackpot(d, "2026-12-10", "13:00", True)
    L = out["list"]
    assert len(L) == 1 and L[0]["symbol"] == "NIFTY" and L[0]["risk"] <= 2500
    assert (L[0]["targets"][0] - L[0]["entry"]) * L[0]["lot"] >= 1000
    assert any("late" in v["why"] for v in out["why"].values())            # VBL: +20 % from entry → skipped
    assert d["spider_rise"]


def test_wiring():
    assert 'APP_VERSION = "v1' in SRC and '"🚀 Rising jackpot"' in SRC and "§3.14" in SRC and 'it["options"]' in SRC
    for f in ("function rjBlock", "function tfPlan", "function hOptPanel", "rjBlock(S.rjack)", "HOPT["):
        assert f in HTML, f
