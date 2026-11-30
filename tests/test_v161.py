"""v161: surge label · crash radar 'already down' signal · Index Jackpot crash path · Rising AI pick · World Top speed · strike chart speed."""
import datetime as dt
import pathlib

import server as S
from krt import riser as R, crash as CR

ROOT = pathlib.Path(__file__).resolve().parents[1]
HTML = (ROOT / "web" / "index.html").read_text()


def test_surge_label_not_crash():
    assert '(k.side==="PE"?"🔻 stock crash":"🚀 stock surge")' in HTML
    assert ':"🔻 stock crash",extra' not in HTML


def test_crash_radar_sees_big_red_day_near_low():
    now = dt.datetime(2026, 11, 30, 11, 0)
    CR.H.clear()
    CR.DAY.update(date=str(now.date()), hi=26000.0, lo=25700.0)
    for i in range(40):
        CR._push("NIFTY", now - dt.timedelta(minutes=40 - i), 25710.0)
    ev = CR.evaluate(now, risk={"dn": 70, "up": 20}, day_pct=-1.1)
    assert any("still near the day low" in s for s in ev["signals"])
    assert ev["side"] == "DOWN" and ev["level"] in ("WATCH", "ALERT")
    CR.H.clear()


def test_index_jackpot_uses_crash_radar():
    src = (ROOT / "krt" / "fullscan.py").read_text()
    assert '70 - 3 * _apl("INDEXJP")' in src and 'jp_min = 62' in src and '_CRS.get("side") == P_.get("dir")' in src


def _row(**k):
    r = {"id": "A", "symbol": "ABC", "strike": 100.0, "side": "CE", "state": "RISING", "burst": False, "lots3m": 400, "source": "x",
         "watch": False, "hidden": False, "from_entry": 3.0, "to_t1": 12.0, "t1": 120.0, "ltp": 100.0, "chg3m": 5.0, "act": "enter"}
    r.update(k)
    return r


def test_rising_ai_pick_rejects_against_market():
    rows = [_row(id="CE1", side="CE"), _row(id="PE1", side="PE", symbol="XYZ")]
    picks = R.ai_rank(rows, {"mkt": "DOWN", "pct": {"ABC": -0.9, "XYZ": -0.8}})
    ids = [r["id"] for r in picks]
    assert ids == ["PE1"]
    ce = [r for r in rows if r["id"] == "CE1"][0]
    assert ce["ai_against"] and not ce["ai_pick"]


def test_rising_ai_pick_rejects_late_and_alerts_once():
    sent = []
    late = _row(id="L", from_entry=25.0)
    R.ai_rank([late], {"mkt": "UP"})
    assert not late["ai_pick"]
    now = dt.datetime(2026, 11, 30, 10, 0)
    R.STATE.update(day=None)
    R.H.clear()
    calls = [{"id": "C1", "date": str(now.date()), "status": "OPEN", "symbol": "ABC", "strike": 100, "side": "CE", "entry": 100, "sl": 85,
              "targets": [130], "source": "s", "kind": "X"}]
    for i, px in enumerate([100, 101, 103, 105, 108]):
        calls[0]["ltp"] = px
        R.scan(calls, now + dt.timedelta(seconds=40 * i), lambda m, k, v: sent.append(k), None, {"mkt": "UP", "pct": {"ABC": 1.0}})
    assert sum(1 for k in sent if k.startswith("aipick|")) == 1
    assert R.report(str(now.date()))["ai"]


def test_rising_ui_pink():
    assert "function aipVoice" in HTML and "aipBox(R)" in HTML and ".aipick{" in HTML and "aipVoice(T.aip||[])" in HTML


def test_fit_option_batches_otm_quotes(monkeypatch):
    calls = []
    rows = [[f"T{k}", f"X{k}CE", "2026-12-29", float(k), "CE", 325, "NFO"] for k in range(1900, 2120, 20)]
    monkeypatch.setattr(S, "_cc_strike", lambda sym, sd, px: {"strike": 1980.0, "side": "CE", "token": "T1980", "exch": "NFO", "expiry": "2026-12-29", "lot": 325})

    def oq(items):
        calls.append(len(items))
        return {it[1]: {"ltp": max(5.0, 100 - (int(it[1][1:]) - 1980) * 1.2)} for it in items}
    monkeypatch.setattr(S, "opt_quotes", oq)
    import krt.instruments as INS
    monkeypatch.setattr(INS, "contracts", lambda inst, sym, n: (None, rows))
    monkeypatch.setattr(S, "load_inst", lambda p: {})
    out = S.fit_option("X", "CE", 1980.0, 1959.5)
    assert out and len(calls) == 2 and calls[1] == 4      # ATM + ONE batch of 4 OTM strikes


def test_worldtop_speed_knobs():
    src = (ROOT / "server.py").read_text()
    assert "WT_PRE = 70" in src and "WT_FETCH = 12" in src and "scan_sec=" in src and "time.sleep(30)" in src
    assert "pre >= WT_PRE" in src


def test_strike_chart_fast_path():
    src = (ROOT / "server.py").read_text()
    assert "SC_DAYS = 8" in src and "def _opt_p5" in src and "p5 = _opt_p5(exch, token, t0)" in src
    assert "AI engine (levels · targets · agents) finishing" in HTML and "OCS.busy" in HTML


def test_no_duplicate_top_level_js_vars():
    import collections
    import re
    c = collections.Counter(re.findall(r'^(?:let|const|var)\s+([A-Za-z_$][\w$]*)\s*=', HTML, re.M))
    assert [k for k, v in c.items() if v > 1] == []
