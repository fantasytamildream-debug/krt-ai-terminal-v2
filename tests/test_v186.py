"""v186: Historical Intelligence V3 · Rising setups · News intelligence · index pattern room."""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from krt import histintel as HI  # noqa: E402
import server as S  # noqa: E402

HTML = (ROOT / "web" / "index.html").read_text()
SRC = (ROOT / "server.py").read_text()


def _range_df(n=600, lo=100.0, hi=110.0, seed=1):
    """price oscillating between a support (~100) and a resistance (~110) → many separate visits of both zones."""
    rng = np.random.default_rng(seed)
    t = np.arange(n)
    c = (lo + hi) / 2 + (hi - lo) / 2 * np.sin(t / 9.0) + rng.normal(0, 0.4, n)
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) + rng.uniform(0.1, 0.8, n)
    l = np.minimum(o, c) - rng.uniform(0.1, 0.8, n)
    v = rng.uniform(1e5, 2e5, n)
    return pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": v}, index=pd.bdate_range("2023-01-02", periods=n))


def test_zones_count_visits_once_and_bounce():
    d = _range_df()
    a = float(HI._atr(d).iloc[-1])
    Z = [HI.zone_stats(d, z, a, float(d["close"].iloc[-1])) for z in HI.zones(d, a)]
    sup = max((z for z in Z if z["mid"] < 102), key=lambda z: z["touch"])
    assert sup["touch"] >= 8 and sup["bounce"] >= 5
    assert sup["touch"] < 600 / 5                     # same visit's candles are not re-counted
    assert sup["bounce"] + sup["brk"] <= sup["sup_n"] + sup["res_n"]


def test_target_prob_counts_are_consistent():
    d = _range_df()
    a = float(HI._atr(d).iloc[-1])
    z = min(HI.zones(d, a), key=lambda z: abs(z["mid"] - 100.5))
    tp = HI.target_prob(d, z, "CE", [z["hi"] * 1.03, z["hi"] * 1.06], z["lo"] - 0.25 * a)
    for r in tp["rows"]:
        assert r["hit"] + r["fail"] + r["unres"] == r["n"] == tp["events"]
        assert r["rate"] is None or 0 <= r["rate"] <= 100
    assert tp["rows"][0]["hit"] >= tp["rows"][1]["hit"]      # nearer target is hit at least as often


def test_analyse_card_has_ten_tamil_answers_and_no_fake_numbers():
    d = _range_df()
    o = HI.analyse("TEST", d)
    assert o and len(o["tamil"]) == 10
    assert o["decision"] in ("CE", "PE", "WAIT") and 0 <= o["score"] <= 100
    assert o["class"] in ("ELITE SETUP", "STRONG SETUP", "WATCHLIST", "AVOID")
    assert o["plan"]["targets"] and len(o["plan"]["targets"]) == 3
    p = [x for x in o["periods"] if x["name"] == "5 வருடம்"][0]
    assert p["ok"] is False                                  # 600 days < 5 years → shown as missing, never invented
    if o["decision"] != "WAIT":
        assert o["score"] >= 70


def test_low_sample_flag():
    d = _range_df(n=160)
    o = HI.analyse("T2", d)
    assert o
    for z in o["supports"] + o["resistances"]:
        assert z["low_sample"] == (z["touch"] < HI.LOW_N)


def test_hist_card_endpoint_offline(monkeypatch):
    d = _range_df()
    monkeypatch.setattr(S, "hist_daily", lambda s: (d, "test"))
    monkeypatch.setattr(S, "_live_px", lambda s: (None, {}))
    S.HIX["card"].clear()
    r = S.hist_card("TEST")
    assert r["ok"] and r["candles"] and r["src"] == "test"
    assert S._json(r)


def test_wiring():
    assert 'APP_VERSION = "v186"' in SRC and "hist_loop" in SRC and '"/api/hist' in SRC and '"rise": HIX["rise"]' in SRC
    for f in ("function hCardHTML", "function histMini", "function riseBlock", "function idxRoomHTML", "function newsIntelHTML",
              "Conditional Projection", "LOW SAMPLE SIZE — PROBABILITY UNRELIABLE", "NO TRADE — WAIT FOR BEST SETUP", "histLines(sym)"):
        assert f in HTML, f
