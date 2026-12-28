"""v253: reach odds, Angel-aligned buckets, 1h/1D, session alert rule, mood, advance level, block info, Chart Room fallback,
fnoadv no-history message, Patterns tab next to FOOTDEX, Rising chips."""
import os
import time
from types import SimpleNamespace as NS

from tests.test_v246_footdex import run
from krt import footdex_pro as FP, footdex_reach as FR, footdex_picks as FX

ROOT = os.path.join(os.path.dirname(__file__), "..")
JS = open(os.path.join(ROOT, "web", "footdex.js"), encoding="utf-8").read()
HTML = open(os.path.join(ROOT, "web", "index.html"), encoding="utf-8").read()
SRV = open(os.path.join(ROOT, "server.py"), encoding="utf-8").read()


def _rows(trend, n=400, seed=1):
    import random
    random.seed(seed)
    rows, px, t0 = [], 100.0, 1_797_000_000 // 86400 * 86400 + 33300
    for i in range(n):
        day, k = divmod(i, 75)
        t = t0 + day * 86400 + k * 300
        o = px
        px = px + trend + random.uniform(-.3, .3)
        v = 1000 * (3 if k % 25 == 13 else 1)
        rows.append([t, o, max(o, px) + .1, min(o, px) - .1, px, v])
    return rows


def test_reach_study_counts_up_breaks_in_an_uptrend():
    r = FR.study(_rows(.08))
    assert r["UP"]["n"] >= 3 and r["UP"]["p"][0] is not None
    assert r["UP"]["p"][0] >= r["UP"]["p"][1] >= r["UP"]["p"][2]          # T1 ≥ T2 ≥ T3 always
    flat = FR.study(_rows(0.0, seed=3))
    assert all(v is None or 0 <= v <= 100 for s in ("UP", "DN") for v in flat[s]["p"])


def test_buckets_match_angel_sessions():
    nse_915 = 1_797_000_000 // 86400 * 86400 + 33300 - 19800          # 09:15 IST as epoch
    assert FP.bucket(nse_915 + 600, 1800) == nse_915                  # 09:25 → 09:15 bar (30m)
    assert FP.bucket(nse_915 + 3700, 3600) == nse_915 + 3600          # 10:16 → 10:15 bar (1h)
    assert FP.bucket(nse_915 + 600, 3600, "MCX") == nse_915 - 900     # MCX hours start 09:00
    assert (FP.bucket(nse_915, 86400) + 19800) % 86400 == 0           # daily = IST midnight
    assert FP.bucket(nse_915 + 400, 300) == nse_915 + 300
    assert FP.TF["60"] == 3600 and FP.TF["D"] == 86400 and "60" in FP.AIV and "D" in FP.AIV


def test_chart_1h_and_daily_from_ticks():
    e, now = run(95)
    for tf in ("60", "D"):
        c = FP.angel_chart(e, "NIFTY", tf, now)
        assert c["ok"] and c["candles"]
    assert "TFS=['1','3','5','15','30','60','D']" in JS and "function bt(t)" in JS


def test_session_rule_mcx_after_1530_only():
    ist = lambda h, m: time.mktime(time.strptime("2026-12-28 %02d:%02d" % (h, m), "%Y-%m-%d %H:%M")) - time.timezone - 19800
    day = ist(11, 0)
    assert FX.session_ok("NIFTY", day) and not FX.session_ok("CRUDEOIL", day)
    eve = ist(16, 0)
    assert FX.session_ok("CRUDEOIL", eve) and not FX.session_ok("NIFTY", eve)
    assert "def alert_session_filter" in SRV and "_big = alert_session_filter(_big)" in SRV
    assert "function alertOK(x)" in HTML and "!nseHrs()" in HTML


def test_market_mood_and_block_info():
    e, now = run(95)
    P = e.insight(now, "NIFTY", "today")["picks"]
    M = P["mood"]
    assert M["mood"] in FX.MOODS and M["emoji"] and len(M["parts"]) == 4
    bi = e.block_info(now)
    assert set(bi) >= {"code", "ta", "risk_left", "trades", "max_trades"}
    e.history.insert(0, dict(reason="SL", exited=now - 60, net=-500, entered=now - 300, status="CLOSED"))
    e.live = None
    bi = e.block_info(now)
    assert bi["code"] == "Stoploss cooldown" and 0 < bi["left_s"] <= e.cfg.cooldown and "ஓய்வு" in bi["ta"]


def test_advance_level_detects_absorption_before_breakout(monkeypatch):
    m = []
    t0 = 1_797_000_000 // 300 * 300
    for i in range(36):
        tight = i >= 30
        px = 100.0 + (0 if tight else (i % 5) * .3)
        m.append(NS(start=t0 + i * 60, o=px, h=px + (.05 if tight else .4), l=px - (.05 if tight else .4), c=px,
                    delta=(400 if tight else (30 if i % 2 else -30)), total=1000, bad=False))
    five = [NS(start=t0 + k * 300, o=100, h=101.5, l=99, c=100, delta=0, total=5000) for k in range(20)]
    monkeypatch.setattr(FP, "five", lambda tape, n=40: five[-n:])
    tape = NS(minutes=m, latest=NS(ltp=100.0), width=.05, contract=NS(symbol="TEST"), __dict__={})
    tape.edge_events = []
    a = FX.advance(tape, t0 + 36 * 60)
    assert a and a["kind"] == "ADVANCE BUY" and a["trigger"] > a["zone"][1] and a["sl"] < a["zone"][0]


def test_board_and_ui_pieces():
    from krt import footdex_guide as G
    e, now = run(95)
    g = G.guide(e, "NIFTY", now)
    B = g["board"]
    assert B and B["mode"] in ("BREAK", "WAIT")
    P = B["active"] if B["mode"] == "BREAK" else B["pre"][0]
    assert len(P["targets"]) == 3 and P["sl"] is not None
    for k in ("function boardPanel", "fd-board", "CH.blinkL", "CH.ib", "🎰 JACKPOT CE", "🚨 CRASH PE", "fd-side", "fd-sec1",
              "function moodHTML", "function advHTML", "🧭 அடுத்து என்ன செய்யணும்?", "function MEAN", "BUYERS அதிகம்", "💡"):
        assert k in JS, k


def test_chartroom_falls_back_to_footdex_ticks():
    from krt import chartroom as CR, footdex as F
    e, now = run(95)
    old = F._ENGINE
    F._ENGINE = e
    try:
        d = CR.fdx_df("NIFTY", None, 5)
        assert d is not None and len(d) >= 10 and set(d.columns) >= {"open", "high", "low", "close", "volume"}
    finally:
        F._ENGINE = old
    assert "fdx_df(c[\"symbol\"], now)" in open(os.path.join(ROOT, "krt", "chartroom.py"), encoding="utf-8").read()
    assert "from krt.chartroom import fdx_df" in SRV


def test_fnoadv_no_history_is_a_message_not_typeerror():
    assert "daily candles இப்போ Angel-இலிருந்து கிடைக்கல" in SRV and 'R.get("lib") or []' in SRV


def test_patterns_tab_next_to_footdex_and_rising_chips():
    i, j = HTML.index('data-p="footdex"'), HTML.index('data-p="pat"')
    assert 0 < j - i < 120
    assert "function rnChips(x)" in HTML and "${rnChips(x)}" in HTML and "Institution ↑↑ HIGH" in HTML
