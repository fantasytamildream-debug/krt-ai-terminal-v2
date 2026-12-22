import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from krt import riser as RS  # noqa: E402


def _reset():
    RS.STATE.update(day=None, alerts=[], live=[], ai=[], ai_alerts=[])
    RS.LAST.clear()
    RS.AIP.update(day=None, seen=set())


def test_new_day_clears_yesterday_alerts_and_last_prices():
    _reset()
    RS.STATE.update(day="2026-12-21", alerts=[{"id": "W|1", "date": "2026-12-21", "time": "20:38:00"}])
    RS.LAST["W|1"] = 100.0
    RS.AIP.update(day="2026-12-21", seen={"W|1"})
    RS.restore({"day": "2026-12-21", "alerts": [{"id": "W|1"}], "last": {"W|1": 100.0}}, "2026-12-22")
    assert RS.STATE["day"] == "2026-12-22" and RS.STATE["alerts"] == [] and RS.LAST == {} and RS.AIP["seen"] == set()


def test_restart_keeps_only_rows_dated_today():
    _reset()
    saved = {"day": "2026-12-22", "alerts": [{"id": "A", "date": "2026-12-22"}, {"id": "OLD"}, {"id": "Y", "date": "2026-12-21"}],
             "last": {"A": 50.0, "OLD": 100.0, "Y": 90.0}, "ai_alerts": [{"id": "A", "date": "2026-12-22"}, {"id": "OLD"}]}
    RS.restore(saved, "2026-12-22")
    assert [a["id"] for a in RS.STATE["alerts"]] == ["A"] and RS.LAST == {"A": 50.0}
    assert [a["id"] for a in RS.STATE["ai_alerts"]] == ["A"] and RS.AIP["seen"] == {"A"}
    RS.restore(saved, "2026-12-22")                        # same day again → nothing changes
    assert [a["id"] for a in RS.STATE["alerts"]] == ["A"]


def test_speed_line_scope_fixed():
    h = open(os.path.join(os.path.dirname(__file__), "..", "web", "index.html"), encoding="utf-8").read()
    assert 'try{ const vb=$("verWarn"), sp=(s.sys||{}).speed||{};' in h
