"""v194: tight zones · structural trigger · stop-fill sim · Spider capital guard · Yellow money rule + Trident · Chief sees Trident ·
JARVIS box scan · data freshness / stale block · simple quality classes · plain level history · bell / jackpot filters wiring."""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from krt import histintel as HI  # noqa: E402
from krt import master as M  # noqa: E402
from test_v186 import _range_df  # noqa: E402

HTML = (ROOT / "web" / "index.html").read_text()
SRC = (ROOT / "server.py").read_text()


def _atr(d):
    return float(HI._atr(d).iloc[-1])


def test_zones_are_tight():
    d = _range_df(n=700)
    a = _atr(d)
    for z in HI.zones(d, a):
        assert z["hi"] - z["lo"] <= 1.2 * a + 1e-6, z


def test_key_lines_plain_history():
    out = HI.analyse("T", _range_df(n=900))["keylines"]
    assert out
    for k in out.values():
        assert len(k["plain"]) == 5 and "முறை" in k["plain"][0]


def test_discovery_trigger_is_structural():
    """a stock at all-time highs: the CE trigger is the 20-day high, never the current price, and targets sit above it."""
    n = 400
    idx = pd.bdate_range("2023-01-02", periods=n)
    c = np.linspace(100, 300, n)
    d = pd.DataFrame({"open": c - 0.5, "high": c + 1.5, "low": c - 1.5, "close": c, "volume": 1e6}, index=idx)
    r = HI.analyse("TEST", d)
    ce = r["plans"]["CE"]
    assert ce["mode"] == "discovery"
    assert ce["entry"] >= float(d["high"].iloc[-20:].max()) - 1e-6
    assert all((t["v"] if isinstance(t, dict) else t) > ce["entry"] for t in ce.get("targets", []))


def test_master_simple_classes_and_stale_block():
    for cls in ("EXCELLENT", "STRONG", "MODERATE", "WEAK", "REJECTED"):
        assert f'"{cls}"' in (ROOT / "krt" / "master.py").read_text()
    src = (ROOT / "krt" / "master.py").read_text()
    assert "WAIT FOR CONFIRMATION\" if \"data\"" in src and '"simple": simple' in src


def test_spider_guard():
    import server as S
    day = "2026-12-11"
    assert S.spider_guard({}, day, "10:00") is None
    assert "14:45" in S.spider_guard({}, day, "14:50")
    assert S.spider_guard({}, day, "14:50", mcx=True) is None
    d = {"spider_rise": [{"date": day, "time": "09:30", "status": "OPEN"}]}
    assert "active" in S.spider_guard(d, day, "10:00")
    d = {"spider_rise": [{"date": day, "time": "09:30", "status": "SL HIT"}, {"date": day, "time": "10:30", "status": "SL HIT"}]}
    assert "SL" in S.spider_guard(d, day, "11:00")
    d = {"spider_rise": [{"date": day, "time": f"1{i}:00", "status": "T2 HIT"} for i in range(3)]}
    assert "max" in S.spider_guard(d, day, "13:00")


def test_trident_as_calls():
    import server as S
    d = {"trident": [{"id": "t1", "date": "2026-12-10", "time": "10:00", "engine": "INDEX", "market": "NIFTY", "side": "CE", "strike": 26000,
                      "lead": "Support & resistance §3.14", "status": "T2 HIT", "pnl": 3200, "entry": 100, "sl": 80, "targets": [120, 140], "lot": 75}]}
    c = S._trident_as_calls(d)[0]
    assert c["symbol"] == "NIFTY" and c["pnl_lot"] == 3200 and c["source"].startswith("🔱 Trident INDEX")
    d["trident"][0]["status"] = "OPEN"
    assert S._trident_as_calls(d)[0]["pnl_lot"] is None


def test_jarvis_box_scan_runs():
    import server as S
    t = pd.Timestamp("2026-12-11 10:00")
    src = {"AAA": _range_df(n=300).astype("float64")}
    S.jarvis_box_scan(src, t)
    assert S.JB["time"] == "10:00" and isinstance(S.JB["list"], list)
    for r in S.JB["list"]:
        assert 0 <= r["score"] <= 100 and r["label"].startswith("JARVIS")


def test_wiring():
    assert 'APP_VERSION = "v1' in SRC
    for f in ("def spider_guard", "GUARD = {", "stop order fill (sim", "def _trident_as_calls", "def jarvis_box_scan", '"jbox": {"list"',
              "v194: save progress", "v194: merge every daily source", 'r["fresh"]', "v194 🟣 JARVIS", "v194: option strike for the best directional boxes",
              "Master compute error"):
        assert f in SRC, f
    for f in ("function bellPri", "function bellFlash", "@keyframes bellG", "function jboxHTML", "🟣 JARVIS BOX", "function patJack",
              "🎰 Jackpot Setups", 'b("JACK"', "CONFIRMED — ₹",
              "20-candle", "எளிய history", "DATA STALE", 'APPV="v1',
              "function fibCalc", "function fibOv", "GOLDEN ZONE", "function jbSignal", "JARVIS ${sg.buy?\"BREAKOUT\":\"BREAKDOWN\"}".replace('\\"', '"')[:9],
              "function jbOpt", "paperGo(JBO[", '"#be185d"', 'flex-direction:column;min-width:0'):
        assert f in HTML, f
