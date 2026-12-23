import server as S


def test_rise_ctx_sector_live(monkeypatch):
    from krt import fullscan as FSm
    monkeypatch.setitem(FSm.C, "live_q", {"SUNPHARMA": {"pct": 2.5}, "CIPLA": {"pct": 0.8}, "DRREDDY": {"pct": -0.2},
                                          "PGEL": {"pct": -1.2}, "DIXON": {"pct": -0.9}, "AMBER": {"pct": -0.5}})
    monkeypatch.setattr(S, "market_open", lambda t: True)          # v242: v241 needs a fresh, stamped book
    monkeypatch.setitem(FSm.C, "rising_spot", (S.FF.clock(), FSm.C["live_q"]))
    monkeypatch.setitem(S.TICK, "items", {"NIFTY": {"pct": 0.28, "stamp": str(S.FF.clock())}})
    X = S.rise_ctx(["SUNPHARMA", "PGEL", "NIFTY"])
    assert X["symsec"]["PGEL"] == "Consumption" and X["sec"]["Consumption"]["pct"] < 0
    assert X["sec"]["Pharma"]["up"] == 2 and X["sec"]["Pharma"]["n"] == 3
    assert X["nifty"] == 0.28 and X["pct"]["SUNPHARMA"] == 2.5
    assert {v["rank"] for v in X["sec"].values()} == {1, 2}


def test_frontend():
    h = open("web/index.html").read()
    assert "function rsConf(" in h and "rsConf(r,R,r.from_entry)" in h and "function rsVerdict(" in h


def test_ten_near_and_errors(monkeypatch):
    import time, pandas as pd
    from krt import ten as TN
    from krt.calls import STORE
    store = {}
    monkeypatch.setattr(STORE, "load", lambda: store)
    monkeypatch.setattr(S, "_track_prem", lambda *a, **k: False)
    t = pd.Timestamp("2026-12-16 10:40", tz="Asia/Kolkata")
    monkeypatch.setattr(S, "now_ist", lambda: t)
    idx = pd.date_range("2026-12-16 04:00", periods=80, freq="5min")
    df = pd.DataFrame({"open": 1.0, "high": 1.1, "low": 0.9, "close": 1.0, "volume": 1.0}, index=idx)
    S.WT["frames"] = {"TCS": (time.time(), df), "INFY": (time.time(), df)}
    S.TEN.update(day=None, list=[], seen={}, t=0, busy=False, err=None, runs=0)

    def boom(sym, *a, **k):
        if sym == "TCS":
            raise ValueError("bad frame")
        TN.SCAN_INFO.update(ran=["S03"], near=[{"sid": "S03", "side": "CE", "fail": "ADX 20 > 25", "ok": 5, "n": 6}])
        return [], []
    monkeypatch.setattr(TN, "scan", boom)
    S.ten_tick(force=True)
    assert "TCS" in (S.TEN["err"] or "") and S.TEN["runs"] == 1 and S.TEN["ran"]["S03"] == 1
    v = S.ten_view()
    assert v["near"][0]["symbol"] == "INFY" and v["near"][0]["fail"].startswith("ADX")


def test_ok_records_near():
    from krt import ten as TN
    ctx = {}
    assert TN._ok(ctx, "S02", "CE", [["a", True], ["b", True], ["c", False], ["d", True]]) is False
    assert ctx["near"][0]["fail"] == "c"
    assert TN._ok(ctx, "S02", "CE", [["a", True]] * 4) is True


def test_sector_surge(monkeypatch):
    from krt import fullscan as FSm
    clock = [1000.0]
    monkeypatch.setattr(S.time, "time", lambda: clock[0])
    S.SECH.update(day=None, h={}, seen={})
    q = {"SUNPHARMA": {"pct": 0.1}, "CIPLA": {"pct": 0.1}, "TCS": {"pct": 0.1}, "INFY": {"pct": 0.1}}
    monkeypatch.setitem(FSm.C, "live_q", q)
    monkeypatch.setattr(S, "market_open", lambda t: True)
    monkeypatch.setitem(FSm.C, "rising_spot", (S.FF.clock(), q))
    S.rise_ctx([])
    clock[0] += 600
    q["SUNPHARMA"]["pct"], q["CIPLA"]["pct"] = 0.9, 0.7
    X = S.rise_ctx(["SUNPHARMA"])
    assert X["sec"]["Pharma"]["surge"] == "UP" and X["sec"]["Pharma"]["move10"] == 0.7
    assert "surge" not in X["sec"]["IT"]
