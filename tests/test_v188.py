"""v188: jackpot quality gate · high-win money gate · ₹1,000 T1 minimum · Best-setup context · real-time intraday side · T1–T5 boxes."""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import server as S  # noqa: E402
from krt import spider as SP  # noqa: E402
from test_v186 import _range_df  # noqa: E402

HTML = (ROOT / "web" / "index.html").read_text()
SRC = (ROOT / "server.py").read_text()


def _r(**k):
    r = {"sym": "XYZ", "side": "PE", "px": 158.43, "target": 159.98, "level": 160.17, "stop": 160.13, "mcx": False}
    r.update(k)
    return r


def test_gate_blocks_the_real_losers(monkeypatch):
    monkeypatch.setattr(S, "master_dir", lambda: {"dir": "DOWN", "side": "PE", "why": ""})
    g = S.pj_gate(_r(), {"rsi": 27}, set())                   # BANDHANBNK 10-Dec: target already passed, micro move, RSI 27
    assert any("சின்னது" in x for x in g) and any("இடம்" in x for x in g) and any("RSI" in x for x in g)
    g2 = S.pj_gate(_r(sym="BEL", side="CE", px=420.5, target=420.95, level=415.32, stop=413.91), {"rsi": 82}, set())
    assert any("RSI 82" in x for x in g2) and any("market" in x for x in g2)
    assert S.pj_gate(_r(sym="ABC"), {}, {"ABC"})               # same stock twice in a day


def test_gate_passes_a_clean_setup(monkeypatch):
    monkeypatch.setattr(S, "master_dir", lambda: {"dir": "DOWN", "side": "PE", "why": ""})
    r = _r(sym="UPLX", px=552.95, level=554.5, stop=561.73, target=540.05)       # UPL 9-Dec (T2 hit)
    assert S.pj_gate(r, {"rsi": 39}, set()) == []


def test_money_gate():
    st, tx = SP.money_gate(37.13, 34.16, [39.3], 2500, "ENTRY", "x")            # COPPER: ₹7,425 one-lot risk
    assert st == "BIG_RISK" and "7,425" in tx
    st, _ = SP.money_gate(10, 9, [10.5], 1000, "ENTRY", "x")                     # T1 pays ₹500
    assert st == "SMALL"
    assert SP.money_gate(100, 95, [110], 200, "ENTRY", "ok") == ("ENTRY", "ok")


def test_t5_targets_ordered():
    T = S._t5(100.0, 102.0, "PE", [97.0, 99.5, 90.0, 101.0])
    assert len(T) == 5 and T == sorted(T, reverse=True) and T[0] <= 100 - 0.8 * 2
    T = S._t5(100.0, 98.0, "CE", [])
    assert len(T) == 5 and T == sorted(T) and T[0] > 100


def test_intraday_reads_a_falling_day(monkeypatch):
    today = pd.Timestamp(S.now_ist().date())
    d = _range_df(n=400)
    d.index = pd.bdate_range(end=today - pd.Timedelta(days=1), periods=400)
    d.iloc[-1, d.columns.get_loc("low")] = 105.2
    d.iloc[-1, d.columns.get_loc("close")] = 106.0
    idx = pd.date_range(today - pd.Timedelta(days=1) + pd.Timedelta(hours=9, minutes=15), periods=75, freq="5min").append(
        pd.date_range(today + pd.Timedelta(hours=9, minutes=15), periods=60, freq="5min"))
    c = np.r_[np.linspace(105, 106, 75), np.linspace(106, 103.2, 60)]
    f = pd.DataFrame({"open": np.r_[c[0], c[:-1]], "high": c + .08, "low": c - .08, "close": c, "volume": 1e4}, index=idx)
    monkeypatch.setattr(S, "_wt_frame", lambda *a, **k: f)
    monkeypatch.setattr(S, "load_inst", lambda *a, **k: {})
    it = S.hist_intra("TMPV", d, 103.2)
    assert it["side"] == "PE" and it["now"] and it["stop"] > 103.2 and len(it["targets"]) == 5


def test_wiring():
    assert 'APP_VERSION = "v1' in SRC and "def best_context" in SRC and 'T1 < ₹1,000' in SRC and "pj_gate(" in SRC
    for f in ("function hPosBox", "function bestCtx", "JACKPOT", "padR", "o.want", "PE READY", "Trade view (chart timeframe)"):
        assert f in HTML, f
    assert "⏸ WAIT (${tf})" not in HTML
