"""v172: 📏 price-action levels (Rejection / Trend decide / Support zones, breakout-retest-sweep events, A/B/C scoring, honest walk-forward)
on every chart · big moves: stock + commodity flows as option cards, persisted across restarts."""
import pathlib

import numpy as np
import pandas as pd

import server as S
from krt import pa_levels as P, bigvol as BV

ROOT = pathlib.Path(__file__).resolve().parents[1]
HTML = (ROOT / "web" / "index.html").read_text()
SRC = (ROOT / "server.py").read_text()


def _df(seed=1, days=8, drift=0.0):
    rng = np.random.default_rng(seed)
    idx = []
    for d in pd.bdate_range("2026-11-20", periods=days):
        idx += list(pd.date_range(d + pd.Timedelta(hours=9, minutes=15), d + pd.Timedelta(hours=15, minutes=25), freq="5min"))
    n = len(idx)
    c = 25800 * np.exp(np.cumsum(rng.normal(drift, 0.0012, n)))
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) * (1 + abs(rng.normal(0, .0006, n)))
    lo = np.minimum(o, c) * (1 - abs(rng.normal(0, .0006, n)))
    return pd.DataFrame({"open": o, "high": h, "low": lo, "close": c, "volume": rng.integers(1000, 5000, n).astype(float)}, index=pd.DatetimeIndex(idx))


def test_levels_ordered_and_labelled():
    a = P.analyze(_df(3))
    R = [x for x in a["lines"] if x["kind"] == "R"]
    Sx = [x for x in a["lines"] if x["kind"] == "S"]
    assert [x["label"] for x in R] == ["1st Rejection", "2nd Rejection", "3rd Rejection"][:len(R)]
    assert all(x["mid"] > a["px"] for x in R) and all(x["mid"] <= a["px"] for x in Sx)
    assert [x["mid"] for x in R] == sorted(x["mid"] for x in R) and [x["mid"] for x in Sx] == sorted((x["mid"] for x in Sx), reverse=True)
    assert all(x["lo"] <= x["mid"] <= x["hi"] for x in R + Sx)                       # zones, not single prices
    assert any(x["kind"] == "D" or "Trend decide" in x["label"] for x in a["lines"])


def test_events_breakout_retest_and_sweep():
    idx = pd.date_range("2026-12-02 09:15", periods=10, freq="15min")
    z = {"lo": 99.8, "hi": 100.2, "mid": 100.0}
    #             below   below  BO     retest hold   …
    o = [99.0, 99.3, 99.6, 100.5, 100.6, 100.4, 100.6, 100.8, 101, 101.2]
    c = [99.3, 99.6, 100.5, 100.6, 100.4, 100.6, 100.8, 101, 101.2, 101.3]
    h = [x + 0.1 for x in np.maximum(o, c)]
    lo = [x - 0.1 for x in np.minimum(o, c)]
    lo[4] = 100.1
    m15 = pd.DataFrame({"open": o, "high": h, "low": lo, "close": c}, index=idx)
    codes = [e[1] for e in P.events(z, m15, 0.4)]
    assert codes[:2] == ["BO", "RH"]
    # sweep: wick above, close back below
    o2 = [99.0] * 9
    c2 = [99.2] * 8 + [99.6]
    h2 = [99.5] * 8 + [100.6]
    m2 = pd.DataFrame({"open": o2, "high": h2, "low": [98.9] * 9, "close": c2}, index=idx[:9])
    assert [e[1] for e in P.events(z, m2, 0.4)] == ["SWH"]


def test_score_grades_and_no_room_is_c():
    a = P.analyze(_df(5))
    s = a["setup"]
    if s:
        assert s["grade"] in "ABC" and 0 <= s["score"] <= 12
        assert (s["sl"] < s["entry"] < s["t1"]) if s["side"] == "CE" else (s["sl"] > s["entry"] > s["t1"])
        if s["rr"] < 1:
            assert s["grade"] == "C"


def test_walk_forward_has_no_edge_on_random_walk():
    """no look-ahead: on pure random walks A/B setups average ≈ 0 R (the real-data number is what the user sees)."""
    rs = []
    for sd in range(10, 22):
        rs += [x["r"] for x in P.backtest(_df(sd))["rows_all"]]
    assert len(rs) > 100 and abs(np.mean(rs)) < 0.15


def test_server_wiring_and_ui():
    assert 'out["pa"] = pa_for(sym, d5)' in SRC and 'out["pa"] = pa_for(sym, u5)' in SRC and "def pa_summary" in SRC
    assert '"pa": _pa(df)' in (ROOT / "krt" / "chartroom.py").read_text()
    assert "function paPanel" in HTML and "function paL" in HTML and "function paMap" in HTML and '["pa","📏 PA LEVELS"]' in HTML
    assert "paPanel(R.pa)" in HTML and "pa:paL(ch.pa)" in HTML and "paPanel(D.pa" in HTML


def test_pa_for_records_and_summary(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "PA_FILE", tmp_path / "pa.json")
    S.PAC.update(bt={}, store=None)
    a = S.pa_for("TEST", _df(7))
    assert a and "bt" in a and "bt_all" in a and (tmp_path / "pa.json").exists()
    assert "rows_all" not in a["bt"]


def test_big_flows_and_persist(tmp_path, monkeypatch):
    td = str(S.now_ist().date())
    BV.FEED.clear()
    BV.FEED["x"] = {"symbol": "TATASTEEL", "exch": "NSE", "time": f"{td} 10:15", "date": td, "side": "BUY", "mult": 6.2, "price": 150.0,
                    "high": 151.0, "low": 149.0, "now": 150.5, "backfill": False}
    BV.FEED["y"] = {"symbol": "CRUDEOIL", "exch": "MCX", "time": f"{td} 19:30", "date": td, "side": "SELL", "mult": 4.0, "price": 8150.0,
                    "high": 8170.0, "low": 8140.0, "now": 8145.0, "backfill": False}
    fl = S.big_flows(td)
    assert {r["symbol"] for r in fl} == {"TATASTEEL", "CRUDEOIL"} and all(r["k"].startswith("FLOW|") for r in fl)
    monkeypatch.setattr(S, "BM_FILE", tmp_path / "bm.json")
    S.BMP.update(loaded=True, sig=None)
    S._bm_persist()
    assert (tmp_path / "bm.json").exists()
    BV.FEED.clear()
    S.BMP.update(loaded=False, sig=None)
    S._bm_persist()
    assert len(BV.FEED) == 2
    BV.FEED.clear()


def test_big_moves_ui_sections():
    assert "📈 Stock options" in HTML and "b.flow?" in HTML and "(b.crash||b.flow)&&!b.mcx&&!b.index" in HTML
    assert "no MCX big move right now" in HTML and 'MCXBM_CFG = {"m10": 0.35, "vol": 1.5}' in SRC


def test_version():
    assert 'APP_VERSION = "v172"' in SRC and 'const APPV="v172"' in HTML
