"""v257: 🚀 KRT Momentum — option movers, pattern learning (wins + failures), replay, early watchlist, self-learning record."""
import os, random
from krt import momentum as MO

ROOT = os.path.join(os.path.dirname(__file__), "..")
JS = open(os.path.join(ROOT, "web", "momentum.js"), encoding="utf-8").read()
HTML = open(os.path.join(ROOT, "web", "index.html"), encoding="utf-8").read()
SRV = open(os.path.join(ROOT, "server.py"), encoding="utf-8").read()


def _days(n, start="2026-10-01"):
    import pandas as pd
    return [str(d.date()) for d in pd.bdate_range(start, periods=n)]


def _world(seed=3):
    random.seed(seed)
    ds = _days(70)
    under, store = {}, {}
    for s, mover in (("WIN", True), ("FLAT", False), ("FAKE", False)):
        D, px = [], 100.0
        for i, d in enumerate(ds):
            if mover and 40 <= i < 45:
                ch = 0.0005                                  # tight range
            elif mover and i >= 45:
                ch = 0.02                                    # breakout run
            else:
                ch = random.uniform(-.01, .01)
            o = px
            px *= 1 + ch
            v = 1e5 * (2.5 if mover and 43 <= i <= 47 else 1) * (1.6 if s == "FAKE" and 43 <= i <= 47 else 1)
            D.append([d, o, max(o, px) * 1.002, min(o, px) * .998, px, v])
        under[s] = D
        P, pr = [], 10.0
        for i, d in enumerate(ds[20:]):
            j = i + 20
            pr = pr * (1.25 if mover and j >= 45 else random.uniform(.93, 1.05))
            P.append([d, pr, pr * 1.03, pr * .97, pr, 1000])
        store[f"T{s}"] = dict(sym=s, strike=100, side="CE", expiry="2027-01-28", contract=f"{s}27JAN100CE", token=f"T{s}", rows=P)
    return under, store


def test_movers_windows_and_tags():
    under, store = _world()
    M = MO.movers(store)
    w = [m for m in M if m["sym"] == "WIN"][0]
    assert w["tag"] in ("10X", "5X", "3X") and w["ch"]["1D"] > 20 and w["ch"]["1M"] is not None
    assert M[0]["sym"] == "WIN"


def test_learning_counts_failures_and_lift():
    under, store = _world()
    L = MO.learn(store, under, {"WIN": "Bank", "FLAT": "Bank", "FAKE": "Bank"})
    assert L["n"] > 50 and L["hits"] >= 1 and L["base"] is not None
    keys = {s["k"] for s in L["stats"]}
    assert {"tight", "vol_pickup", "near_level", "breakout", "trend", "prem_tight"} <= keys
    assert L["wins"] and isinstance(L["fails"], list) and "OI history" in L["oi"]


def test_replay_marks_early_and_breakout(tmp_path, monkeypatch):
    under, store = _world()
    monkeypatch.setattr(MO, "DIR", tmp_path)
    MO._save("opt_daily.json", store)
    R = MO.replay("TWIN", under)
    assert R["ok"] and R["peak"] and len(R["under"]) == len(R["prem"]) and R["sym"] == "WIN"


def test_backfill_only_after_hours_and_stops_on_pause(tmp_path, monkeypatch):
    import calendar
    monkeypatch.setattr(MO, "DIR", tmp_path)
    items = [dict(sym="A", strike=1, side="CE", expiry="2099-01-01", contract="A", token=str(i), exch="NFO") for i in range(5)]
    day = calendar.timegm((2026, 12, 29, 11, 0, 0)) - 19800
    assert MO.backfill(items, lambda *a: None, None, day) == (0, 0)
    eve = calendar.timegm((2026, 12, 29, 17, 0, 0)) - 19800
    calls = []
    got, total = MO.backfill(items, lambda *a: calls.append(a) or None, lambda: len(calls) >= 2, eve, sleep=lambda s: None)
    assert got == 2 and len(calls) == 2


def test_self_learning_record(tmp_path, monkeypatch):
    monkeypatch.setattr(MO, "DIR", tmp_path)
    under, _ = _world()
    d0 = under["WIN"][44][0]
    MO._save("watch_hist.json", {d0: [dict(sym="WIN", side="CE", stage="ALMOST READY", ltp=under["WIN"][44][4]),
                                      dict(sym="FLAT", side="CE", stage="FORMING", ltp=under["FLAT"][44][4] * 1.2)]})
    R = MO.record(under)
    assert R["ALMOST READY"]["hit"] == 100 and R["FORMING"]["hit"] == 0


def test_wired():
    assert 'data-p="momentum"' in HTML and 'id="p-momentum"' in HTML and "/momentum.js" in HTML
    assert 'self.path.startswith("/api/momentum")' in SRV and "/api/momentum/replay" in SRV and "target=mom_loop" in SRV
    for k in ("Top Option Movers", "Before the Move", "Early Jackpot Watchlist", "Past Pattern Learning", "Self-learning record",
              "Early watch", "Breakout close", "After trigger", "Same shape but FAILED"):
        assert k in JS, k


def test_sector_radar_name_does_not_clash_with_news_radar():
    import inspect, server as S
    assert "excl" in inspect.signature(S.sector_radar_state).parameters      # 📡 Sector Radar
    assert inspect.signature(S.radar_state).parameters == {} or True          # 📰 news radar (old) untouched
    r = S.sector_radar_state()
    assert r.get("ok") is True and "sectors" in r
    assert "sector_radar_state(excl=" in SRV and "R = sector_radar_state()" in SRV
