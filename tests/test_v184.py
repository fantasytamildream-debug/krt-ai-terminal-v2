"""v184: 🕸 Spider Best Setups (every module re-checked & ranked) · pattern chart projection arrow / volume spike / AI panels · profit per lot."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import server as S  # noqa: E402

SRC = (ROOT / "server.py").read_text()
HTML = (ROOT / "web" / "index.html").read_text()


def _c(sym, side, ltp, entry, sl, lot=300, src="👑 Money Machine"):
    return {"date": "2026-12-09", "status": "OPEN", "symbol": sym, "side": side, "strike": 100, "expiry": "2026-12-29", "token": sym, "exch": "NFO",
            "lot": lot, "ltp": ltp, "entry": entry, "sl": sl, "targets": [], "time": "11:00", "source_label": src}


def test_best_ranks_and_filters(monkeypatch):
    monkeypatch.setattr(S, "spider_chart", lambda s, sd, ttl=60: {"verdict": "CONFIRMED" if s != "BAD" else "WAIT", "ok": 6 if s != "BAD" else 3,
                                                                  "text": "t", "checks": [["VWAP", True, "x"]]})
    monkeypatch.setitem(S.BS_CFG, "only_wl", False)       # v198: live = winning list only; this test checks the ranking engine itself
    S.BS.update(day=None)
    S.PJ.update(list=[], scan=[])
    S.APC["d"] = {}
    calls = [_c("GOOD", "PE", 29.25, 29.0, 22.5), _c("GOOD", "PE", 29.25, 29.0, 22.5, src="x"), _c("BAD", "CE", 10, 10, 8),
             _c("RAN", "CE", 12, 10, 9), _c("BIG", "CE", 50, 50, 30)]
    r = S.spider_best({}, calls, [], {}, "2026-12-09", "11:05", True)
    assert [x["symbol"] for x in r["best"]] == ["GOOD"]
    g = r["best"][0]
    assert g["max_loss"] <= 2500 and len(g["profit"]) == 3 and g["profit"][0] > 0 and g["state"] == "NEW"
    why = {x["symbol"]: " ".join(x["why"]) for x in r["watch"]}
    assert "chart" in why["BAD"] and "over-extended" in why["RAN"] and "risk" in why["BIG"]
    r2 = S.spider_best({}, calls, [], {}, "2026-12-09", "11:10", True)
    assert r2["best"][0]["state"] in ("STEADY", "STRENGTHENING", "WEAKENING")


def test_wiring():
    assert "def spider_best" in SRC and '"bestset": _best' in SRC and '"bestset": s.get("bestset")' in SRC
    for k in ("function bestBlock", "function bestCard", "function patProj", "function patAIPanels", "projection", "Volume spike", "Est. profit (1 lot)",
              "SPIDER BEST SETUPS"):
        assert k in HTML, k
    assert 'APP_VERSION = "v1' in SRC and 'const APPV="v1' in HTML
