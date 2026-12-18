import server as S


def test_sl_label_unknown_status(monkeypatch):
    monkeypatch.setattr(S, "opt_quotes", lambda L: {"1": {"ltp": 15.75}})
    x = {"status": "OPEN", "token": "1", "entry": 18.45, "sl": 15.99, "targets": [23.27, 24.73, 27.64], "lot": 1}
    S._track_prem([x], "10:00", trail=True)
    assert x["status"] == "SL HIT"


def test_frontend_verdict():
    h = open("web/index.html").read()
    assert "✅ எடு மட்டும்" in h and "❌ வேண்டாம்" in h and "PE record: 32 calls 21% win" in h
