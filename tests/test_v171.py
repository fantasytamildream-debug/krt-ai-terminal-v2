"""v171: crash REVERSAL · yellow from library / Top-10 + results history · one live-entry light (⚡ LIVE / WAIT / LATE) everywhere ·
library option P&L summary · Mannan box live price · big-moves LIVE switch + AI verdict."""
import datetime as dt
import pathlib

import pandas as pd

import server as S
from krt import crash as CR

ROOT = pathlib.Path(__file__).resolve().parents[1]
HTML = (ROOT / "web" / "index.html").read_text()
SRC = (ROOT / "server.py").read_text()


def _reset():
    CR.H.clear()
    CR.STATE.update(level="NONE", side=None, signals=[], last_push=None, history=[])


def test_reversal_after_sell_off_bounce():
    _reset()
    now = dt.datetime(2026, 12, 2, 13, 0)
    CR.DAY.update(date=str(now.date()), hi=26100.0, lo=25800.0)
    sent = []
    # fell to 25800, now bouncing to 25950 (+0.58 % off the low), up 0.3 % in the last 15 min
    for i in range(30):
        CR._push("NIFTY", now - dt.timedelta(minutes=30 - i), 25800.0 + (i * 5 if i > 10 else 0))
    CR.STATE.update(level="WATCH", side="DOWN")
    CR.tick({"NIFTY": {"ltp": 25950.0, "pct": -0.6}}, now, send=lambda m, k, v: sent.append(m))
    assert CR.STATE["level"] == "REVERSAL" and CR.STATE["side"] == "UP"
    assert any("REVERSAL POSSIBLE" in m for m in sent)
    _reset()


def test_held_sell_warning_flips_to_reversal():
    _reset()
    now = dt.datetime(2026, 12, 2, 14, 0)
    CR.DAY.update(date=str(now.date()), hi=26100.0, lo=25800.0)
    for i in range(20):
        CR._push("NIFTY", now - dt.timedelta(minutes=20 - i), 25800.0 + i * 6)
    CR.STATE.update(level="WATCH", side="DOWN", signals=["NIFTY 5 min -0.4%"], last_push=now - dt.timedelta(minutes=8))
    CR.tick({"NIFTY": {"ltp": 25920.0, "pct": -0.3}}, now)
    assert CR.STATE["level"] == "REVERSAL" and CR.STATE["side"] == "UP"
    _reset()


def test_no_reversal_while_still_falling():
    _reset()
    now = dt.datetime(2026, 12, 2, 11, 0)
    CR.DAY.update(date=str(now.date()), hi=26100.0, lo=25700.0)
    for i in range(30):
        CR._push("NIFTY", now - dt.timedelta(minutes=30 - i), 25800.0 - i * 3)
    CR.tick({"NIFTY": {"ltp": 25705.0, "pct": -1.2}}, now)
    assert CR.STATE["level"] != "REVERSAL"
    _reset()


def test_crash_ui_texts_and_bells():
    assert "REVERSAL POSSIBLE" in HTML and "BIG CRASH" in HTML and "BIG UP MOVE" in HTML and "bellSound(C.level===\"ALERT\"?3:2)" in HTML
    assert '"REVERSAL": 1' in (ROOT / "krt" / "crash.py").read_text()


def test_entry_state_rules():
    now = pd.Timestamp("2026-12-02 10:10")
    assert S.entry_state(100, 80, 102, 130, "OPEN", "10:05", now)["s"] == "LIVE"
    assert S.entry_state(100, 80, 110, 130, "OPEN", "10:05", now)["s"] == "WAIT"
    assert S.entry_state(100, 80, 125, 130, "OPEN", "10:05", now)["s"] == "LATE"     # near T1 → don't chase
    assert S.entry_state(100, 80, 101, 130, "OPEN", "09:30", now)["s"] == "LATE"     # 40 min old
    assert S.entry_state(100, 80, 78, 130, "OPEN", "10:05", now)["s"] == "SL"
    assert S.entry_state(100, 80, 140, 130, "TARGET 2R", "10:05", now)["s"] == "DONE"


def test_expert_boxes_get_time_setup_and_light():
    S.EXFS.update(day=None, seen={})
    now = pd.Timestamp("2026-12-02 10:00")
    p = {"symbol": "ABC", "side": "CE", "method": "VCP+Breakout+RS", "strike": {"ltp": 50.0}}
    S._ex_stamp([("vcp", [p])], now)
    assert p["first_seen"] == "10:00" and p["setup"] == "VCP+Breakout+RS" and p["entry_state"]["s"] == "LIVE"
    p2 = {"symbol": "ABC", "side": "CE", "method": "VCP+Breakout+RS", "strike": {"ltp": 51.0}}
    S._ex_stamp([("vcp", [p2])], now + pd.Timedelta(minutes=30))
    assert p2["first_seen"] == "10:00" and p2["entry_state"]["s"] == "LATE"


def test_library_summary_and_option_pnl():
    st = S.lib_state()
    assert {"calls", "open", "tgt", "sl", "t_hit", "net"} <= set(st["summary"])
    assert 'c["opt_pnl"] = round((float(lt) - e_) * float(c.get("lot") or 1))' in SRC
    assert "Today's library calls" in HTML and "targets hit" in HTML


def test_yellow_extra_sources_and_history():
    assert '"lib_n": 12, "lib_win": 60, "lib_exp": 0.3' in SRC and 'f"lib|{c[\'key\']}"' in SRC and 'f"t10|{c[\'key\']}"' in SRC
    y = S.yellow_state()
    assert "history" in y and "record" in y and "best_rec" in y
    assert "function ylHist" in HTML and "Yellow results" in HTML


def test_mannan_live_price_and_badges():
    assert "ttl=5)" in SRC and '"live_px": bool(lv_)' in SRC
    assert "function esBadge" in HTML and ".esb.LIVE{" in HTML and "esRing(r.entry_state)" in HTML
    assert "esRing(c.entry_state)" in HTML and "esRing(p.entry_state)" in HTML and "esBadge(x.entry_state)" in HTML


def test_big_moves_live_switch_and_verdict():
    assert "function bmLiveToggle" in HTML and "🔴 LIVE only" in HTML and "function moveVerdict" in HTML and "🤖 AI says" in HTML


def test_version():
    assert 'APP_VERSION = "v171"' in SRC and 'const APPV="v171"' in HTML
