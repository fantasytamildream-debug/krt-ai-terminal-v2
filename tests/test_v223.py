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


def _ag():
    import threading
    from krt import angel_api as AA
    ag = AA.Angel.__new__(AA.Angel)
    ag._lk, ag._last = threading.Lock(), 0
    ag.ensure = lambda: None
    ag._yield = lambda: None
    return AA, ag


def test_rate_message_in_json_counts_as_block_per_endpoint(monkeypatch):
    AA, ag = _ag()
    monkeypatch.setattr(AA.time, "sleep", lambda s: None)
    n = {"i": 0}

    def fn():
        n["i"] += 1
        if n["i"] == 1:
            return {"status": False, "message": "Access denied because of exceeding access rate", "errorcode": "AB1021"}
        return {"status": True, "data": {}}
    ag._TL.on = True
    try:
        assert ag._call(fn, kind="quote")["status"]
    finally:
        ag._TL.on = False
    assert ag.blocks_by == {"quote": 1} and ag.last_block_kind == "quote" and ag.rate_hits == 1


def test_quote_budget_counts():
    AA, ag = _ag()
    for _ in range(5):
        ag._quote_slot()
    assert ag.quote_used(60) == 5 and ag.quote_used(3600) == 5
    assert AA.Angel.QUOTE_PER_MIN < 500 and AA.Angel.QUOTE_PER_HOUR < 5000
