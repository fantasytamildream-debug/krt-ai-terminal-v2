"""v167: 📚 200-strategy library — rules run, strict LIVE test (luck can't pass), self-correction, learned mistakes, server wiring."""
import pathlib

import numpy as np
import pandas as pd

from krt import lib200 as L, worldtop as W

ROOT = pathlib.Path(__file__).resolve().parents[1]
HTML = (ROOT / "web" / "index.html").read_text()


def _mk(n_days, seed, drift=0.0):
    rng = np.random.default_rng(seed)
    idx, t = [], pd.Timestamp("2026-09-01 09:15")
    while len(idx) < 75 * n_days:
        if t.weekday() < 5 and "09:15" <= t.strftime("%H:%M") <= "15:25":
            idx.append(t)
        t += pd.Timedelta(minutes=5)
    c = 20000 * np.exp(np.cumsum(rng.normal(drift, 0.0012, len(idx))))
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.0006, len(c))))
    lo = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.0006, len(c))))
    return pd.DataFrame({"open": o, "high": h, "low": lo, "close": c, "volume": rng.integers(1000, 5000, len(c)).astype(float)},
                        index=pd.DatetimeIndex(idx))


def test_library_size_and_keys():
    assert len(L.RULES) >= 80 and len({n for n, *_ in L.RULES}) == len(L.RULES)
    assert all(1 <= n <= 200 for n, *_ in L.RULES)
    covered = {n for n, *_ in L.RULES} | set(L.ELSEWHERE)
    assert len(covered) >= 100                     # 86 coded + 19 already elsewhere; the rest listed with a reason
    assert L.NOT_POSSIBLE and all(len(x) == 2 for x in L.NOT_POSSIBLE)


def test_every_rule_runs_and_signals_are_valid():
    X = W.context(_mk(10, 3))
    sig = L.evaluate(X)
    for k, s in sig.items():
        assert k in L.BYKEY and s["side"] in ("CE", "PE") and s["why"]
        assert (s["side"] == "CE" and s["inv"] < X["px"]) or (s["side"] == "PE" and s["inv"] > X["px"])


def test_backtest_runs_small():
    bt = L.backtest({"A": _mk(12, 5)}, step_min=30)
    assert set(bt) == set(L.BYKEY)
    assert sum(len(v) for v in bt.values()) > 20
    t = next(t for v in bt.values() for t in v)
    assert {"d", "r", "side", "hm", "tags"} <= set(t)


def test_luck_cannot_pass():
    rng = np.random.default_rng(0)
    # 86 coin-flip rules: win 2R or lose 1R at 34 % (≈ break-even before costs) — none may become LIVE
    bt = {k: [{"r": 2.0 if rng.random() < 0.34 else -1.0, "tags": []} for _ in range(60)] for k in L.BYKEY}
    cl = L.classify(bt)
    assert sum(1 for v in cl.values() if v["status"] == "LIVE") == 0
    good = {"s1": [{"r": 2.0 if i % 2 else -1.0, "tags": []} for i in range(120)]}    # 50 % at 2:1 = a real edge (t ≈ 2.6)
    assert L.classify(good)["s1"]["status"] == "LIVE"


def test_self_correction_and_learned_mistakes():
    bt = {"s1": {"status": "LIVE", "why": "passed", "all": {"trades": 50}}, "s2": {"status": "TESTING", "why": "few", "all": {"trades": 5}}}
    live = {"s1": [{"r": -1.0}] * 12, "s2": [{"r": 2.0}] * 10 + [{"r": -1.0}] * 6}
    S = L.update_status(bt, live)
    assert S["s1"]["status"] == "TESTING" and "demoted" in S["s1"]["why"]
    assert S["s2"]["status"] == "LIVE" and "promoted" in S["s2"]["why"]
    tr = {"s6": [{"r": -1.0, "tags": ["late"]}] * 5 + [{"r": 2.0, "tags": []}] * 5}
    lr = L.learn_from(tr)
    assert "late" in lr["s6"] and lr["s6"]["late"]["win"] == 0
    L.STATE["learn"] = lr
    assert L.vetoed("s6", ["late", "low_vol"]) == ["late"] and L.vetoed("s6", []) == []
    L.STATE["learn"] = {}


def test_server_and_ui_wiring():
    src = (ROOT / "server.py").read_text()
    assert "def lib_scan" in src and "def lib_bt_run" in src and '"lib": lib_state()' in src and "lib_bt_run({k: v" in src
    assert "function libHTML" in HTML and "${libHTML(E.lib)}" in HTML and "function libVoice" in HTML
    import server as S
    st = S.lib_state()
    assert st["n_rules"] == len(L.RULES) and len(st["rules"]) == len(L.RULES)
