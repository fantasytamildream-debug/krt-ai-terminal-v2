"""v170: crash siren / up-move bell · World Top published before Top-10/library · library forward-test TRIAL ·
holding: score≥85 subset judged, losing engines not shown as picks, option retried, real strike shown even if risk is big."""
import pathlib

from krt import holding as H, lib200 as L

ROOT = pathlib.Path(__file__).resolve().parents[1]
HTML = (ROOT / "web" / "index.html").read_text()
SRC = (ROOT / "server.py").read_text()


def test_siren_and_bell():
    assert "function sirenSound" in HTML and "function bellSound" in HTML
    assert "if(dn) sirenSound(" in HTML and "else bellSound(" in HTML and "DANGER — " in HTML


def test_worldtop_published_first_and_fresh_label():
    i = SRC.index('W.STATE.update(time=t0.strftime("%d %b %H:%M:%S"), picks=picks')
    assert SRC.index("top10_update(rows, t0, lq)", i) > i and SRC.index("lib_scan(t0, lq)", i) > i
    assert "t_start > 75" in SRC and "function wtAge" in HTML and "still valid at" in HTML


def test_library_forward_trial():
    S = L.update_status({"s39": {"status": "TESTING", "why": "x", "all": {"trades": 40}}},
                        {"s39": [{"r": 2.0}] * 8 + [{"r": -1.0}] * 3})
    assert S["s39"]["status"] == "TRIAL" and "forward test" in S["s39"]["why"]
    S = L.update_status({"s1": {"status": "TESTING", "why": "x", "all": {}}}, {"s1": [{"r": 2.0}] * 2 + [{"r": -1.0}] * 8})
    assert S["s1"]["status"] == "TESTING"


def test_holding_subset_and_losing_engine():
    good_hi = [{"d": f"2026-0{1 + i % 9}-1{i % 10}", "r": (1.9 if i % 2 else -1.1), "sc": 90} for i in range(40)]
    bad_all = [{"d": f"2025-0{1 + i % 9}-1{i % 10}", "r": -1.1, "sc": 60} for i in range(120)]
    c = H.classify({("dc", "CE"): good_hi + bad_all})["dc|CE"]
    assert c["status"] in ("LIVE", "TRIAL") and "score ≥ 85" in c["why"]
    c = H.classify({("dv", "PE"): bad_all})["dv|PE"]
    assert c["status"] == "TESTING" and "loses" in c["why"]
    assert '"unproven": HD.get("unproven")' in SRC and "def holding_fit" in SRC and "force=True" in SRC and '"risk_ok": False' in SRC
    assert "High score but the engine LOSES" in HTML and "too big for your rule" in HTML
