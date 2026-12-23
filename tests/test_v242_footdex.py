"""v242 FOOTDEX inside KRT: decode, estimated flow, stock futures, reconnect, Rising-NOW row, auth order."""
import datetime as dt, random, struct, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from krt import footdex as F

T0 = dt.datetime(2026, 12, 23, 9, 16, tzinfo=F.IST).timestamp()
FUT = F.Contract("NIFTY", "NFO", "1001", "NIFTY26JANFUT", "2026-12-29")
CE = F.Contract("NIFTY", "NFO", "2001", "NIFTY26DEC26000CE", "2026-12-29", "CE", 26000, 75, .05, 75)
PE = F.Contract("NIFTY", "NFO", "2002", "NIFTY26DEC26000PE", "2026-12-29", "PE", 26000, 75, .05, 75)


def packet(token="1001", ltp=2600000, bid=2599950, ask=2600050):
    b = bytearray(379); b[0] = 3; b[1] = 2
    b[2:2+len(token)] = token.encode()
    struct.pack_into("<6q", b, 27, 9, int(T0*1000), ltp, 75, ltp, 123450)
    struct.pack_into("<q", b, 123, int(T0))
    struct.pack_into("<HqqH", b, 147, 1, 750, bid, 3)     # flag 1 = buy side (SDK swaps the names)
    struct.pack_into("<HqqH", b, 247, 0, 600, ask, 2)     # flag 0 = sell side
    return bytes(b)


def test_decode_matches_sdk_layout():
    key, q = F.decode(packet())
    assert key == (2, "1001") and q.ltp == 26000.0 and q.bid == 25999.5 and q.ask == 26000.5
    assert q.bsize == 750 and q.asize == 600 and q.volume == 123450 and q.book()


