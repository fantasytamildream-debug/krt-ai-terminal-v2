"""v245 FOOTDEX insight: decision box, meter, patterns, profile, direction, MTF, readiness, why/why-no, alerts data."""
import json, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v242_footdex as T
from krt import footdex as F, footdex_insight as FI

STATUSES = {"NO TRADE", "WATCHING", "CE SETUP", "PE SETUP", "CONFIRMED", "ACTIVE", "MISSED", "TARGET HIT", "SL HIT", "EXIT", "STALE DATA", "CLOSED"}


def state_at(mins, seed=4, **kw):
    e, _ = T.simulate("estimate", seed=seed, mins=mins)
    now = T.T0 + mins*60
    return e, now, e.state(now, "", **kw)


def test_active_call_insight():
    e, now, st = state_at(80)
    I = st["insight"]
    assert "error" not in I and I["decision"]["status"] == "ACTIVE" and I["decision"]["status"] in STATUSES
    assert I["call"]["why"]["rows"] and all(set(r) == {"k", "ok"} for r in I["call"]["why"]["rows"])
    t = I["tracking"]
    assert t["stage"] == "Entry Triggered" and [x["tracked"] for x in t["targets"]] == [True, False, False]
    r = I["risk"]
    assert r["active"] and r["entries_left"] == 2 and r["paused"] == "One setup already in progress"


def test_meter_is_share_of_classified_volume_and_labels():
    e, now, st = state_at(80)
    p = st["insight"]["detail"]["press"]
    assert p["buy_pct"] + p["sell_pct"] == 100 and p["control"] in ("BUYERS", "SELLERS", "BALANCED")
    assert p["coverage"] is not None and "unclassified" in p
    for x in st["insight"]["detail"]["patterns"] + st["insight"]["detail"]["traps"]:
        assert x["estimated"] is True and x["ta"]


def test_mtf_direction_readiness():
    e, now, st = state_at(80)
    d = st["insight"]["detail"]
    assert [m["tf"] for m in d["mtf"]] == ["1 Min", "3 Min", "5 Min", "15 Min", "30 Min"]
    assert all(m["dir"] in ("Bullish", "Bearish", "Neutral") for m in d["mtf"])
    assert d["direction"]["label"] in ("Strong Bullish", "Bullish", "Sideways", "Bearish", "Strong Bearish", "Possible Reversal", "Possible Fake Breakout")
    rd = d["readiness"]
    assert len(rd["rows"]) == 10 and rd["score"] == sum(r["pts"] for r in rd["rows"]) and all(r["max"] == 10 for r in rd["rows"])


def test_watching_why_no_top3_prealerts():
    e, now, st = state_at(74.5)
    I = st["insight"]
    assert I["decision"]["status"] in ("WATCHING", "NO TRADE", "CE SETUP", "PE SETUP")
    assert I["call"] is None
    W = I["detail"]["why_no"]
    assert W["reasons"] and all(len(x) < 160 for x in W["need"])
    assert len(I["top3"]) <= 3 and all(x["score"] >= 50 for x in I["top3"])
    assert all(p["key"].startswith(p["symbol"] + "|") for p in I["prealerts"])


def test_stale_data_blocks_and_mini_payload():
    e, _ = T.simulate("estimate", seed=4, mins=60)
    late = T.T0 + 60*60 + 120
    I = e.insight(late)
    assert I["decision"]["status"] == "STALE DATA" and I["prealerts"] == [] and I["top3"] == []
    m = e.state(T.T0 + 60*60, "", mini=True)
    assert set(m) == {"live", "decision", "prealerts", "events", "top3"}


def test_strategy_stats_flags_small_samples():
    rows = [dict(setup="Value breakout", status="CLOSED", net=v, exited=i, created=T.T0 + i*60, symbol="NIFTY", day="2026-12-23",
                 entered=1, rr=2) for i, v in enumerate([500, -300, -300, 900])]
    s = FI.strategy_stats(rows, "all", "2026-12-23")[0]
    assert s["wins"] == 2 and s["losses"] == 2 and s["max_consec_losses"] == 2 and s["pf"] == 2.33 and s["flag"].startswith("Sample")


def test_js_served_and_parses():
    js = F._js().decode("utf8")
    assert "PAPER MODE" in js and "Copy Telegram" in js and "api.telegram" not in js
    p = Path(F.__file__).resolve().parent.parent / "web" / "footdex.js"
    assert subprocess.run(["node", "--check", str(p)]).returncode == 0
