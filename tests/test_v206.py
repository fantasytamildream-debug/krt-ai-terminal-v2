import pandas as pd
import server as S


def test_lots_surge(monkeypatch):
    sent = []
    import krt.notify as N
    monkeypatch.setattr(N, "both", lambda *a, **k: sent.append(a[0]))
    monkeypatch.setattr(S, "_riser_watch", S._riser_watch)
    from krt import worldtop as W, bigvol as BV
    monkeypatch.setitem(W.STATE, "qual_now", [{"token": "9", "plan": {"sl": 9, "targets": [12]}, "symbol": "TCS", "side": "CE", "strike": 4000, "lot": 100, "exch": "NFO"}])
    monkeypatch.setitem(W.STATE, "watch", [])
    monkeypatch.setitem(W.STATE, "picks", [])
    monkeypatch.setattr(BV, "FEED", {})
    monkeypatch.setattr(BV, "EARLY", {})
    monkeypatch.setitem(S.STATE, "full", {})
    monkeypatch.setitem(S.APC, "d", {})
    S.RW0.update(day=None)
    t0 = pd.Timestamp("2026-12-18 10:00")
    vol, px = [0.0], [10.0]

    def q(_):
        return {"9": {"ltp": px[0], "vol": vol[0]}}
    monkeypatch.setattr(S, "opt_quotes", q)
    out = None
    for i in range(0, 25 * 60, 20):                    # 25 min of quiet trading: ~1 lot / 20 s
        vol[0] += 100
        out = S._riser_watch(t0 + pd.Timedelta(seconds=i))
    assert out[0]["lots_x"] is not None and out[0]["lots_x"] < 2 and not sent
    for i in range(25 * 60, 29 * 60, 20):              # burst: 20 lots / 20 s, premium +3 %
        vol[0] += 2000
        px[0] = round(px[0] * 1.002, 3)
        out = S._riser_watch(t0 + pd.Timedelta(seconds=i))
    assert out[0]["lots_x"] >= 3 and sent and "பெரிய LOTS" in sent[0]
    assert "9" in S.RW0["early"] and S.RW0["early"]["9"]["lots_x"] >= 3


def test_frontend():
    h = open("web/index.html").read()
    assert "function earlyBox(" in h and "🎰 JACKPOT SETUP" in h and "volume குறைவு" in h and "MCX direction data இல்லை" in h


def test_movers(monkeypatch):
    from krt import fullscan as FSm
    S.MOVC.update(t=0, d=None)
    monkeypatch.setitem(FSm.C, "live_q", {"BSE": {"ltp": 4260, "pct": 7.77, "vol_ratio": 4.1}, "SUNPHARMA": {"ltp": 2162, "pct": 4.2, "vol_ratio": 3.0},
                                          "WAAREEENER": {"ltp": 2137, "pct": -7.5, "vol_ratio": 1.2}, "TCS": {"ltp": 3000, "pct": 0.1, "vol_ratio": 0.9}})
    monkeypatch.setitem(FSm.C, "hl52", {"SUNPHARMA": (2165, 1500), "WAAREEENER": (3500, 2140)})
    M = S.movers_now()
    assert M["up"][0]["symbol"] == "BSE" and M["dn"][0]["symbol"] == "WAAREEENER"
    assert "VS4.1" in M["tags"]["BSE"] and "H52" in M["tags"]["SUNPHARMA"] and "L52" in M["tags"]["WAAREEENER"]
    assert "G1" in M["tags"]["BSE"]
