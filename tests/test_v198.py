"""v198: Spider = மனன்'s winning list only (15 rules with profitable slices) · desk SKIP = skip · auto-OFF on a losing 30 days ·
Rising jackpot (T1 ≥ ₹2,500 · sector · volume · max 3) · trailing T1 → entry, T2 → T1 · fresh record · stability (one heavy scan, capped caches)."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from krt import spider as SP  # noqa: E402

SRC = (ROOT / "server.py").read_text()
HTML = (ROOT / "web" / "index.html").read_text()


def C(source, sym="NIFTY", side="CE", tm="10:10", exch="NFO", **kw):
    return {"source": source, "symbol": sym, "side": side, "time": tm, "exch": exch, **kw}


def test_rules_and_slices():
    assert len(SP.WL_RULES) == 15
    sb = "V4 ⚡ ICT Silver Bullet"
    assert SP.wl_rule(C(sb, "NIFTY", "CE", "10:05"))
    assert SP.wl_rule(C(sb, "FINNIFTY", "CE", "09:50"))
    assert not SP.wl_rule(C(sb, "BANKNIFTY", "PE", "10:38"))       # the 15-Dec loss
    assert not SP.wl_rule(C(sb, "NIFTY", "PE", "10:05"))
    assert not SP.wl_rule(C(sb, "NIFTY", "CE", "11:30"))
    assert SP.wl_rule(C("V4 🥈 Order Flow + Profile", "NIFTY")) and not SP.wl_rule(C("V4 🥈 Order Flow + Profile", "BANKNIFTY"))
    assert SP.wl_rule(C("🛢 🥈 Order Flow + Profile", "GOLD", exch="MCX"))
    assert SP.wl_rule(C("V4 🥉 Gamma Squeeze", tm="13:30")) and not SP.wl_rule(C("V4 🥉 Gamma Squeeze", tm="10:30"))
    assert SP.wl_rule(C("5-min ORB", "TCS", tm="13:05")) and not SP.wl_rule(C("5-min ORB", "TCS", tm="09:40"))
    assert SP.wl_rule(C("🛢 🥇 CQSMC PRO", "GOLD", tm="10:00", exch="MCX")) and not SP.wl_rule(C("🛢 🥇 CQSMC PRO", "GOLD", tm="19:00", exch="MCX"))
    assert SP.wl_rule(C("👑 Mannan Commodity", "CRUDEOIL", exch="MCX"))
    for bad in ("🛢 🔥 MCX Momentum Breakout", "My pick", "Chart pattern", "Goki Mannan Jackpot", "Volume+OI", "2K Profit Machine"):
        assert not SP.wl_rule(C(bad, "COPPER", exch="MCX")) and not SP.wl_rule(C(bad))
    assert SP.wl_rule({"engine": "INDEX", "lead": "Support & resistance §3.14"}, "trident")
    assert not SP.wl_rule({"engine": "STOCK", "lead": "Price momentum §3.1"}, "trident")


def test_elite_off_when_30d_negative_and_desk_skip_ignored():
    day = "2026-12-15"
    calls = [C("V4 🥇 CQSMC PRO", tm="11:30", date="2026-12-10", status="SL HIT", pnl_lot=-2000) for _ in range(8)]
    calls += [C("👑 Money Machine", "TCS", date="2026-12-10", status="T3 DONE", pnl_lot=3000, desk={"verdict": "SKIP"})]
    e = SP.elite_sources(calls, [], day)
    assert e["V4 🥇 CQSMC PRO — 11:00–13:00"].get("review") is True     # v241: review flag, not off
    assert e["👑 Money Machine"]["n"] == 0                     # desk-SKIP calls never count


def test_silver_calls_skip_desk_and_off_rules():
    day = "2026-12-15"
    base = dict(date=day, status="OPEN", entry=100, sl=90, targets=[115, 125, 135], ltp=100, lot=50, token="1", exch="NFO")
    calls = [dict(C("V4 ⚡ ICT Silver Bullet", "NIFTY", "CE", "10:00"), id="a", **base),
             dict(C("V4 ⚡ ICT Silver Bullet", "BANKNIFTY", "PE", "10:38"), id="b", **base),
             dict(C("👑 Money Machine", "TCS", "CE", "10:00"), id="c", desk={"verdict": "SKIP"}, **base)]
    out = SP.silver_calls(calls, [], {}, day, "10:05")
    assert [x["id"] for x in out] == ["a"]


def test_money_gate_cap_is_2500():
    assert SP.ELITE_CFG["max_risk"] == 2500


def test_trailing_tracker(monkeypatch):
    import server as S
    x = {"status": "OPEN", "token": "9", "exch": "NFO", "entry": 100.0, "sl": 90.0, "targets": [115.0, 125.0, 135.0], "lot": 50}
    seq = iter([116, 126, 120, 114.9])
    monkeypatch.setattr(S, "opt_quotes", lambda toks: {"9": {"ltp": next(seq)}})
    S._track_prem([x], "10:00", trail=True)
    assert x["status"] == "T1 HIT" and x["sl"] == 100.0
    S._track_prem([x], "10:05", trail=True)
    assert x["status"] == "T2 HIT" and x["sl"] == 115.0 and x.get("exit") is None
    S._track_prem([x], "10:10", trail=True)
    assert x["status"] == "T2 HIT"
    S._track_prem([x], "10:15", trail=True)
    assert x["status"] == "T2 then SL→T1" and x["exit"] >= 112.7 and x["pnl"] > 0


def test_trailing_t3_exit(monkeypatch):
    import server as S
    x = {"status": "T2 HIT", "token": "9", "exch": "NFO", "entry": 100.0, "sl": 115.0, "targets": [115.0, 125.0, 135.0], "lot": 50}
    monkeypatch.setattr(S, "opt_quotes", lambda toks: {"9": {"ltp": 136}})
    S._track_prem([x], "11:00", trail=True)
    assert x["status"] == "T3 DONE" and x["pnl"] == 1800


def test_rising_and_record_config():
    import server as S
    assert S.RJ_CFG["min_t1"] == 2500 and S.RJ_CFG["day_max"] == 3 and S.RJ_CFG["vol"] == 1.5
    assert S.SUG_CFG["day_max"] == 0 and S.BS_CFG["only_wl"] is True
    d = {"spider_rise": [{"date": "2026-12-11", "time": "12:24", "symbol": "SWIGGY", "status": "SL HIT", "pnl": -2208},
                         {"date": "2026-12-16", "time": "10:00", "symbol": "TCS", "status": "T3 DONE", "pnl": 4000}],
         "spider_sugg": [{"date": "2026-12-16", "time": "10:00", "symbol": "X", "status": "SL HIT", "pnl": -1000}]}
    rec = S.spider_record(d, [], [])
    assert rec["since"] == "2026-12-16" and rec["all"]["closed"] == 1 and rec["all"]["net"] == 4000
    assert rec["old"]["closed"] == 1 and rec["old"]["net"] == -2208          # old record kept visible, not deleted
    assert set(rec["fam"]) == {"🚀 Rising jackpot", "🥈 High-win"}


def test_sector_check_shapes():
    import server as S
    ok, txt = S._sector_check("ZZZUNKNOWN", "CE")
    assert ok is True and isinstance(txt, str)


def test_heavy_scans_throttled():
    import server as S
    S.HEAVY["t"] = __import__("time").time()
    n0 = S.HEAVY["skipped"]
    S.heavy_scans({}, None)
    assert S.HEAVY["skipped"] == n0 + 1


def test_wiring():
    assert 'APP_VERSION = "v' in SRC
    for f in ("def heavy_scans", "HIX[\"card\"]) > 40", "def _sector_check", "trail=True", "SPIDER_V198", '"only_wl": True', "T2 then SL→T1"):
        assert f in SRC, f
    for f in ("பழைய record", "winning list (${E.length} rules)", "T1 ≥ ₹2,500 · T1 → SL entry · T2 → SL T1", 'APPV="v'):
        assert f in HTML, f
