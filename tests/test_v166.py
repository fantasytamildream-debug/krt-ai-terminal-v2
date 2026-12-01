"""v166: 5 AI agents on every call · strategy locks → warnings · phone + voice only for fresh TAKE calls with time."""
import pathlib

import pandas as pd

from krt import calls as CL, notify as NT

ROOT = pathlib.Path(__file__).resolve().parents[1]
HTML = (ROOT / "web" / "index.html").read_text()
NOW = pd.Timestamp("2026-12-01 10:52")


def _c(**k):
    c = {"symbol": "NIFTY", "side": "PE", "kind": "INDEX-OI", "source": "Index OI", "entry": 100.0, "sl": 85.0, "targets": [115, 130, 145],
         "risk": 975, "date": "2026-12-01", "time": "10:52", "expiry": "2026-12-08", "exch": "NFO"}
    c.update(k)
    return c


def test_desk_take_wait_skip(monkeypatch):
    monkeypatch.setitem(CL.MARKET, "idx_pct", {"NIFTY": -0.8})
    monkeypatch.setitem(CL.MARKET, "nifty_pct", -0.8)
    monkeypatch.setattr(CL, "_turn_ok", lambda s: False)
    monkeypatch.setattr(CL, "breadth_now", lambda: (60, 140))
    monkeypatch.setitem(CL.PROVEN, "recent", {})
    d = CL.ai_desk(_c(), NOW)
    assert d["verdict"] == "TAKE" and d["pass"] == 5 and len(d["agents"]) == 5
    d = CL.ai_desk(_c(side="CE"), NOW)                                   # against the day → direction veto
    assert d["verdict"] == "SKIP" and not d["agents"][0]["ok"]
    d = CL.ai_desk(_c(entry=47.25, sl=22.15, targets=[52.15, 55.5]), NOW)   # broken plan → risk veto
    assert d["verdict"] == "SKIP" and not d["agents"][3]["ok"]
    d = CL.ai_desk(_c(expiry="2026-12-01"), pd.Timestamp("2026-12-01 13:30"))
    assert not d["agents"][1]["ok"] and d["verdict"] == "TAKE"           # 4/5, timing is not a veto
    monkeypatch.setitem(CL.PROVEN, "recent", {"Index OI": {"n": 20, "win": 30, "net": -9000, "w": 5000, "l": 14000}})
    d = CL.ai_desk(_c(expiry="2026-12-01"), pd.Timestamp("2026-12-01 13:30"))
    assert d["verdict"] == "WAIT" and d["pass"] == 3


def test_strategy_locks_are_unlocked():
    assert {"Q_RETIRED", "Q_WEAK_MODULE", "Q_MODULE_PAUSED", "Q_LEARNED"} <= CL.UNLOCK
    src = (ROOT / "krt" / "calls.py").read_text()
    assert 'was removed — unlocked, small size' in src and 'c["desk"] = ai_desk(c, now)' in src


def test_phone_only_fresh_take(monkeypatch):
    sent = []
    monkeypatch.setattr(NT, "push", lambda title, body, **k: sent.append(title))
    calls = {"a": _c(id="a", signal_time="2026-12-01 10:51", status="OPEN", desk={"verdict": "TAKE", "pass": 5}),
             "b": _c(id="b", signal_time="2026-12-01 10:51", status="OPEN", desk={"verdict": "SKIP", "pass": 2}),
             "c": _c(id="c", signal_time="2026-12-01 10:40", status="OPEN", desk={"verdict": "TAKE", "pass": 5})}

    class St:
        dirty = False

        def load(self):
            return {"calls": calls}
    import threading
    monkeypatch.setattr(NT, "_store", lambda: (St(), threading.Lock()))
    NT.notify_tick(NOW)
    assert len(sent) == 1 and "AI 5/5 TAKE" in sent[0] and "10:52" in sent[0] and "📊 Index" in sent[0]


def test_ui_voice_desk():
    assert "function deskSpeak" in HTML and "function aiDeskHTML" in HTML and "function speakAI" in HTML and 'vMode()==="ai"&&!VALLOW' in HTML
    assert "A I agents ${D.pass} of 5 say take" in HTML and "(age??99)<=3&&run<=5" in HTML and "Voice: yellow + my trades only" in HTML
