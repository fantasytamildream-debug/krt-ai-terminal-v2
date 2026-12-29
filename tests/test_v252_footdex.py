"""v252: no all-day RISK BLOCK after a data gap, quiet option not cancelled, lights/tier/strike/plan, volume breakouts."""
import os
from tests.test_v246_footdex import run
from krt import footdex as F

JS = open(os.path.join(os.path.dirname(__file__), "..", "web", "footdex.js"), encoding="utf-8").read()


def _active():
    for side in ("CE", "PE"):
        e, now = run(80)
        e.live, e.history = None, []
        if e.pick_paper("NIFTY", side, now)["ok"] and e.live and e.live.get("entered"):
            return e, now
    raise AssertionError("no paper fill")


def test_data_gap_closes_paper_trade_and_entries_continue():
    e, now = _active()
    r = e.live
    e.lat["last_rx"] = now                       # feed silent
    e.expire(now + 40)
    assert e.live is None and r["status"] == "CLOSED" and r["estimated_exit"]
    assert not any(h["status"] == "UNRESOLVED" for h in e.history)
    assert e.restricted(now + 41) != "Unresolved fill today. Entries suspended"


def test_old_unresolved_rows_are_cleared_on_start():
    e, now = _active()
    r = e.live
    r.update(status="UNRESOLVED", reason="Option data gap", ended=now)
    e.live = None
    e._fix_unresolved(now)
    assert r["status"] == "CLOSED" and r["net"] is not None
    assert e.restricted(now) != "Unresolved fill today. Entries suspended"


def test_quiet_option_is_not_a_gap_while_feed_alive():
    e, now = _active()
    r = e.live
    e.lat["last_rx"] = now + 60                  # other symbols still ticking
    r["quote_t"] = now                           # this option quiet for 60 s
    e.expire(now + 60)
    assert e.live is r                           # still managed


def test_picks_lights_tier_strike_plan_and_breakouts():
    e, now = run(95)
    P = e.insight(now, "NIFTY", "today")["picks"]
    r = P["ce"][0]
    assert r["tier"] in ("BEST", "GOOD", "WATCH") and len(r["lights"]) == 10 and r["lit"] == sum(x["ok"] for x in r["lights"])
    assert r["opt"] and r["opt"]["contract"].endswith("CE") and r["plan"]["trigger"] > r["plan"]["sl"]
    assert any(b["kind"] == "BREAKOUT" and b["vx"] >= 2 for b in P["breakouts"])
    for k in ("fd-best", "🔥 BEST", "✅ GOOD", "fd-lights", "STRONG VOLUME", "🎯 <b", "'bo|'"):
        assert k in JS
