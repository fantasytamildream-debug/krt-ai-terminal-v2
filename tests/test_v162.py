"""v162: trend-day override (Index Jackpot on a rally day) · AI pick time · chart click never waits behind background scans ·
World Top honest counts/reasons · Rising jackpot marks."""
import datetime as dt
import pathlib
import threading
import time

from krt import predict as PR, riser as R

ROOT = pathlib.Path(__file__).resolve().parents[1]
HTML = (ROOT / "web" / "index.html").read_text()


def _res(pct, spot, hi, lo):
    return {"index": [{"index": "NIFTY", "spot": spot, "pct": pct, "day_high": hi, "day_low": lo, "pcr": 1.0, "chain": []}], "oi_buildup": {}, "gex": []}


def test_trend_day_beats_range():
    PR.STATE["learned"] = {"use": True, "b": 0, "w": {}, "bd": 0, "wd": {}}          # learned model says 50/50 → RANGE
    lq = {f"S{i}": {"pct": 0.9 if i < 160 else -0.5} for i in range(200)}
    P = PR.compute(_res(0.86, 25830, 25860, 25600), lq, dt.datetime(2026, 11, 30, 9, 45))
    assert P["dir"] == "UP" and P["prob"] >= 62 and P["trend_day"] and "trend-day" in P["src"]
    # a small day stays RANGE
    P2 = PR.compute(_res(0.3, 25700, 25720, 25600), lq, dt.datetime(2026, 11, 30, 9, 45))
    assert P2["dir"] == "RANGE" and not P2["trend_day"]
    PR.STATE.pop("learned", None)


def test_index_jackpot_trend_day_and_since():
    src = (ROOT / "krt" / "fullscan.py").read_text()
    assert 'P_.get("trend_day") and jp_min > 62' in src and 'P_["jp_since"]' in src and "JPSEEN = {}" in src
    assert "P.jp_since?tBox(P.jp_since)" in HTML and "${P.jp_min||70}%+" in HTML


def test_ai_pick_shows_time():
    assert "AI picked at" in HTML and "function aipFirst" in HTML and "t:r.since||r.first||r.time" in HTML


def test_interactive_skips_priority_wait():
    from krt.angel_api import Angel as AngelClient
    ag = AngelClient.__new__(AngelClient)
    ag._prio, ag._prio_t = -1, time.time()                # some background thread holds priority
    t0 = time.time()
    with ag.interactive():
        ag._yield()
    assert time.time() - t0 < 0.5
    src = (ROOT / "server.py").read_text()
    assert src.count("with _interactive():") >= 3


def test_worldtop_honest_reason_and_counts():
    src = (ROOT / "server.py").read_text()
    assert "even with a perfect option — not strong enough yet" in src and 'checked=WT.get("checked")' in src
    assert "with a method signal" in HTML


def test_rising_jackpot_flag():
    r = {"id": "J", "symbol": "ABC", "strike": 100.0, "side": "CE", "state": "STRONG", "burst": True, "lots3m": 600, "source": "x",
         "watch": False, "hidden": False, "from_entry": 3.0, "to_t1": 12.0, "t1": 120.0}
    late = dict(r, id="L", from_entry=20.0)
    against = dict(r, id="A", side="PE")
    R.ai_rank([r, late, against], {"mkt": "UP"})
    assert r["jackpot"] and not late["jackpot"] and not against["jackpot"]
    assert "function rsJack" in HTML and "🎰 JACKPOT CHANCE" in HTML and "💰 JACKPOT MOVE" in HTML


def test_chart_slow_message():
    assert "broker is slow right now" in HTML
