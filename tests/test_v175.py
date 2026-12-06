"""v175 🕸 KRT Spider Web AI: registry · consensus (independent evidence, conflicts) · Tamil proactive messages on state changes only ·
"ஸ்பைடர், …" answers from live numbers · official event calendar · honest skills registry · MARKET import fix."""
import json
import pathlib

import pandas as pd

import server as S
from krt import spider as SP, chief as CH

ROOT = pathlib.Path(__file__).resolve().parents[1]
HTML = (ROOT / "web" / "index.html").read_text()
SRC = (ROOT / "server.py").read_text()


def _sig(src, side="CE", sym="TATASTEEL", **k):
    d = {"symbol": sym, "side": side, "src": src, "time": "10:00", "kind": "call", "seg": "STOCK"}
    d.update(k)
    return d


def test_shared_inputs_count_once_and_conflict_reduces():
    a = SP.consensus([_sig("Breakout CE"), _sig("5-min ORB"), _sig("Volume+OI")], [], {"code": "STRONG_BULL"}, {}, {}, {}, {})
    c = a[0]
    assert c["n_indep"] == 2 and set(c["families"]) == {"structure", "flow"}          # ORB + breakout share structure → once
    b = SP.consensus([_sig("Breakout CE"), _sig("5-min ORB"), _sig("Volume+OI"), _sig("Footprint", side="PE")], [], {"code": "STRONG_BULL"}, {}, {}, {}, {})
    ce = [x for x in b if x["side"] == "CE"][0]
    assert ce["score"] < c["score"] and ce["conflict"] and any("conflict" in r for r in ce["reasons"])


def test_score_is_not_probability_and_bands():
    a = SP.consensus([_sig("Breakout CE", trend="with", vol_ratio=2.0, spread_pct=0.5)], [], {"code": "STRONG_BULL"}, {}, {"Metals": 2.0, "IT": -1.0},
                     {"TATASTEEL": "Metals"}, {})
    assert a[0]["band"] in ("ELITE", "HIGH QUALITY", "WAIT FOR CONFIRMATION", "EARLY RADAR", "REJECT") and len(a[0]["parts"]) == 9
    assert "NOT a win" in SP.__doc__


def test_proactive_only_on_transitions():
    now = pd.Timestamp("2026-12-07 10:30")
    base = {"session": "open", "regime": "SIDEWAYS", "crash": None, "acts": [], "events_soon": []}
    assert SP.proactive(base, dict(base), now) == []                                    # nothing changed → silent
    m = SP.proactive(base, dict(base, regime="STRONG_BEAR"), now)
    assert m and "மனன்" in m[0]["text"] and "PE" in m[0]["text"]
    a = {"id": "x1", "symbol": "TATASTEEL", "side": "CE", "strike": 150, "entry": 5, "sl": 4, "risk": 700, "score": 85, "status": "OPEN"}
    m = SP.proactive(base, dict(base, acts=[a]), now)
    assert m and m[0]["level"] == "critical" and "₹700" in m[0]["text"]
    m = SP.proactive(dict(base, acts=[a], acts_st={"x1": "OPEN"}), dict(base, acts=[dict(a, status="SL HIT")]), now)
    assert m and "average பண்ண வேண்டாம்" in m[0]["text"]


def test_answers_tamil_from_state():
    st = {"regime": {"txt": "↔ Sideways", "play": "range"}, "md": {}, "nifty_pct": 0.2, "sectors_top": [["Auto", 1.2], ["IT", -0.8]],
          "lists": {"top_ce": [], "top_pe": []}, "prot": {"trades": 1}, "acts": [], "no_trade": "market closed", "events": [], "cands": []}
    assert SP.intent("ஸ்பைடர், இப்ப மார்க்கெட் எப்படி இருக்கு?") == "market"
    assert "Auto" in SP.answer("ஸ்பைடர், இப்ப மார்க்கெட் எப்படி இருக்கு?", st)
    assert "setup இல்லை" in SP.answer("பெஸ்ட் CE call என்ன?", st)
    assert "skip" in SP.answer("இன்னைக்கு trade எடுக்கலாமா இல்ல skip பண்ணலாமா?", st)


def test_events_official_with_source():
    assert all(len(e) == 4 and e[3] for e in SP.EVENTS)
    ev = S._spider_events(pd.Timestamp("2026-12-09 20:00", tz="Asia/Kolkata"))
    assert any("FOMC" in e["name"] and e["bucket"] in ("1h", "12h") for e in ev)


def test_skills_registry_is_honest():
    k = SP.skills({})
    assert 150 <= k["n"] < 1000 and k["target"] == 1000 and "NOT built" in k["note"]
    assert len({s["id"] for s in k["skills"]}) == k["n"]                                 # unique ids, no filler


def test_chief_rejects_conflicting_sides():
    now = pd.Timestamp("2026-12-07 10:05")
    c1 = {"id": "a", "date": "2026-12-07", "time": "10:00", "symbol": "X", "side": "CE", "entry": 5, "sl": 4, "targets": [6.5, 8, 9.5], "lot": 550,
          "status": "OPEN", "ltp": 5, "source": "Chart pattern", "grade": "A"}
    c2 = dict(c1, id="b", side="PE", source="Volume+OI")
    cands, new, _ = CH.decide([c1, c2], [], {"md": {}, "regime": {}, "table": {}, "data_age": 3}, now, {})
    assert all(any("conflict" in r for r in x["reasons"]) for x in cands) and new is None


def test_server_wiring_and_market_import():
    assert "from krt.calls import STORE as _S, CALLS_LOCK as _CL, MARKET" in SRC
    assert '"/api/spider"' in SRC and '"/api/spider/ask"' in SRC and '"/api/spider/skills"' in SRC and '"spider": spider_tick()' in SRC
    st = S.spider_state(force=True)
    json.dumps(st)
    assert {"lists", "feed", "engines", "events", "latency", "registry"} <= set(st) and len(st["engines"]) == 20
    assert set(st["lists"]) == {"top_ce", "top_pe", "early", "reversal", "inst", "holding", "jackpot"}


def test_ui():
    assert 'id="spiderBox"' in HTML and 'data-p="spw"' in HTML and "function spAsk" in HTML and "function spMic" in HTML and "ta-IN" in HTML
    assert "TOP CE SETUPS" in HTML and "GLOBAL EVENT WATCHLIST" in HTML and "server error" in HTML


def test_version():
    assert 'APP_VERSION = "v175"' in SRC and 'const APPV="v175"' in HTML