def simulate(flow, seed=4, sign=1, mins=125):
    random.seed(seed)
    e = F.Engine(cfg=F.Settings(flow=flow), now=0)
    bid, vol, seq, seen = 26000.0, 0, 0, []
    for i in range(int(mins*60)):
        t = T0+i; m = i/60
        buy = random.random() < .5+(.32*sign if m >= 75 else 0)
        ltp = bid+.5 if buy else bid
        step = random.choice([.5, 1, 1.5]) if random.random() < .35 else 0
        bid = round(bid+(step if buy else -step), 2)
        vol += sum(random.randint(1, 4)*75 for _ in range(random.randint(3, 12)))*(2 if m >= 75 else 1); seq += 1
        e.process(FUT, F.Quote(t, ltp, bid, bid+.5, 750, 750, vol, 75, seq, t), t+.2)
        for c, sg in ((CE, 1), (PE, -1)):
            o = round(max(5, 120+sg*.5*(bid-26000)), 1)
            e.process(c, F.Quote(t, o, round(o-.1, 2), round(o+.1, 2), 1500, 1500, vol//3, 75, seq, t), t+.2)
        if e.live and (not seen or seen[-1]["id"] != e.live["id"]):
            seen.append(dict(e.live))
    return e, seen


def test_strict_flow_never_reaches_coverage_but_estimate_does():
    e, s = simulate("strict", mins=80)
    assert not s and max(b.coverage for b in list(e.tapes["NIFTY"].minutes)[-5:]) < .2
    e, s = simulate("estimate", mins=80)
    assert min(b.coverage for b in list(e.tapes["NIFTY"].minutes)[-5:]) > .9


def test_estimate_flow_full_cycle_signal_entry_exit():
    e, s = simulate("estimate", seed=4)
    assert s and s[0]["side"] == "CE" and s[0]["quality"] == "ESTIMATED"
    closed = [r for r in e.history if r["status"] == "CLOSED"]
    assert closed and closed[0]["reason"] in ("T1", "SL", "STRUCTURE", "SESSION") and closed[0]["risk"] <= 2500


def test_reconnect_keeps_profile():
    e, _ = simulate("estimate", mins=30)
    tape = e.tapes["NIFTY"]; n = len(tape.minutes)
    e.disconnect(T0+30*60)
    q = F.Quote(T0+30*60+5, 26001, 26000.5, 26001.5, 750, 750, 10**9, 75, 10**6, T0+30*60+5)
    assert e.process(FUT, q, q.t+.2)
    assert e.tapes["NIFTY"] is tape and len(tape.minutes) == n and tape.current.bad


def test_universe_uses_stock_futures():
    inst = {"fut": {}, "sfut": {"SBIN": ["5001", "SBIN26JANFUT", "2026-12-29", "NFO"]},
            "opts": {"SBIN": [["6001", "SBIN26DEC800CE", "2026-12-29", 800.0, "CE", 750, "NFO"]]}}
    fut, ch = F.universe(inst, ["SBIN"], "2026-12-23", {})
    assert list(fut.values())[0].contract == "SBIN26JANFUT" and ch["SBIN"][0].lot == 750


def test_krt_row_shape_and_price_hook():
    e, s = simulate("estimate", seed=4, mins=78)
    got = []
    e.hook = lambda ex, tk, p: got.append((ex, tk, p))
    e.process(FUT, F.Quote(T0+78*60+1, 26050, 26049.5, 26050.5, 750, 750, 10**9, 75, 10**7, T0+78*60+1), T0+78*60+1.2)
    assert got and got[-1][:2] == ("NFO", "1001")
    old = F._ENGINE
    try:
        F._ENGINE = e
        e.live = dict(status="CONFIRMED", quote_t=T0+78*60+1, symbol="NIFTY", id="x", created=T0+78*60, score=85,
                      side="CE", trigger=121.0, ltp=120.9, sl=110.0, targets=[140, 150, 160], lot=75, expiry="2026-12-29",
                      contract="NIFTY26DEC26000CE", token="2001", exchange="NFO", segment="Index", setup="Value breakout",
                      tests={"stack": True, "delta": True, "profile": True, "reversal": False, "price": True, "alignment": True}, risk=900)
        r = F.krt_rows(T0+78*60+2)[0]
        assert r["q"] == 8.5 and r["tier"] == "STRONG" and r["exch"] == "NFO" and r["src"].startswith("🦶 FOOTDEX")
        assert all(len(p) == 4 for p in r["parts"]) and r["watch"] is True
        assert F.krt_rows(T0+78*60+60) == []          # stale → no card
    finally:
        F._ENGINE = old


def test_env_flow_and_route_after_auth():
    import os
    os.environ["FOOTDEX_FLOW"] = "strict"
    try:
        assert F.Settings.env().flow == "strict"
    finally:
        del os.environ["FOOTDEX_FLOW"]
    s = (Path(__file__).resolve().parent.parent/"server.py").read_text(encoding="utf8")
    g = s.split("def _do_GET(self):", 1)[1]
    assert g.index("if not self._auth_ok():") < g.index('startswith("/api/footdex")')
    assert "def install(" not in (Path(F.__file__)).read_text(encoding="utf8")


def test_mcx_future_window_100_days(tmp_path, monkeypatch):
    """v244: SILVER's next future (Mar) is ~72 days away in late Dec → it was dropped (> 70) → 'No matching contract · SILVER'."""
    import json, datetime as dt
    from krt import instruments as I
    today = I.ist_today()
    fx = (today + dt.timedelta(days=72)).strftime("%d%b%Y").upper()
    ox = (today + dt.timedelta(days=40)).strftime("%d%b%Y").upper()
    rows = [{"exch_seg": "MCX", "symbol": "SILVER27MARFUT", "instrumenttype": "FUTCOM", "name": "SILVER", "expiry": fx, "token": "9"},
            {"exch_seg": "MCX", "symbol": "SILVER27FEB88000CE", "instrumenttype": "OPTFUT", "name": "SILVER", "expiry": ox,
             "token": "10", "strike": "8800000", "lotsize": "30"},
            {"exch_seg": "MCX", "symbol": "SILVER27JUNFUT", "instrumenttype": "FUTCOM", "name": "SILVER",
             "expiry": (today + dt.timedelta(days=160)).strftime("%d%b%Y").upper(), "token": "11"}]
    class R:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def raise_for_status(self): pass
        def iter_content(self, n): yield json.dumps(rows).encode()
    monkeypatch.setattr(I.requests, "get", lambda *a, **k: R())
    d = I._build(tmp_path)
    assert d["mcx_fut"]["SILVER"][0] == "9" and d["mcx_opt"]["SILVER"][0][0] == "10"
