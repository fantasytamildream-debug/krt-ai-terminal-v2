"""v256: 📡 Sector Radar (stages, OR capture, breaks/retest, checks) + STRONG BUY follow-through."""
import calendar, os, random
from krt import radar as RD

ROOT = os.path.join(os.path.dirname(__file__), "..")
JS = open(os.path.join(ROOT, "web", "radar.js"), encoding="utf-8").read()
FJ = open(os.path.join(ROOT, "web", "footdex.js"), encoding="utf-8").read()
HTML = open(os.path.join(ROOT, "web", "index.html"), encoding="utf-8").read()
SRV = open(os.path.join(ROOT, "server.py"), encoding="utf-8").read()


def ist(h, m, s=0):
    return calendar.timegm((2026, 12, 29, h, m, s)) - 19800


def _sim(trend=.0004):
    random.seed(1)
    sec = {"A": "Bank", "B": "Bank", "C": "Bank", "D": "Metal", "E": "Metal"}
    base = {s: 100.0 for s in sec}
    R = RD.Radar()
    R.levels = {s: dict(PDH=100.3, PDL=99.6, PWH=100.4, PWL=99.5, PMH=103, PML=97, H52=120, L52=70) for s in sec}
    R.lv_day = "2026-12-29"
    px, hi, lo, n, pv = dict(base), dict(base), dict(base), 0, dict(base)
    rows = {}
    t = ist(9, 15)
    while t <= ist(10, 0):
        n += 1
        for s in sec:
            d = trend if sec[s] == "Bank" else -trend
            px[s] *= 1 + d
            hi[s], lo[s] = max(hi[s], px[s]), min(lo[s], px[s])
            pv[s] += px[s]
            rows[s] = dict(ltp=round(px[s], 3), pct=(px[s] / 100 - 1) * 100, high=hi[s], low=lo[s], vwap=pv[s] / (n + 1), vr=2.0)
        R.update(rows, t, sec)
        t += 30
    return R, rows, sec, t


def test_opening_ranges_breaks_and_all_pass_stage():
    R, rows, sec, t = _sim()
    assert all(len(R.orng[m]) == 5 for m in (5, 15, 30))
    D = R.build(rows, t, sec, nifty=0.4)
    assert {c["sym"] for c in D["best"]} == {"A", "B", "C"} and all(c["stage"] == "CONFIRMED" and len(c["targets"]) == 3 for c in D["best"])
    pe = [c for c in D["almost"] + D["forming"] if c["side"] == "PE"]
    assert pe and all("Market" in c["pending"] for c in pe)            # NIFTY up → PE held back
    assert "PWH" in D["alerts"]["groups"] and "OR5H" in D["alerts"]["groups"] and "PWL" in D["alerts"]["groups"]
    c = D["best"][0]
    assert c["sl"] < c["entry"] < c["targets"][0] and (c["entry"] - c["sl"]) <= c["entry"] * .0101


def test_target_and_sl_stages():
    R, rows, sec, t = _sim()
    R.build(rows, t, sec, nifty=0.4)
    c = R.calls[("A", "CE")]
    rows = dict(rows, A=dict(rows["A"], ltp=c["targets"][2] + .01))
    R.build(rows, t + 30, sec, nifty=0.4)
    assert R.calls[("A", "CE")]["stage"] == "TARGET HIT"
    c = R.calls[("B", "CE")]
    rows = dict(rows, B=dict(rows["B"], ltp=c["sl"] - .01))
    R.build(rows, t + 60, sec, nifty=0.4)
    assert R.calls[("B", "CE")]["stage"] == "SL HIT"


def test_daily_levels_relative_to_today():
    import pandas as pd
    idx = pd.bdate_range("2026-11-02", "2026-12-28")
    df = pd.DataFrame({"open": 100.0, "high": [100 + i for i in range(len(idx))], "low": [90 + i for i in range(len(idx))], "close": 100.0, "volume": 1e5}, index=idx)
    L = RD.daily_levels(df, today="2026-12-29")
    assert L["PDH"] == df["high"].iloc[-1]                              # Mon 28 Dec
    assert L["PWH"] == df.loc["2026-12-21":"2026-12-25", "high"].max()   # week before the current one
    assert L["PMH"] == df.loc["2026-11-01":"2026-11-30", "high"].max()


def test_radar_wired_and_ui():
    assert 'data-p="radar"' in HTML and 'id="p-radar"' in HTML and '/radar.js' in HTML
    assert 'self.path.startswith("/api/radar")' in SRV and "radar_rows(update=True)" in SRV
    for k in ("Sector Rotation Map", "Sleeping Stocks", "Breakout Distance", "Market Domino Effect", "Premium Speedometer", "Best Setups",
              "Almost Ready Calls", "Stock to Strike Scanner", "Breakout & Breakdown Alerts", "Breakout Retest Scanner", "Strike Heatmap",
              "Sector Leader vs Laggard", "Market Strength Meter", "Money Flow Bubbles", "Index Contribution", "Market Reversal Radar",
              "Premium Compression", "Spot vs Premium divergence", "speechSynthesis", "Exclude biggest mover"):
        assert k in JS, k


def test_strong_buy_needs_next_candle_confirmation():
    from krt import footdex_picks as FX
    src = open(FX.__file__, encoding="utf-8").read()
    assert 'st = "WAIT"' in src and 'st = "FAILED"' in src and 'st = "CONFIRMED"' in src and "VWAP-க்கு எதிர் பக்கம் close" in src
    assert "confirm காத்திரு" in FJ and "✗ '+x.kind+' failed" in FJ and ".filter(x=>x.status!=='FAILED')" in FJ
    a = FX.inst_accuracy([dict(symbol="X", t=1, side="CE", status="CONFIRMED", fav=5, R=2), dict(symbol="Y", t=2, side="CE", status="FAILED", fav=0, R=2)])
    assert a["n"] == 2 and a["confirmed"] == 50 and a["worked"] == 50
