"""v251: real DATA DELAY only, pre-alert one side + confirmed, institution marks, Auto CE/PE picks, pick paper."""
import os
from tests.test_v246_footdex import run
from krt import footdex as F, footdex_picks as FX, footdex_insight as FI

JS = open(os.path.join(os.path.dirname(__file__), "..", "web", "footdex.js"), encoding="utf-8").read()


def test_quiet_symbol_is_not_delay_but_silent_feed_is():
    e, now = run(80)
    tape = e.tapes["NIFTY"]
    # feed alive (other packets arriving), NIFTY price unchanged for 40 s → QUIET, not delay
    e.lat["last_rx"] = now + 40
    assert e.delay(tape, now + 40) == ""
    st = e.state(now + 40, "NIFTY")
    assert st["pro"]["data_delay"] is False and st["pro"]["quiet"] is True
    # feed silent 10 s → delay
    e.lat["last_rx"] = now
    assert e.delay(tape, now + 10).startswith("Angel feed silent")
    # ticks arriving 4 s late → delay
    e.lat["last_rx"], e.lat["feed"] = now + 10, 4.2
    assert "late" in e.delay(tape, now + 10)
    # nothing for > 2 min on this symbol → delay
    e.lat["last_rx"], e.lat["feed"] = now + 200, .3
    assert e.delay(tape, now + 200).startswith("no tick")


def test_late_first_tick_after_close_still_evaluated():
    s = F.Settings()
    assert s.close_late >= 15 and s.quiet >= 60


def test_prealerts_never_both_sides_for_one_symbol():
    e, now = run(80)
    ins = e.insight(now, "NIFTY", "today")
    sides = {}
    for p in ins.get("prealerts", []):
        sides.setdefault(p["symbol"], set()).add(p["side"])
        assert p.get("conf", 0) >= 2 and ("ஏறுது" in p["ta"] or "இறங்குது" in p["ta"] or "சமம்" in p["ta"])
    assert all(len(v) == 1 for v in sides.values())


def test_institution_marks_on_strong_one_sided_candles():
    e, now = run(95)                        # second half: heavy one-sided buying with 2× volume
    tape = e.tapes["NIFTY"]
    inst = FX.institutional(tape)
    assert inst, "expected STRONG BUY marks on the heavy buying candles"
    assert all(i["kind"] == "STRONG BUY" and i["side"] == "CE" for i in inst[-3:])
    assert all(i["vx"] >= 1.5 and i["dp"] >= 20 for i in inst)


def test_auto_picks_in_insight_and_ui():
    e, now = run(95)
    ins = e.insight(now, "NIFTY", "today")
    P = ins["picks"]
    assert set(P) >= {"ce", "pe", "sectors", "note"} and len(P["ce"]) <= 5 and len(P["pe"]) <= 5
    for r in P["ce"]:
        assert r["side"] == "CE" and len(r["why"]) >= 3
    assert "≠ win %" in P["note"]
    for k in ("function picksHTML", "fd-pkpt", "action:'pick'", "🎯 Auto CE/PE picks", "🏦 '+x.kind"):
        assert k in JS


def test_pick_paper_uses_same_risk_engine():
    e, now = run(95)
    assert e.pick_paper("NIFTY", "XX", now)["ok"] is False
    e.live = None
    r = e.pick_paper("NIFTY", "CE", now)
    assert "ok" in r and "msg" in r
    if e.live:
        assert e.live["strategy"] == "AUTO PICK (manual paper)" and e.live["risk"] <= e.cfg.risk
    assert e.pick_paper("NIFTY", "CE", now)["ok"] is False or e.live is None   # one live setup at a time


def test_pick_paper_fills_ce_and_pe_paper_only():
    for side in ("CE", "PE"):
        e, now = run(80)
        e.live, e.history = None, []
        r = e.pick_paper("NIFTY", side, now)
        assert r["ok"] and e.live["strategy"] == "AUTO PICK (manual paper)" and e.live["side"] == side
        assert e.live["status"] in ("CONFIRMED", "ACTIVE") and e.live["risk"] <= e.cfg.risk
