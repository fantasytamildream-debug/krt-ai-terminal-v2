"""v247 FOOTDEX AI guide, footprint entry gate, Claude ask (fake transport), chart page wiring."""
import json, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v246_footdex as V
from krt import footdex as F, footdex_guide as FG


def test_guide_zones_are_dominance_based_and_lines_exist():
    e, now = V.run(80)
    with e.lock:
        g = FG.guide(e, "NIFTY", now)
    assert g["ok"] and g["head"] and g["flow"] in ("BUYERS", "SELLERS", "BALANCED")
    keys = {(z["side"], z["k"]) for z in g["zones"]}
    assert not any(("BUY", k) in keys and ("SELL", k) in keys for _, k in keys)       # never both at one price
    assert all(z["net"] > 0 for z in g["zones"]) and g["lines"]
    assert g["verdict"]["gate"] in ("TAKE", "WAIT") and len(g["verdict"]["why"]) == 2


def test_guide_without_signal_gives_both_conditions():
    e, now = V.run(70)
    e.live = None
    with e.lock:
        g = FG.guide(e, "NIFTY", now)
    assert g["ok"] and g["verdict"] is None and {l["side"] for l in g["lines"]} <= {"CE", "PE"} and "trade வேண்டாம்" in g["head"]


def test_entry_gate_blocks_against_flow():
    e, now = V.run(80)
    tape = e.tapes["NIFTY"]
    ok_ce, _ = FG.entry_gate(tape, "CE", e.cfg)
    ok_pe, why = FG.entry_gate(tape, "PE", e.cfg)
    assert ok_ce and not ok_pe and why[0].startswith("✗")
    assert e.live["fp_gate"] == "PASS"


def test_gate_off_setting():
    e, now = V.run(80, settings=F.Settings(gate=False))
    assert e.live and e.live["fp_gate"] == "OFF"


def test_ai_ask_uses_facts_and_daily_limit(monkeypatch):
    e, now = V.run(80)
    seen = {}
    def post(body):
        seen["body"] = body
        return {"content": [{"type": "text", "text": "25979 மேல் close ஆனால் CE (paper)."}]}
    FG.AI.update(day=None, n=0)
    monkeypatch.setenv("FOOTDEX_AI_MAX", "1")
    r = FG.ask(e, "NIFTY", "CE எடுக்கலாமா?", now, _post=post)
    assert r["ok"] and "CE" in r["text"] and r["used"] == 1
    facts = json.loads(seen["body"]["messages"][0]["content"].split("FACTS:\n", 1)[1].split("\n\nUSER QUESTION")[0])
    assert facts["symbol"] == "NIFTY" and facts["last_5m_candles"] and facts["live_signal"]["side"] == "CE"
    assert "never promise profit" in seen["body"]["system"] and "TAMIL" in seen["body"]["system"]
    assert FG.ask(e, "NIFTY", "again", now, _post=post)["ok"] is False


def test_ai_needs_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    e = F.Engine(now=0)
    assert FG.ask(e, "NIFTY", "x")["ok"] is False


def test_chart_page_features_present():
    p = Path(F.__file__).resolve().parent.parent / "web" / "footdex.js"
    js = p.read_text(encoding="utf8")
    for w in ("requestFullscreen", "Heikin Ashi", "supertrend", "rsi(", "subscribeClick", "pinch:true", "/api/footdex/ai", "/api/footdex/guide", "fut_plan"):
        assert w in js, w
    assert subprocess.run(["node", "--check", str(p)]).returncode == 0
