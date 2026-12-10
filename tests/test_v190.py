"""v190: 🆕 PPPP scanner (Chartink pppp-587) in Goki Mannan radar · top box / Trade view follow the chart timeframe."""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from krt import goki as G  # noqa: E402

HTML = (ROOT / "web" / "index.html").read_text()
SRC = (ROOT / "server.py").read_text()


def _setup(breakout=True):
    session = pd.Timestamp("2026-12-10")
    dd = pd.DataFrame({"open": np.linspace(100, 160, 80), "high": np.linspace(101, 161, 80), "low": np.linspace(99, 159, 80),
                       "close": np.linspace(100, 160, 80), "volume": 3e5}, index=pd.bdate_range(end=session, periods=80))
    dd.iloc[-1, dd.columns.get_loc("close")] = 160 * 1.012                     # today +1.2 %
    idx = pd.date_range(session - pd.Timedelta(days=1) + pd.Timedelta(hours=9, minutes=15), periods=75, freq="5min").append(
        pd.date_range(session + pd.Timedelta(hours=9, minutes=15), periods=30, freq="5min"))
    c = np.r_[np.linspace(150, 158, 75), np.linspace(158, 161.5, 30)] + np.sin(np.arange(105) * 0.9) * 0.7
    o = c - 0.1
    h = c + 0.15
    v = np.full(105, 1000.0)
    if breakout:
        c[-1], o[-1], h[-1], v[-1] = c[-2] + 1.0, c[-2], c[-2] + 1.1, 5000
    df5 = pd.DataFrame({"open": o, "high": h, "low": np.minimum(o, c) - 0.2, "close": c, "volume": v}, index=idx)
    return df5, session, idx[-1] + pd.Timedelta(minutes=5), dd


def test_pppp_full_match_on_a_clean_breakout():
    df5, session, now, dd = _setup()
    rules, info = G.pppp_rules(df5, session, now, dd)
    assert len(rules) == 13
    assert all(rules.values()), [k for k, v in rules.items() if not v]
    assert info["vol_x"] >= 1.5


def test_pppp_rejects_without_volume_and_break():
    df5, session, now, dd = _setup(breakout=False)
    rules, _ = G.pppp_rules(df5, session, now, dd)
    assert not rules["5m volume > 1.5 × SMA20"]


def test_wiring():
    assert '"scanner": "PPPP"' in (ROOT / "krt" / "goki.py").read_text()
    assert 'APP_VERSION = "v190"' in SRC
    for f in ("🆕 PPPP", "function hSync", 'id="hsim_${id}"', 'id="htv_${id}"', "function hOptCalc"):
        assert f in HTML, f
