"""v192: Jackpot / Danger lines · universal target engine on every chart · commodity strategies reach Spider high-win."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from krt import histintel as HI, spider as SP  # noqa: E402
from test_v186 import _range_df  # noqa: E402

HTML = (ROOT / "web" / "index.html").read_text()
SRC = (ROOT / "server.py").read_text()


def test_key_lines_from_real_visits():
    o = HI.analyse("T", _range_df(n=900))
    kl = o["keylines"]
    assert kl["jackpot"]["level"] > o["px"] > kl["danger"]["level"]
    for k in ("jackpot", "danger"):
        L = kl[k]
        assert L["ok"] <= L["n"] and L["text"]


def test_commodity_names_match_whitelist():
    for k in ("🛢 🥈 Order Flow + Profile", "🛢 🥇 CQSMC PRO"):
        assert SP.in_wl("calls", k), k
    # v198: the index version only on NIFTY; the commodity rule needs an MCX call; MCX Momentum Breakout is out (−₹2.2 lakh)
    assert SP.wl_rule({"source": "V4 🥈 Order Flow + Profile", "symbol": "NIFTY", "side": "CE", "time": "10:00", "exch": "NFO"})
    assert not SP.wl_rule({"source": "V4 🥈 Order Flow + Profile", "symbol": "BANKNIFTY", "side": "CE", "time": "10:00", "exch": "NFO"})
    assert not SP.in_wl("calls", "🛢 🔥 MCX Momentum Breakout")


def test_mcx_risk_cap_tightens_or_skips():
    st, tx = SP.money_gate(2910, 2627, [3200], 10, "ENTRY", "x", mcx=True)
    assert st == "ENTRY"
    st, tx = SP.money_gate(4500, 3900, [5100], 10, "ENTRY", "x", mcx=True)        # risk 6,000 → SL 4,250 (5.6 % room) → too tight → skip
    assert st == "BIG_RISK"
    st, tx = SP.money_gate(400, 300, [520], 10, "ENTRY", "x", mcx=True)           # risk 1,000 fine
    assert st == "ENTRY"
    st, tx = SP.money_gate(300, 250, [380], 100, "ENTRY", "x", mcx=True)          # risk 5,000 → SL 275 (8.3 % room) → tightened
    assert st == "ENTRY" and "₹2,500 risk cap" in tx


def test_wiring():
    assert 'APP_VERSION = "v1' in SRC
    for f in ("function tgEngine", "function tgOverlay", "function tgPanel", "JACKPOT LINE", "DANGER LINE", "இது entry இல்லை", "BULLISH PLAN (CE)", "BEARISH PLAN (PE)"):
        assert f in HTML, f
