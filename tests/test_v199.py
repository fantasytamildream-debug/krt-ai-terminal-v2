"""v199 🤖 Mannan AI agent: doctor (walk-forward, causes, repair only on unseen pass) · competition · 4-stage radar · sectors ·
strike AI · devil's advocate · routine · chat (fake transport, limits) · server snapshot + routes + UI."""
import pathlib
import sys
from datetime import datetime, timedelta

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from krt import agent as AG  # noqa: E402

SRC = (ROOT / "server.py").read_text()
HTML = (ROOT / "web" / "index.html").read_text()


def _calls(src, n_days=20, per_day=3, pnl=lambda d, k: 500, side=lambda d, k: "CE", hour=10, exch="NFO", sym="TCS"):
    out = []
    for d in range(n_days):
        day = (datetime(2026, 11, 2) + timedelta(days=d)).date().isoformat()
        for k in range(per_day):
            out.append({"source": src, "date": day, "time": f"{hour:02d}:{10 + k:02d}", "status": "T1 HIT DONE" if pnl(d, k) > 0 else "SL HIT",
                        "pnl_lot": pnl(d, k), "side": side(d, k), "symbol": sym, "exch": exch, "entry": 100, "sl0": 90, "sl": 90,
                        "targets": [108, 115, 125], "lot": 50, "exit": 89 if pnl(d, k) < 0 else 108})
    return out


def test_doctor_promote_pause_decay():
    good = _calls("Good", pnl=lambda d, k: 900 if k else -400)
    bad = _calls("Bad", pnl=lambda d, k: -700 if k else 300)
    decay = _calls("Decay", pnl=lambda d, k: (900 if k else -300) if d < 14 else (-800 if k else 200))
    rep = {r["name"].split(" · ")[1]: r for r in AG.doctor(good + bad + decay, [])}
    assert rep["Good"]["decision"] == "PROMOTE"
    assert rep["Bad"]["decision"] == "PAUSE"
    assert rep["Decay"]["decision"] == "DECAYING"
    assert rep["Good"]["unseen"]["n"] > 0 and rep["Good"]["train"]["n"] > rep["Good"]["unseen"]["n"]
    assert any(c["t"] == "Target SL-ஐ விட பக்கம்" for c in rep["Bad"]["causes"])      # T1 0.8R


def test_repair_needs_unseen_proof():
    # CE always wins, PE always loses → "CE மட்டும்" must pass the unseen check
    calls = _calls("Mixed", n_days=24, per_day=4, pnl=lambda d, k: 800 if k % 2 == 0 else -900, side=lambda d, k: "CE" if k % 2 == 0 else "PE")
    r = AG.doctor(calls, [])[0]
    assert r["repair"] and r["repair"]["rule"] == "CE மட்டும்" and r["repair"]["ok"] is True
    assert r["repair"]["verdict"].startswith("SHADOW TEST")
    # CE wins only in the OLD days → the repair must be rejected on unseen data
    calls = _calls("Fake", n_days=24, per_day=4, side=lambda d, k: "CE" if k % 2 == 0 else "PE",
                   pnl=lambda d, k: (800 if k % 2 == 0 else -900) if d < 16 else (-900 if k % 2 == 0 else -100))
    r = AG.doctor(calls, [])[0]
    assert r["repair"] is None or r["repair"]["ok"] is False


def test_competition_scores_and_ranks():
    rep = AG.doctor(_calls("Good", pnl=lambda d, k: 900 if k else -400) + _calls("Bad", pnl=lambda d, k: -700 if k else 300), [])
    C = AG.competition(rep)
    assert C[0]["name"].endswith("Good") and C[0]["rank"] == 1 and 0 <= C[-1]["score"] <= 100


def _bars(kind):
    t0 = datetime(2026, 12, 16, 9, 15)
    rows, p = [], 100.0
    for i in range(60):
        o = p
        p = p + (0.02 if i % 2 else -0.02)
        rows.append((t0 + timedelta(minutes=5 * i), o, max(o, p) + 0.05, min(o, p) - 0.05, p, 1000.0))
    if kind == "break":
        o = p
        p = p + 1.0
        rows.append((t0 + timedelta(minutes=300), o, p + 0.02, o - 0.02, p, 4000.0))
    return rows, t0 + timedelta(minutes=5 * len(rows) + 2)


