import server as S


def _card(**k):
    r = {"symbol": "TCS", "side": "CE", "strike": 4000, "exch": "NFO", "ltp": 50, "sl": 40, "targets": [60, 70, 80], "lot": 175,
         "checks": [["a", True]] * 7, "rr2": 2.5, "run": 1.0, "state": "NEW", "src": "Momentum Breakout", "score": 80, "token": "1",
         "ctx": {"market_ok": True, "sector": {"ok": True}, "crowd": {"ok": True}, "jackpot": False}}
    r.update(k)
    return r


def test_grades(monkeypatch):
    monkeypatch.setattr(S, "_agent_doc", lambda: [{"name": "OPT · Zinc Loser", "decision": "PAUSE", "n": 50}])
    monkeypatch.setattr(S, "_track_prem", lambda *a, **k: False)
    S.FR.update(day=None, list=[])
    F = {"best": [_card(symbol="A"), _card(symbol="B", rr2=1.5, run=4, state="WEAKENING"),
                  _card(symbol="C", rr2=1.5, run=4, state="WEAKENING", checks=[["a", False]] * 7, ctx={}),
                  _card(symbol="D", src="Zinc Loser x")]}
    d = {}
    out = S.flow_grade(F, d, "2026-12-16", "10:30")
    t = {r["symbol"]: r["tier"] for r in out["best"]}
    assert t == {"A": "BEST", "B": "GOOD", "C": "RISKY", "D": "RISKY"}
    assert out["best"][0]["symbol"] == "A"
    rec = {x["symbol"]: x["tier"] for x in d["spider_flow"]}
    assert rec == {"A": "BEST", "B": "GOOD"}
    assert "BEST" in out["grades"] and out["grades"]["BEST"]["open"] == 1


def test_late_nse_not_best(monkeypatch):
    monkeypatch.setattr(S, "_agent_doc", lambda: [])
    monkeypatch.setattr(S, "_track_prem", lambda *a, **k: False)
    S.FR.update(day=None, list=[])
    out = S.flow_grade({"best": [_card(rr2=1.6)]}, {}, "2026-12-16", "14:30")
    assert out["best"][0]["tier"] == "GOOD"


def test_agent_picks_order():
    S.SPD["t"] = __import__("time").time()
    S.SPD["d"] = {"flowset": {"best": [dict(_card(symbol="X"), tier="BEST"), dict(_card(symbol="Y"), tier="GOOD"), dict(_card(symbol="Z"), tier="RISKY")]},
                  "bestset": {"best": [_card(symbol="W", side="PE")]}, "rjack": {"list": []}}
    p = S.agent_picks()
    assert [x["symbol"] for x in p] == ["X", "W", "Y"]
    assert p[0]["verdict"].startswith("TAKE")


def test_agent_picks_wait():
    S.SPD["t"] = __import__("time").time()
    S.SPD["d"] = {"flowset": {"best": [dict(_card(symbol="Z"), tier="RISKY")]}}
    p = S.agent_picks()
    assert len(p) == 1 and p[0]["verdict"].startswith("WAIT")
    S.SPD["d"] = None
    assert S.agent_picks() == []


def test_frontend():
    h = open("web/index.html").read()
    assert "🏆 Best மட்டும்" in h and "AI-ன் CALL" in h and "🤖 AI decide" in h and "AI choice" in h
