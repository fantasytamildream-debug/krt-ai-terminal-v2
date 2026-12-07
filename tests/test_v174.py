"""v174: 📐 daily chart patterns for F&O stocks — Cup & Handle · Range box breakout + retest · trend resistance · option · base rate."""
import pathlib

import numpy as np
import pandas as pd

import server as S
from krt import chartpat as P

ROOT = pathlib.Path(__file__).resolve().parents[1]
HTML = (ROOT / "web" / "index.html").read_text()
SRC = (ROOT / "server.py").read_text()


def _mk(path, seed=0):
    rng = np.random.default_rng(seed)
    c = np.array(path) * (1 + rng.normal(0, 0.004, len(path)))
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.006, "low": np.minimum(o, c) * 0.994, "close": c,
                         "volume": rng.integers(100000, 200000, len(c)).astype(float)}, index=pd.bdate_range("2025-06-02", periods=len(c)))


def _cup(extra):
    up = list(np.linspace(800, 1100, 120))
    cup = [1100 - 250 * np.sin(np.pi * i / 80) for i in range(81)]
    handle = list(np.linspace(1100, 1060, 8)) + list(np.linspace(1060, 1095, 6))
    return _mk(up + cup + handle + extra, 1)


def test_cup_and_handle_forming_then_breakout():
    f = P.analyze(_cup([1090]), "X")
    cup = [p for p in f["all"] if p["kind"] == "cup"][0]
    assert cup["status"] == "FORMING" and 15 <= cup["depth"] <= 30 and cup["plan"]["stop"] < cup["level"] < cup["plan"]["target"]
    b = P.analyze(_cup([1105, 1112]), "X")
    cup = [p for p in b["all"] if p["kind"] == "cup"][0]
    assert cup["status"] == "BREAKOUT" and cup["dist"] > 0 and cup["plan"]["rr"] > 1
    assert any("continuation" in c for c in cup["chips"])


def test_range_box_breakout_and_retest():
    box = list(np.linspace(150, 190, 60)) + [180 + 20 * np.sin(i / 6) for i in range(150)] + [205, 208, 204, 201.5, 206, 210]
    a = P.analyze(_mk(box, 2), "Y")
    bx = [p for p in a["all"] if p["kind"] == "box"]
    assert bx and bx[0]["breakout_i"] is not None and bx[0]["touch_top"] >= 2 and bx[0]["touch_bot"] >= 2
    assert bx[0]["plan"]["target"] > bx[0]["level"]


def test_no_lookahead_random_walk_base_rate():
    dfs = {f"S{i}": _mk(list(1000 * np.exp(np.cumsum(np.random.default_rng(i).normal(0.0, 0.018, 360)))), i) for i in range(25)}
    bt = P.backtest(dfs)
    bx = bt.get("Range box (base)") or bt.get("box")          # v178: base rates are keyed by pattern name
    assert bx["n"] > 20 and abs(bx["avg_r"]) < 0.35


def test_json_safe_and_daily_window():
    import json
    a = P.analyze(_cup([1105, 1112]), "X")
    json.dumps(a)
    assert len(a["daily"]) == min(260, len(_cup([1105, 1112])))


def test_server_and_ui():
    assert "def chartpat_run" in SRC and '"/api/patterns"' in SRC and 'out["pat"] = _CP.analyze' in SRC and "chartpat_run(t)" in SRC
    assert {"list", "bt", "rule"} <= set(S.patterns_state())
    assert 'data-p="pat"' in HTML and 'id="p-pat"' in HTML and "function patCard" in HTML and "function patDaily" in HTML
    assert "Reward : risk" in HTML and "Trend resistance" in HTML and "retest held" in HTML and "patCard(R.pat" in HTML


def test_version():
    assert 'APP_VERSION = "v17' in SRC
