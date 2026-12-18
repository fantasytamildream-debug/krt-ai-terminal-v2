"""v203 🔱 TRIDENT V2 · 10 strategies — every detector fires on a chart built for it, and the server records / guards calls."""
import json
import numpy as np
import pandas as pd
from krt import ten as TN


def _idx(n):
    out, d = [], pd.Timestamp("2026-12-14 09:15")
    while len(out) < n:
        out += [d + pd.Timedelta(minutes=5 * k) for k in range(75)]
        d += pd.Timedelta(days=1)
    return pd.DatetimeIndex(out[:n])


def mk(rows):
    return pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"], index=_idx(len(rows)))


def flat(n, base, amp=0.3, v=1000, seed=0):
    rng = np.random.default_rng(seed)
    out, c = [], base
    for i in range(n):
        o = c
        c = base + amp * np.sin(i / 3) + rng.normal(0, 0.05)
        out.append((o, max(o, c) + 0.1, min(o, c) - 0.1, c, v))
    return out


def run(fn, sym, d, reg="BREAKOUT", **kw):
    return fn(d, TN.context(sym, d, reg, **kw))


def test_s01_sweep():
    d = mk(flat(150, 101, 0.3) + flat(20, 101.3, 0.15, seed=2) + [(101.0, 101.9, 100.0, 101.85, 2200)])
    p = run(TN.s01, "NIFTY", d, "SIDEWAYS")
    assert p and p["side"] == "CE" and p["stop"] == 100.0 and p["rr"] == [2, 3, 4]
    assert p["targets"][0] == round(101.85 + 2 * 1.85, 2)


def test_s02_retest():
    r = flat(160, 100.5, 0.25) + [(100.6, 100.8, 100.4, 100.7, 1000)] * 3
    r += [(100.8, 102.0, 100.75, 101.95, 2600), (101.95, 102.0, 100.9, 101.4, 1100), (101.4, 101.9, 101.3, 101.85, 1300)]
    p = run(TN.s02, "TCS", mk(r))
    assert p and p["side"] == "CE" and p["stop"] == 100.9 and p["rr"] == [2, 3, 5]
    r[-4] = (100.8, 102.0, 100.75, 101.95, 1200)      # breakout without 2× volume → no call
    assert run(TN.s02, "TCS", mk(r)) is None


def test_s04_squeeze():
    p = run(TN.s04, "TCS", mk(flat(110, 100, 0.6, seed=3) + flat(60, 100, 0.05, seed=4) + [(100.05, 101.2, 100.0, 101.15, 3000)]))
    assert p and p["side"] == "CE" and p["rr"] == [2, 4, 6]


def test_s07_order_block():
    r = flat(160, 100, 0.15) + [(100.2, 100.25, 99.8, 99.85, 1000)]
    r += [(99.9, 100.6, 99.85, 100.55, 1500), (100.55, 101.4, 100.5, 101.35, 1800), (101.4, 101.9, 101.0, 101.85, 1500),
          (101.85, 102.0, 101.6, 101.7, 1000), (101.7, 101.8, 101.2, 101.3, 1000), (101.3, 101.4, 100.6, 100.7, 1000), (100.3, 100.7, 100.1, 100.65, 1000)]
    p = run(TN.s07, "TCS", mk(r), "REVERSAL")
    assert p and p["side"] == "CE" and abs(p["stop"] - 99.8) < 0.3


def test_s05_needs_chain():
    r = flat(160, 100, 0.2) + [(100.2, 101.3, 100.1, 101.2, 2000)]
    d = mk(r)
    assert run(TN.s05, "NIFTY", d) is None            # no OI → blocked
    ch = [{"strike": 100.0, "CE": {"chg": -50000}, "PE": {"chg": 80000}}, {"strike": 101.0, "CE": {"chg": -10000}, "PE": {"chg": 20000}}]
    p = run(TN.s05, "NIFTY", d, ix={"chain": ch, "spot": 101.2, "resistance": 100.9, "support": 99.5})
    assert p and p["side"] == "CE"


def test_s09_blocked_and_scan_safety():
    d = mk(flat(200, 100, 0.4))
    assert TN.s09(d, TN.context("GOLD", d, "BREAKOUT")) is None
    for reg in TN.REGIME:
        for sym in ("NIFTY", "TCS", "GOLD"):
            s, notes = TN.scan(sym, d, reg, bench_r30=0.0, sector_pct=0.3)
            assert all(0 <= p["score"] <= 100 for p in s)
            json.dumps(s)


def test_regime_selects_strategies():
    assert TN.REGIME["SIDEWAYS"] == ("S01", "S10") and "S04" in TN.REGIME["BREAKOUT"] and TN.REGIME["HIGH VOLATILITY"] == ()


def test_server_record_and_guard(monkeypatch):
    import server as S
    from krt.calls import STORE
    store = {}
    monkeypatch.setattr(STORE, "load", lambda: store)
    monkeypatch.setattr(S, "_track_prem", lambda *a, **k: False)
    d = mk(flat(150, 101, 0.3) + flat(20, 101.3, 0.15, seed=2) + [(101.0, 101.9, 100.0, 101.85, 2200)])
    t = pd.Timestamp("2026-12-16 10:40", tz="Asia/Kolkata")
    d.index = d.index + (pd.Timestamp("2026-12-16 10:35") - d.index[-1])
    monkeypatch.setattr(S, "now_ist", lambda: t)
    S.WT["frames"] = {"NIFTY": (__import__("time").time(), d)}
    S.TEN.update(day=None, list=[], seen={}, t=0, busy=False)
    monkeypatch.setattr(TN, "scan", lambda sym, df, reg, **kw: ([TN._plan("S01", "CE", 101.85, 100.0, "x", [["a", True]]) | {"score": 92, "score_rows": [["Option liquidity", 0, 5, ""]], "regime": reg, "market": "INDEX"}], []))
    monkeypatch.setattr(S, "pat_option_plan", lambda *a, **k: {"ok": True, "expiry": "2026-12-23", "sel": {"ltp": 100.0, "delta": 0.5, "lot": 25, "strike": 101, "token": "9", "spread": 0.5}})
    S.ten_tick(force=True)
    L = store["ten"]
    assert len(L) == 1 and L[0]["take"] and L[0]["sl"] == round(100 - 0.5 * 1.85, 2) and L[0]["targets"][0] == round(100 + 0.5 * 3.7, 2)
    assert L[0]["score"] == 97 and L[0]["band"].endswith("JACKPOT")
    S.TEN.update(t=0, seen={})
    S.ten_tick(force=True)                             # same symbol + strategy + side → no duplicate
    assert len(store["ten"]) == 1
    L[0]["status"] = "OPEN"
    assert S._ten_guard(L, "11:00") == "ஏற்கனவே 1 trade open"
    L[0].update(status="SL HIT", closed="10:50", pnl=-2300)
    assert "cooldown" in S._ten_guard(L, "11:00")
    v = S.ten_view()
    assert v["calls"] and v["stats"]["S01"]["n"] == 1 and v["take"]["n"] == 1


def test_frontend():
    h = open("web/index.html").read()
    assert "TRIDENT AI V2 — 10 STRATEGIES" in h and "AGTEN" in h and "✅ TAKE மட்டும்" in h
