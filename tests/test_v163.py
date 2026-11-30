"""v163: modules kept alive (autopilot for Mannan GU / Mannan Commodity / Strong Break + same-day miss) · commodity till 11:30 PM ·
no daily risk lock · commodity big moves · Rising watches index + big-move strikes · expert index/commodity boxes."""
import datetime as dt
import pathlib

import pandas as pd

import server as S
from krt import autopilot as AP, commodity as CM, calls as CL

ROOT = pathlib.Path(__file__).resolve().parents[1]
HTML = (ROOT / "web" / "index.html").read_text()


def test_autopilot_new_modules_and_same_day_miss():
    for k in ("MGU", "CMD", "STRONG"):
        assert k in AP.TARGETS and len(AP.TARGETS[k]["steps"]) == 4
    calls = [{"source": "V4 ⚡ ICT Silver Bullet", "date": "2026-11-27", "kind": "V4"}]
    AP.update(calls, "2026-11-30", {}, "10:00")
    assert AP.level("SILVER") == 0                       # Fri call, Mon morning → still normal
    AP.update(calls, "2026-11-30", {}, "13:00")
    assert AP.level("SILVER") == 1                       # Mon afternoon with nothing → one step looser
    AP.update([], "2026-11-30", {}, "13:00")
    assert AP.level("MGU") == 3 and AP.level("STRONG") == 3
    for k in AP.AP["lvl"]:
        AP.AP["lvl"][k] = 0                              # don't leak looser levels into other tests


def test_mgu_and_strong_use_autopilot():
    src = (ROOT / "krt" / "fullscan.py").read_text()
    assert '_apl("MGU")' in src and '_apl("STRONG")' in src and "def _apl(k):" in src
    assert 'ms_ -= 3 * _lv("CMD")' in (ROOT / "krt" / "mannan.py").read_text()


def test_mcx_hours_winter_and_summer():
    CM.mcx_hours(pd.Timestamp("2026-11-30 20:00"))
    assert CM.CFG["close"] == "23:55" and CM.CFG["last_entry"] == "23:30"
    CM.mcx_hours(pd.Timestamp("2026-07-15 20:00"))
    assert CM.CFG["close"] == "23:30" and CM.CFG["last_entry"] == "23:05"
    CM.mcx_hours(pd.Timestamp("2026-11-30 20:00"))


def test_evening_mcx_is_a_warning_not_hidden():
    c = {"kind": "MCX", "symbol": "CRUDEOIL", "side": "CE", "entry": 100, "sl": 80}
    assert CL._quality_v6(c, pd.Timestamp("2026-11-30 20:00")) is None or CL._quality_v6(c, pd.Timestamp("2026-11-30 20:00"))[0] != "Q_MCX_LATE"
    assert any("evening MCX" in w for w in c.get("risk_warn") or [])


def test_no_daily_risk_lock():
    assert S.RISK_LOCK is False
    src = (ROOT / "server.py").read_text()
    assert '"OVER LIMIT"' in src and "if RISK_LOCK and risk.get(\"status\") == \"LOCKED\"" in src
    assert "calls still come, use small size" in HTML


def test_commodity_big_moves(monkeypatch):
    idx = pd.date_range("2026-11-30 18:00", periods=30, freq="5min")
    close = [6000.0] * 27 + [6000.0, 6020.0, 6045.0]
    vol = [100] * 28 + [400, 420]
    m5 = pd.DataFrame({"open": close, "high": [c + 3 for c in close], "low": [c - 3 for c in close], "close": close, "volume": vol}, index=idx)
    monkeypatch.setattr(CM, "FR", {"CRUDEOIL": (None, {"5M": m5, "has_vol": True})})
    monkeypatch.setattr(S, "now_ist", lambda: dt.datetime(2026, 11, 30, 20, 32))
    S.MCXBM.clear()
    out = S.mcx_big_moves()
    assert out and out[0]["side"] == "SURGE" and out[0]["mcx"] and out[0]["k"].startswith("MCX|CRUDEOIL|")
    assert "🛢 Commodity — MCX big moves" in HTML


def test_rising_watches_index_and_bigmove_and_expert_boxes():
    src = (ROOT / "server.py").read_text()
    assert '"source": "📊 Index ATM"' in src and '"🛢 Commodity big move"' in src
    assert "def _expert_index_cmd" in src and '"key": "idx"' in src and '"key": "cmd"' in src
    assert "6 screens" in HTML


def test_side_brake_is_warning():
    src = (ROOT / "krt" / "calls.py").read_text()
    assert "side already lost" in src and "MCX_LATE_HIDE = False" in src
