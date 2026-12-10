"""v187: clean historical chart · 1m/4h timeframes · simple Tamil box · historical lean CE/PE · F&O list · readable links."""
import pathlib
import sys

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
import server as S  # noqa: E402
from krt import chartpat as CP, histintel as HI  # noqa: E402
from test_v186 import _range_df  # noqa: E402

HTML = (ROOT / "web" / "index.html").read_text()
SRC = (ROOT / "server.py").read_text()


def test_both_side_plans_and_lean():
    o = HI.analyse("T", _range_df(n=900))
    assert set(o["plans"]) == {"CE", "PE"} and o["lean"]["side"] in ("CE", "PE")
    assert o["plan"]["side"] == o["lean"]["side"]
    assert o["plans"]["CE"]["stop"] < o["plans"]["CE"]["entry"] and o["plans"]["PE"]["stop"] > o["plans"]["PE"]["entry"]


def test_simple_box(monkeypatch):
    d = _range_df(n=900)
    d.index = pd.bdate_range("2023-01-02", periods=900)
    monkeypatch.setattr(S, "hist_daily", lambda s: (d, "t"))
    monkeypatch.setattr(S, "_live_px", lambda s: (None, {}))
    monkeypatch.setattr(S, "pat_option_plan", lambda *a, **k: {"ok": True, "expiry": "2026-12-29", "decision": "WAIT", "why": "w",
                                                               "sel": {"strike": 105, "ltp": 2.0, "lot": 1000, "targets": [3.0, 4.0, 5.0], "sl": 1.5, "risk": 500, "rr": 2.5}})
    S.HIX["card"].clear()
    r = S.hist_card("ABC")
    txt = " ".join(r["simple"])
    assert "Manan" in txt and "வாங்க வேண்டியது" in txt and "Hold" in txt and "guarantee இல்லை" in txt
    assert "₹1,000" in txt                                   # (3.0 − 2.0) × 1000 = 1 lot profit at T1


def test_tf_scale_and_wiring():
    assert "1m" in CP.TF_SCALE and "4h" in CP.TF_SCALE
    assert 'tf == "1m"' in SRC and '"4h"' in SRC and "/api/hist/list" in SRC and 'APP_VERSION = "v187"' in SRC
    for f in ("clean:true", "show:keep?prev.show:!o.clean", 'list="fnolist"', "function hSimple", "function hTF", '["1m","5m","15m","1h","4h","1D"]', "#nintel a"):
        assert f in HTML, f
