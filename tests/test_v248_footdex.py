"""v248 FOOTDEX edge: level-break alerts with footprint confirmation, big-player bursts, heavyweights, timing, reach."""
import datetime as dt, random, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v246_footdex as V
import test_v242_footdex as T
from krt import footdex as F, footdex_edge as FE


def test_break_events_one_per_candle_side_and_confirmation():
    e, now = V.run(110)
    ev = e.tapes["NIFTY"].edge_events
    br = [x for x in ev if x["kind"].endswith("BREAK")]
    assert br and len({(x["t"], x["side"]) for x in br}) == len(br)
    for x in br:
        assert (x["kind"] == "CONFIRMED BREAK") == any(l["ok"] for l in x["lines"])
        assert x["lines"] and x["ta"]


def test_big_player_burst_rules():
    e, now = V.run(110)
    big = [x for x in e.tapes["NIFTY"].edge_events if x["kind"].startswith("BIG")]
    assert big and all(x["x"] >= FE.CFG["burst_x"] for x in big)


def test_heavyweights_meter_and_no_data():
    e, now = V.run(40)
    h = FE.heavyweights(e, "NIFTY", now)
    assert h["verdict"] == "NO DATA" and h["total"] == 10
    random.seed(3)
    for j, sym in enumerate(("RELIANCE", "HDFCBANK", "ICICIBANK")):
        c = F.Contract(sym, "NFO", str(7000 + j), sym + "FUT", "2026-12-29")
        px, vol, seq = 1000.0, 0, 0
        for i in range(16 * 60):
            t = T.T0 + (40 - 16) * 60 + i
            px = round(px + .05 * (random.random() < .3), 2); vol += 500; seq += 1
            e.process(c, F.Quote(t, px + .05, px, px + .05, 500, 500, vol, 100, seq, t), t + .2)
    h = FE.heavyweights(e, "NIFTY", now)
    assert h["buying"] == 3 and h["verdict"] == "BUYING"
    assert FE.heavyweights(e, "SBIN", now) is None


def test_timing_windows():
    at = lambda hh, mm: dt.datetime(2026, 12, 23, hh, mm, tzinfo=F.IST).timestamp()
    assert FE.timing(at(9, 20))["state"] == "CAUTION" and FE.timing(at(10, 30))["state"] == "GOOD"
    assert FE.timing(at(12, 30))["state"] == "CAUTION" and FE.timing(at(15, 5))["state"] == "AVOID"
    assert FE.timing(at(23, 5), "MCX")["state"] == "AVOID"


def test_reach_in_atr():
    e, now = V.run(80)
    r = FE.reach(e.tapes["NIFTY"], e.live["fut_plan"])
    assert r and r["atr"] > 0 and [t["n"] for t in r["targets"]] == [1, 2, 3] and r["targets"][0]["atr"] <= r["targets"][2]["atr"]


def test_state_has_edge_and_js_wired():
    e, now = V.run(80)
    ed = e.state(now, "NIFTY")["pro"]["edge"]
    assert "error" not in ed and set(ed) >= {"events", "others", "heavy", "timing", "reach"}
    p = Path(F.__file__).resolve().parent.parent / "web" / "footdex.js"
    js = p.read_text(encoding="utf8")
    assert "edgeHTML" in js and "myLineAlerts" in js and subprocess.run(["node", "--check", str(p)]).returncode == 0
