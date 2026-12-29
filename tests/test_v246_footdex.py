"""v246 FOOTDEX Pro: market states, disconnect, stale quotes, symbol switching, signals, footprint maths, duplicates,
paper entry / exit, risk limits, backtest (no look-ahead), OI analyzer, POST routes behind auth."""
import datetime as dt, json, random, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.path.insert(0, str(Path(__file__).resolve().parent))
import pandas as pd
import test_v242_footdex as T
from krt import footdex as F, footdex_pro as FP, footdex_bt as FB, footdex_oi as FO


def run(mins, seed=4, prev=None, sign=1, settings=None):
    random.seed(seed)
    e = F.Engine(cfg=settings or F.Settings(), now=0)
    if prev:
        e.log.previous = lambda c, today: dict(prev)
    bid, vol, seq = 26000.0, 0, 0
    for i in range(int(mins * 60)):
        t = T.T0 + i; m = i / 60
        buy = random.random() < .5 + (.32 * sign if m >= 75 else 0)
        ltp = bid + .5 if buy else bid
        step = random.choice([.5, 1, 1.5]) if random.random() < .35 else 0
        bid = round(bid + (step if buy else -step), 2)
        vol += sum(random.randint(1, 4) * 75 for _ in range(random.randint(3, 12))) * (2 if m >= 75 else 1); seq += 1
        e.process(T.FUT, F.Quote(t, ltp, bid, bid + .5, 750, 750, vol, 75, seq, t), t + .2)
        for c, sg in ((T.CE, 1), (T.PE, -1)):
            o = round(max(5, 120 + sg * .5 * (bid - 26000)), 1)
            e.process(c, F.Quote(t, o, round(o - .1, 2), round(o + .1, 2), 1500, 1500, vol // 3, 75, seq, t), t + .2)
    return e, T.T0 + mins * 60


def test_market_closed_ticks_rejected_and_no_trade():
    e = F.Engine(now=0)
    night = dt.datetime(2026, 12, 23, 16, 0, tzinfo=F.IST).timestamp()
    q = F.Quote(night, 26000, 25999.5, 26000.5, 750, 750, 1000, 75, 1, night)
    assert e.process(T.FUT, q, night + .2) is False and e.lat["rejected"] == 1
    st = e.state(night, "NIFTY")
    assert st["pro"]["card"]["status"] == "NO TRADE"


def test_disconnect_cancels_pending_and_keeps_profile():
    e, now = run(80)
    assert e.live and e.live["status"] in ("CONFIRMED", "ACTIVE")
    tape = e.tapes["NIFTY"]; n = len(tape.minutes)
    was = e.live["status"]
    e.disconnect(now)
    assert e.ws == "RECONNECTING" and e.tapes["NIFTY"] is tape and len(tape.minutes) == n
    if was == "ACTIVE":                       # v252: entered trade stays; closed at last mark only if data stays away
        assert e.live and e.live["status"] == "ACTIVE"
        e.expire(now + 40)
        assert e.live is None and e.history[0]["status"] == "CLOSED" and e.history[0]["estimated_exit"]
    else:
        assert e.live is None and e.history[0]["status"] == "EXPIRED"


def test_stale_data_blocks_entry_and_shows_delay():
    e, now = run(80)
    st = e.state(now + 10, "NIFTY")
    assert st["pro"]["data_delay"] is True
    if e.live and e.live["status"] == "CONFIRMED":
        assert e.manual("enter", now + 10)["msg"].startswith("DATA DELAY")
    tape = e.tapes["NIFTY"]
    f = dict(status="CANDIDATE", side="CE", level=1, underlying=tape.latest.ltp, t=1, score=80, ref={}, setup="x")
    e.live = None
    e.consider(tape, f, now + 10)
    assert f["reason"].startswith("DATA DELAY")


def test_rapid_symbol_switching():
    e = F.Engine(now=0)
    for i, s in enumerate(["SBIN", "INFY", "TCS", "LT", "ITC", "RELIANCE"]):
        e.want_symbol(s, 100 + i)
    assert len(e.want) == 4 and "SBIN" not in e.want and "RELIANCE" in e.want
    assert e.active_names(["NIFTY"], 200)[:1] == ["NIFTY"] and e.active_names(["NIFTY"], 99999) == ["NIFTY"]
    for s in ("SBIN", "XYZ", ""):
        st = e.state(T.T0, s)
        assert "error" not in st["pro"]


def test_footprint_maths():
    e, now = run(80)
    with e.lock:
        fp = FP.footprint(e, e.tapes["NIFTY"], "5", 12)
    run_cvd = 0
    for c in fp["candles"]:
        cells = c["cells"]
        assert c["buy"] == sum(x[2] for x in cells) and c["sell"] == sum(x[1] for x in cells)
        assert c["delta"] == c["buy"] - c["sell"]
        run_cvd += c["delta"]; assert c["cvd"] == run_cvd
        if cells:
            assert c["poc"] == max(cells, key=lambda x: x[1] + x[2] + x[3])[0]
    for tf in ("1", "3", "15", "30"):
        with e.lock:
            assert FP.footprint(e, e.tapes["NIFTY"], tf, 10)["candles"]
    assert fp["arrows"] and fp["arrows"][0]["label"] == "BUY"


def test_strong_rules_and_score_weights():
    e, now = run(80)
    with e.lock:
        tape = e.tapes["NIFTY"]; bars = FP.five(tape, 20)
        s = FP.strong(e, tape, bars, "CE", now)
        sc = FP.score(e, tape, bars, "CE", None, None, now)
    assert len(s["rows"]) == 9 and s["ok"] == all(r[1] for r in s["rows"])
    assert sum(r["max"] for r in sc["rows"]) == 100 and sc["score"] == sum(r["pts"] for r in sc["rows"])
    assert FP.grade(92) == "Exceptional setup" and FP.grade(59) == "No trade"


def test_25_detections_have_rules():
    e, now = run(80)
    with e.lock:
        d = FP.detections(e.tapes["NIFTY"], FP.five(e.tapes["NIFTY"]), None, now)
    assert [x["n"] for x in d] == list(range(1, 26)) and all(x["rule"] for x in d)
    assert {x["k"] for x in d if x["inferred"]} == {"Stop-loss hunting pattern", "Possible iceberg activity", "Institutional activity indicators"}


def test_strategies_abc_reach_the_paper_engine_without_duplicates():
    prev = dict(poc=26000.0, vah=26012.0, val=25988.0, high=26030, low=25970, source="test")
    names, ids = set(), []
    for seed in range(1, 9):
        e, now = run(140, seed=seed, prev=prev, sign=1 if seed % 2 else -1)
        names |= {r.get("strategy") for r in e.history}
        ids += [r["id"] for r in e.history]
        assert len({r["id"] for r in e.history}) == len(e.history)
        assert sum(1 for r in e.history if r["status"] in ("CONFIRMED", "ACTIVE")) <= 1
        assert all(r.get("break_state") in FP.STATES for r in e.history)
    assert {"A · POC Bounce", "B · Value Area Reversal"} <= names


def test_paper_manual_exit_and_lot_sizing():
    e, now = run(80)
    r = e.live
    assert r["status"] == "ACTIVE" and r["lots"] >= 1 and r["lot"] == 75 * r["lots"] and r["risk"] <= 2500
    q = e.quotes[(2, "2001")]
    res = e.manual("exit", q.t + .5)
    assert res["ok"] and e.live is None and e.history[0]["reason"] == "MANUAL EXIT"
    assert e.history[0]["net"] == round((e.history[0]["exit"] - e.history[0]["entry"]) * e.history[0]["lot"] - 60, 2)


def test_risk_blocks_when_one_lot_exceeds():
    e, now = run(80, settings=F.Settings(risk=200, daily_loss=200))
    assert not any(r.get("entered") for r in e.history)
    assert e.tapes["NIFTY"].evaluation.get("reason", "").startswith(("Risk limit", "Needs fresh")) or not e.history


def test_trailing_sl_moves_up_only():
    e, now = run(125)
    tr = [r for r in e.history if r.get("trail_n")]
    for r in tr:
        assert r["sl"] >= r["sl0"]


def test_backtest_no_lookahead_and_metrics():
    idx = pd.date_range("2026-12-21 09:15", periods=375, freq="1min").append(pd.date_range("2026-12-22 09:15", periods=375, freq="1min"))
    px = [100 + (i % 40) * .1 for i in range(375)] + [101.5 - i * .01 if i < 60 else 101 + (i - 60) * .02 for i in range(375)]
    df = pd.DataFrame(dict(open=px, high=[p + .1 for p in px], low=[p - .1 for p in px], close=px, volume=[1000] * 750), index=idx)
    trades, days = FB.simulate(df, "TEST", .05)
    for t in trades:
        assert t["day"] == "2026-12-22"
        assert pd.Timestamp(t["t"]) < pd.Timestamp("2026-12-22 15:15")
    m = FB.metrics(trades)
    assert m["status"] == "INSUFFICIENT DATA" and m["n"] == len(trades)
    full = FB.metrics([dict(r=1.0, pts=1, t1=False, t2=False, t3=False, sl_hit=False)] * 20 + [dict(r=-1.0, pts=-1, t1=False, t2=False, t3=False, sl_hit=True)] * 20)
    assert full["n"] == 40 and full["win_pct"] == 50 and full["pf"] == 1 and full["status"] == "OK" and full["max_losing_streak"] == 20


def test_paper_stats_premium_multiples():
    rows = [dict(status="CLOSED", entered=1, entry=100, peak=410, targets=[120, 130, 140], net=500, reason="T1", strategy="A · POC Bounce", symbol="NIFTY"),
            dict(status="CLOSED", entered=1, entry=100, peak=105, targets=[120, 130, 140], net=-300, reason="SL", strategy="A · POC Bounce", symbol="NIFTY")]
    s = FB.paper_stats(rows)["all"]
    assert s["x2"] == 50 and s["x4"] == 50 and s["t3"] == 50 and s["sl"] == 50 and s["status"] == "INSUFFICIENT DATA"


def test_oi_analyzer_with_fake_quotes():
    e, now = run(30)
    inst = {"opts": {"NIFTY": [[str(1000 + i), f"N{k}{t}", "2026-12-29", float(k), t, 75, "NFO"] for i, (k, t) in
                               enumerate((k, t) for k in range(25800, 26250, 50) for t in ("CE", "PE"))]}, "eq": {}}
    def quotes(d):
        out = {}
        for ex, toks in d.items():
            for tk in toks:
                if tk.startswith("9999"):
                    out[tk] = dict(ltp=26000)
                    continue
                i = int(tk) - 1000; k = 25800 + 50 * (i // 2); typ = "CE" if i % 2 == 0 else "PE"
                out[tk] = dict(ltp=max(5, (26000 - k if typ == "CE" else k - 26000) + 80), opnInterest=(300000 if (typ == "CE" and k == 26200) else 100000),
                               tradeVolume=5000, depth=dict(buy=[dict(price=50)], sell=[dict(price=50.5)]))
        return out
    e.quotes_fn, e.inst_fn = quotes, lambda: inst
    o = FO._analyze(e, "NIFTY", now, 8)
    assert o["ok"] and o["top_call"][0]["strike"] == 26200 and o["pcr"] is not None and o["chain"][0].get("iv") is not None
    e.quotes_fn = lambda d: {}
    assert FO._analyze(e, "NIFTY", now, 8)["ok"] is False


def test_post_routes_after_auth_and_no_order_calls():
    s = (Path(__file__).resolve().parent.parent / "server.py").read_text(encoding="utf8")
    p = s.split("def _do_POST(self):", 1)[1]
    assert p.index("if not self._auth_ok():") < p.index('startswith("/api/footdex/")')
    for f in ("footdex.py", "footdex_pro.py", "footdex_bt.py", "footdex_oi.py", "footdex_insight.py"):
        src = (Path(F.__file__).resolve().parent / f).read_text(encoding="utf8")
        assert "placeOrder" not in src and "place_order" not in src and "modifyOrder" not in src


def test_telegram_off_by_default(monkeypatch):
    sent = []
    monkeypatch.delenv("FOOTDEX_TELEGRAM", raising=False)
    import urllib.request
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: sent.append(1))
    FP.telegram_notify(dict(id="x", label="L"), "CONFIRMED")
    time.sleep(.1)
    assert sent == []


def test_futures_plan_targets_fixed_at_signal():
    e, now = run(80)
    P = e.live["fut_plan"]
    up = e.live["side"] == "CE"
    assert P and P["entry"] == e.live["break_level"] and len(P["targets"]) == 3
    px = [t["price"] for t in P["targets"]]
    assert (px == sorted(px)) if up else (px == sorted(px, reverse=True))
    assert all((t["price"] - P["entry"]) * (1 if up else -1) >= .99 * t["n"] * P["R"] * (1 if "projection" in t["src"] else 0) for t in P["targets"])
    assert (P["sl"] < P["entry"]) if up else (P["sl"] > P["entry"])


def test_angel_chart_uses_futures_token_and_merges_live():
    e, now = run(80)
    FP._CH.clear()
    c0 = FP.angel_chart(e, "NIFTY", "5", now)
    assert c0["ok"] and c0["source"].startswith("FOOTDEX live ticks")
    tape = e.tapes["NIFTY"]
    rows = [(pd.Timestamp(F.clock(t).replace(tzinfo=None)), b.o, b.h, b.l, b.c, b.total) for t, b, full in FP._bars(tape, 300, 60) if full]
    df = pd.DataFrame([r[1:] for r in rows], index=[r[0] for r in rows], columns=["open", "high", "low", "close", "volume"])
    calls = []
    e.candles = lambda ex, tk, iv, a, b: (calls.append((ex, tk, iv)), df)[1]
    FP._CH.clear()
    c = FP.angel_chart(e, "NIFTY", "5", now)
    assert calls[0] == ("NFO", "1001", "FIVE_MINUTE") and set(calls) <= {("NFO", "1001", "FIVE_MINUTE"), ("NFO", "1001", "ONE_DAY")} and c["source"].startswith("Angel One candles")
    assert c["candles"][-1][0] - 19800 == tape.current.start // 300 * 300 and c["marks"]
    e2 = F.Engine(now=0)
    assert FP.angel_chart(e2, "NIFTY", "5", now)["ok"] is False
