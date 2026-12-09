"""v185: Best-setup paper token fix · pink institutional volume · holding snapshot · GET READY pre-break · Loss Doctor."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from krt import ai as AI  # noqa: E402

SRC = (ROOT / "server.py").read_text()
HTML = (ROOT / "web" / "index.html").read_text()


def _call(i, status, pnl, t="20:00", xt="20:05", sl=10.0, ex=9.0):
    return {"id": f"c{i}", "date": "2026-12-01", "time": t, "exit_time": f"2026-12-01 {xt}", "status": status, "pnl_lot": pnl,
            "source": "🧪 Test Module", "side": "CE", "symbol": "CRUDEOIL", "entry": 12, "sl": sl, "exit": ex, "lot": 100, "targets": [14, 16]}


def test_loss_doctor_finds_causes():
    calls = [_call(i, "SL HIT", -3000) for i in range(14)] + [_call(100 + i, "T3 DONE", 1000, xt="21:30", ex=14) for i in range(6)]
    O = AI.optimize(calls)
    D = O.get("doctor") or []
    assert D and D[0]["module"]
    keys = {c["key"] for c in D[0]["causes"]}
    assert "fast_sl" in keys and "gap" in keys
    for c in D[0]["causes"]:
        assert c["fix"] and c["lost"] < 0
    assert "paper" in D[0]["verdict"] or "லாபம்" in D[0]["verdict"]


def test_doctor_ui_and_version():
    assert "function doctorHTML" in HTML and "doctorHTML(O.doctor" in HTML
    assert 'APP_VERSION = "v185"' in SRC


def test_pick_token_lookup_and_ready():
    assert "str(r[0]) == tk" in SRC
    assert 'PJ["ready"]' in SRC and "GET READY" in HTML
    assert "holding_snap" in SRC


def test_pink_volume():
    assert "#f9a8d4" in HTML and "zones" in HTML