def test_radar_stages():
    rows, now = _bars("quiet")
    a = AG.stage(rows, now)
    assert a and a["stage"] == 1 and a["fresh"]
    rows, now = _bars("break")
    a = AG.stage(rows, now)
    assert a["stage"] == 3 and a["side"] == "CE" and a["rv"] >= 1.5
    a = AG.stage(rows, now + timedelta(minutes=30))
    assert a["fresh"] is False                                   # stale candle flagged, never silently trusted


def test_sectors_strike_challenge_routine():
    S = AG.sectors([{"sector": "IT", "pct": 1.8}, {"sector": "Pharma", "pct": -1.2}], [{"s": "TCS", "pct": 2.0}, {"s": "INFY", "pct": 1.1}, {"s": "SUN", "pct": -1.5}],
                   {"TCS": "IT", "INFY": "IT", "SUN": "Pharma"})
    assert S[0]["sector"] == "IT" and S[0]["status"] == "Breakout" and S[0]["leader"]["s"] == "TCS" and S[-1]["flow"] == "Selling"
    plan = {"ok": True, "strikes": [{"strike": 100, "ltp": 10, "atm": True, "itm": False, "delta": 0.5, "spread": 0.8, "oi": 1e6, "risk": 1500, "lot": 50},
                                    {"strike": 110, "ltp": 2, "atm": False, "itm": False, "delta": 0.1, "spread": 6, "oi": 1e6, "risk": 500, "lot": 50},
                                    {"strike": 90, "ltp": 18, "atm": False, "itm": True, "delta": 0.7, "spread": 0.5, "oi": 1e6, "risk": 3200, "lot": 50}]}
    L = {x["strike"]: x["label"] for x in AG.strike_ai(plan)}
    assert L == {100: "Balanced", 110: "Avoid", 90: "Avoid"}
    c = AG.challenge({"symbol": "TCS", "side": "CE", "stage": 3, "rv": 2.1, "fresh": True, "late_atr": 0.4, "move_pct": 0.8}, S[0], [], None)
    assert c["take"] and any("history" in x for x in c["against"]) and c["verdict"] in ("WAIT", "AVOID", "WATCH → TAKE ஆக தயார்")
    r = AG.routine("09:20")
    assert sum(x["now"] for x in r) == 1 and next(x for x in r if x["now"])["t"] == "09:15"


def test_chat_limits_and_transport():
    AG.CHAT.update(day=None, n=0, last=0.0, log=[])
    seen = {}

    def post(body):
        seen.update(body)
        return {"content": [{"type": "text", "text": "WAIT — data இல்லை"}]}
    a = AG.chat("NIFTY CE எடுக்கலாமா?", {"radar": []}, _post=post)
    assert a.startswith("WAIT") and "SNAPSHOT" in seen["messages"][0]["content"] and "orders" in seen["system"][0]["text"]
    assert "நொடி" in AG.chat("again", {}, _post=post)                 # rate gap
    AG.CHAT.update(last=0.0, n=40)
    assert "limit" in AG.chat("x", {}, _post=post)


def test_server_and_ui_wiring():
    assert 'APP_VERSION = "v199"' in SRC
    for f in ("def agent_snapshot", '"/api/agent"', '"/api/agent/ask"', "AG.doctor(", "AG.challenge(", "AG.strike_ai("):
        assert f in SRC, f
    for f in ('data-p="agent"', 'id="p-agent"', "function agHTML", "function agAsk", "Self-Healing Strategy Doctor", "Early Big-Move Detector",
              "Sector Rotation AI", "Smart Strike AI", "Strategy Competition", "devil's advocate", 'APPV="v199"'):
        assert f in HTML, f


def test_server_snapshot_runs(monkeypatch):
    import server as S
    from krt.calls import STORE
    monkeypatch.setattr(STORE, "load", lambda: {"calls": {str(i): c for i, c in enumerate(_calls("Good", pnl=lambda d, k: 900 if k else -400))}, "trident": []})
    S.AGT.update(doc=None, doc_t=0)
    snap = S.agent_snapshot()
    assert snap["doctor"] and "radar" in snap and "routine" in snap and snap["limits"]
