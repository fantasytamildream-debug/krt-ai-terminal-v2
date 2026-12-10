"""v181: no CE + PE TAKE NOW together (chart decides) · no duplicate option cards · jackpots need chart confirm, skip 9:15–9:30,
loss guard (2 SL / −₹3,000) · commodity guidance removed from the Spider messages."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import server as S  # noqa: E402

SRC = (ROOT / "server.py").read_text()
HTML = (ROOT / "web" / "index.html").read_text()


def _p(side, strike, ts):
    return {"symbol": "NIFTY", "side": side, "strike": strike, "state": "TAKE NOW", "take": True, "why": "big futures flow, fresh", "ts": ts}


def test_conflict_chart_decides(monkeypatch):
    monkeypatch.setattr(S, "spider_chart", lambda s, sd, ttl=60: {"verdict": "CONFIRMED" if sd == "PE" else "WAIT", "ok": 6 if sd == "PE" else 3})
    out = {"a": _p("CE", 25950, "2026-12-09 09:19"), "b": _p("PE", 25950, "2026-12-09 09:18"), "c": _p("PE", 25950, "2026-12-09 09:18")}
    S._pick_conflicts(out)
    live = [v for v in out.values() if v["state"] == "TAKE NOW"]
    assert len(live) == 1 and live[0]["side"] == "PE"
    assert "CONFLICT" in out["a"]["why"] and out["a"]["state"] == "SKIP"


def test_conflict_no_side(monkeypatch):
    monkeypatch.setattr(S, "spider_chart", lambda s, sd, ttl=60: {"verdict": "WAIT", "ok": 4})
    out = {"a": _p("CE", 25950, "2026-12-09 09:19"), "b": _p("PE", 25950, "2026-12-09 09:18")}
    S._pick_conflicts(out)
    assert all(v["state"] == "SKIP" for v in out.values())


def test_loss_guard(monkeypatch):
    monkeypatch.setattr(S, "SPIDER_STOP", True)
    day = str(S.now_ist().date())
    S.PJ["list"] = [{"date": day, "status": "SL HIT", "pnl": -700}, {"date": day, "status": "SL HIT", "pnl": -500}]
    assert "paused" in (S._spider_paused("jackpot") or "")
    S.PJ["list"] = []
    S.SUG["list"] = [{"date": day, "status": "SL HIT", "pnl": -3200}]
    assert "−₹3,000" in (S._spider_paused("jackpot") or "")
    S.SUG["list"] = []


def test_wiring():
    assert 'cur["commodity_lines"] = []' in SRC and 'hm >= "09:30" and not _spider_paused("jackpot")' in SRC
    assert "${spComBlock(S.commodity)}" not in HTML and "loss guard" in HTML
    assert 'APP_VERSION = "v1' in SRC and 'const APPV="v1' in HTML
