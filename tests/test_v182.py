"""v182: Spider = only மனன்'s 7 strategies · intraday pattern → chart + nearest-expiry plan · Chart Room STRONG BUY/SELL, all targets,
level-break markers, 5m / 15m / 1h / 1D."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from krt import spider as SP  # noqa: E402

SRC = (ROOT / "server.py").read_text()
HTML = (ROOT / "web" / "index.html").read_text()


def test_whitelist():
    for k in ("🛢 Commodity · 🥈 Order Flow + Profile", "👑 Mannan Commodity + 🛢 🥇 CQSMC PRO", "V4 ⚡ ICT Silver Bullet", "V4 ⚡ ICT Silver Bullet + Index OI",
              "🔮 Index Jackpot"):
        assert SP.in_wl("calls", k), k
    assert SP.in_wl("trident", "INDEX · Price momentum §3.1") and SP.in_wl("trident", "INDEX · Support & resistance §3.14")
    for k in ("👑 Money Machine", "V4 🥈 Order Flow + Profile", "🛢 Commodity · ⚡ ICT Silver Bullet", "👑 Mannan Commodity", "Goki Mannan Jackpot"):
        assert not SP.in_wl("calls", k), k
    assert not SP.in_wl("trident", "INDEX · Futures trend following §10.4")
    calls = [{"source_label": "👑 Money Machine", "pnl_lot": 900, "status": "T2 DONE", "date": "2026-12-05", "time": "10:00"}] * 6 + \
            [{"source_label": "🔮 Index Jackpot", "pnl_lot": 900, "status": "T2 DONE", "date": "2026-12-05", "time": "10:00"}] * 2
    E = SP.elite_sources(calls, [], "2026-12-09")
    assert list(E) == ["calls|🔮 Index Jackpot"]


def test_wiring():
    assert '"not your 7"' in SRC and "near=False" in SRC and 'q_.get("near") == "1"' in SRC and 'inst.get("mcx_opt")' in SRC
    for k in ("function advBreaks", "STRONG ", "function crTF", "function patIntraOpen", 'id="piview"', "SUPPORT BREAK", "உங்க 7 strategies மட்டும்"):
        assert k in HTML, k
    assert 'APP_VERSION = "v182"' in SRC and 'const APPV="v182"' in HTML
