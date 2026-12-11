"""v193: §3.14/§3.1 late rescue · all-F&O daily loader · hist card lock/cache · index similar w/o volume · proChart → advChart · DISABLED filter."""
import pathlib
import sys

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from krt import master as M  # noqa: E402
from test_v186 import _range_df  # noqa: E402

HTML = (ROOT / "web" / "index.html").read_text()
SRC = (ROOT / "server.py").read_text()


def test_index_similar_without_volume():
    d = _range_df(n=900)
    d["volume"] = 0.0
    s = M.similar(d, "PE")
    assert s["ok"], s


def test_hist_card_caches_failures_briefly(monkeypatch):
    import server as S
    monkeypatch.setattr(S, "hist_daily", lambda s: (None, None))
    S.HIX["card"].clear()
    r = S.hist_card("ZZZ")
    assert not r["ok"] and "30 s" in r["msg"]
    assert S.HIX["card"]["ZZZ"][1] is r


def test_wiring():
    assert 'APP_VERSION = "v193"' in SRC
    for f in ("def pt_daily_loader", "PTD[\"d\"]", "HIX_SEM", "v193: a §3.14 / §3.1 index call that already ran", "Strategy Health: DISABLED", 'h5y'):
        assert f in SRC, f
    for f in ("function proChartOld", "opt.legacy", "HJC[sym].ok?600000:20000"):
        assert f in HTML, f
