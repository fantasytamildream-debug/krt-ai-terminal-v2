"""v191: Master decision engine · Darvas box · compression · similar-setups EV · signal decay · one decision on every chart."""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from krt import master as M, histintel as HI, ai as AI  # noqa: E402
from test_v186 import _range_df  # noqa: E402

HTML = (ROOT / "web" / "index.html").read_text()
SRC = (ROOT / "server.py").read_text()


def _box_df(breakout=False):
    n = 200
    rng = np.random.default_rng(3)
    c = np.r_[np.linspace(80, 100, n - 20), 100 + rng.uniform(-1, 1, 20)]
    v = np.full(n, 1e5)
    if breakout:
        c[-1] = 104.5
        v[-1] = 3e5
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) + 0.4, "low": np.minimum(o, c) - 0.4, "close": c, "volume": v},
                        index=pd.bdate_range("2026-01-01", periods=n))


def test_darvas_box_and_breakout():
    b = M.darvas(_box_df())
    assert b and b["bars"] >= 10 and b["hi"] > b["lo"] and b["status"] in ("CONSOLIDATION ACTIVE", "BREAKOUT APPROACHING", "BREAKDOWN APPROACHING", "BOX FORMING")
    b2 = M.darvas(_box_df(True))
    assert b2["status"] in ("CONFIRMED BREAKOUT", "TREND CONTINUATION (extended)")


def test_similar_setups_no_lookahead_and_insufficient():
    d = _range_df(n=900)
    s = M.similar(d, "CE")
    assert s["ok"] and s["n"] >= 15 and 0 <= s["win"] <= 100
    last_allowed = d.index[-(s["horizon"] + 1)]
    assert all(pd.Timestamp(x) <= last_allowed for x in s["dates"])          # every sample's outcome was already known
    assert M.similar(d.iloc[:200], "CE")["ok"] is False                       # < 1 year → INSUFFICIENT


def test_decide_one_decision_and_hard_filter():
    d = _range_df(n=900)
    c = HI.analyse("T", d)
    c["_daily"] = d
    r = M.decide(c, None, d)
    assert r["intraday"]["decision"] in M.DECISIONS and r["swing"]["decision"] in M.DECISIONS
    assert 0 <= r["quality"]["score"] <= 100 and r["quality"]["class"]
    assert r["intraday"]["decision"] == "DATA INSUFFICIENT"                    # no 5-min candles → no intraday call
    assert r["tamil"]


def test_rvol_and_regime():
    assert M.rvol_class(0.5) == "Low Activity" and M.rvol_class(3.5) == "Exceptional Activity" and M.rvol_class(None) == "INSUFFICIENT DATA"
    assert M.regime(_range_df(n=400))["name"]


def test_decay_states():
    calls = [{"source": "X", "date": f"2026-11-{i + 1:02d}", "time": "10:00", "status": "T3 DONE", "pnl_lot": 2000} for i in range(15)] + \
            [{"source": "X", "date": f"2026-12-{i + 1:02d}", "time": "10:00", "status": "SL HIT", "pnl_lot": -1500} for i in range(10)]
    by = {"X": calls}
    D = AI.decay(by)
    assert D and D[0]["status"] == "WEAKENING"


def test_wiring():
    assert 'APP_VERSION = "v191"' in SRC and "_MA.decide(" in SRC
    for f in ("function masterBanner", "function hMasterPanel", "function masterLabel", "function decayHTML", "EXPIRED — இப்போ recommendation இல்லை",
              "show:keep?prev.show:false", "NO UNUSUAL ACTIVITY", "N/A — volume data இல்லை"):
        assert f in HTML, f
    assert 'data-p="v3">' not in HTML and 'data-p="jp">' not in HTML
