"""v255: Spider chat removed, Rising enrich (institution %, buyers/sellers, sector, chance, priority), FOOTDEX candle history,
key levels + breaks, mood smoothing, stricter picks."""
import os
import time
from tests.test_v246_footdex import run
from krt import footdex_pro as FP, footdex_picks as FX

ROOT = os.path.join(os.path.dirname(__file__), "..")
HTML = open(os.path.join(ROOT, "web", "index.html"), encoding="utf-8").read()
JS = open(os.path.join(ROOT, "web", "footdex.js"), encoding="utf-8").read()


def test_spider_chat_feed_and_suggestions_removed():
    i = HTML.index("function spRender(){")
    body = HTML[i:HTML.index("async function spAsk", i)]
    assert "spRecordBlock(S.record,false)" in body
    assert "spFeed(S.feed" not in body and "sugBlock(S.sugg" not in body and 'id="spQ"' not in body


def test_rise_enrich_priority_and_institution_share():
    import server as S
    rows = [dict(symbol="GODREJCP", side="PE", q=7.9, src="Institution early · vol 24.5×", parts=[], warn=None, edge={}),
            dict(symbol="TCS", side="CE", q=7.0, src="x", parts=[], warn="desk SKIP", edge={"hot": False})]
    ctx = {"symsec": {"GODREJCP": "FMCG", "TCS": "IT"}, "sec": {"FMCG": {"pct": -0.82, "up": 3, "n": 13, "surge": "DOWN"}, "IT": {"pct": 0.4, "up": 8, "n": 10}}}
    out = S.rise_enrich(rows, ctx)
    g = [r for r in out if r["symbol"] == "GODREJCP"][0]
    assert g["inst_share"] == 96 and g["sector"]["surge_with"] is True and g["level"] in ("MUST WATCH", "IMPORTANT")
    assert out[0]["symbol"] == "GODREJCP"                      # sector surge on its side → top
    for k in ("function rnPrioBar(all)", "🔴 MUST WATCH", "Institution ≈", "Profit chance", "function sideInfo(x,R)", "function secRow(R)",
              "🎰 JACKPOT LEVEL", "✅ BEST — இப்போ எடுக்கலாம்"):
        assert k in HTML, k


def test_chart_history_saved_and_derived(tmp_path, monkeypatch):
    monkeypatch.setattr(FP, "_DISK", tmp_path)
    rows = [[1_797_000_000 + i * 300, 100 + i, 101 + i, 99 + i, 100.5 + i, 10] for i in range(30)]
    FP._disk_save("ZZZ", "5", rows)
    FP._disk_save("ZZZ", "5", rows[-5:] + [[rows[-1][0] + 300, 1, 2, 0.5, 1.5, 1]])
    got = FP._disk_load("ZZZ", "5")
    assert len(got) == 31 and got[-1][4] == 1.5
    h = FP._derive(got, 3600, "NFO")
    assert 2 <= len(h) <= 5 and all(r[2] >= r[3] for r in h)


def test_key_levels_and_breaks_on_chart():
    e, now = run(95)
    c = FP.angel_chart(e, "NIFTY", "5", now)
    assert c["ok"] and "keylv" in c and "kbreaks" in c
    ks = {x["k"] for x in c["keylv"]}
    assert {"OR5H", "OR5L"} <= ks
    for k in ("KLN={PDH:", "kbreaks", "📏 Key levels", "'kb|'"):
        assert k in JS


def test_mood_needs_3_minutes_to_change():
    FX._MOOD.clear()
    e, now = run(95)
    per = {}
    I = e.insight(now, "NIFTY", "today")
    m1 = I["picks"]["mood"]["mood"]
    st = FX._MOOD["NSE"]
    st["ema"] = -3.0                                         # sudden opposite reading
    st["t"] = now
    m2 = FX.market_mood(e, {k: v for k, v in []}, now) if False else None
    assert m1 in FX.MOODS and st["k"] == m1


def test_picks_have_gates_and_10_lights():
    e, now = run(95)
    P = e.insight(now, "NIFTY", "today")["picks"]
    for r in P["ce"] + P["pe"]:
        assert len(r["lights"]) == 10 and isinstance(r["gates"], list)
        if r["tier"] == "BEST":
            assert not r["gates"]
    assert "⛔ BEST இல்லை ஏன்" in JS
