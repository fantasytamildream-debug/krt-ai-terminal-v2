"""V10 tests — Angel per-minute candle limiter, History P/L kinds, Swing off."""
import threading
import time

from krt import angel_api as AA
from krt import fullscan as FS


def test_candle_limiter_waits_when_window_full(monkeypatch):
    """v225: a full window never parks a worker — the call is refused at once (caller retries next cycle)."""
    import pytest
    ag = AA.Angel.__new__(AA.Angel)
    ag._lk = threading.Lock()
    ag.CANDLE_PER_MIN = 3
    for _ in range(3):
        ag._lane("candle").next_start = 0
        ag._candle_slot()
    ag._lane("candle").next_start = 0
    with pytest.raises(RuntimeError):
        ag._candle_slot()
    assert ag._lane("candle").deferred == 1


def test_rate_error_backoff_escalates(monkeypatch):
    """v225: a rate-limit answer pauses that endpoint (15 s candle, doubling) and is never retried at once."""
    import pytest
    ag = AA.Angel.__new__(AA.Angel)
    ag._lk = threading.Lock()
    ag.ensure = lambda: None
    ag.api = object()
    def fn():
        raise Exception("Couldn't parse the JSON response received from the server: b'Access denied because of exceeding access rate'")
    with pytest.raises(RuntimeError):
        ag._call(fn, kind="candle")
    assert ag.rate_hits == 1 and ag.blocks_by == {"candle": 1} and ag.paused("candle") >= 14
    ag._block("candle")
    assert ag.paused("candle") >= 29                   # repeated block → longer pause


def test_swing_off():
    assert FS.SWING_ON is True          # v241: swing back on (14:30–15:25 window)


def test_history_summary_has_new_kinds(monkeypatch):
    from krt import calls as CL
    src = open(CL.__file__, encoding="utf-8").read()
    assert 'sorted({c["kind"] for c in allc}' in src


def test_exit_alerts_once_and_no_spam_on_first_sight():
    import pandas as pd
    from krt import ai
    from tests.test_v9 import FakeStore
    now = pd.Timestamp("2026-11-04 11:00")
    c = {"id": "x", "date": "2026-11-04", "symbol": "NIFTY", "strike": 23900, "side": "PE", "status": "T1 HIT", "hits": ["T1 04-11 10:58"],
         "pnl_lot": 1900, "source": "V4"}
    st, sent = FakeStore({"x": c}), []
    lk = threading.Lock()
    assert ai.exit_alerts(st, lk, now, lambda t, k: sent.append(t)) == 0 and not sent      # முதல் பார்வை → alert இல்லை
    c["hits"].append("T2 04-11 11:05"); c["status"] = "T2 HIT"
    ai.exit_alerts(st, lk, now, lambda t, k: sent.append(t))
    assert len(sent) == 1 and "T2 HIT" in sent[0]
    c.update(status="TRAIL SL", exit=250, pnl_lot=1800)
    ai.exit_alerts(st, lk, now, lambda t, k: sent.append(t))
    ai.exit_alerts(st, lk, now, lambda t, k: sent.append(t))
    assert len(sent) == 2 and "TRAIL SL" in sent[1]                                      # ஒருமுறை மட்டும்


def test_login_storm_single_login_and_retry(monkeypatch):
    """Server restart: 10 threads ஒரே நேரத்தில் → ஒரே login. முதல் login rate error → backoff retry → success."""
    calls = {"n": 0}

    def fake_login():
        calls["n"] += 1
        time.sleep(0.05)
        if calls["n"] == 1:
            raise Exception("Couldn't parse the JSON response received from the server: b'Access denied because of exceeding access rate'")
        return object(), {}
    monkeypatch.setattr(AA, "angel_login", fake_login)
    real_sleep = time.sleep
    monkeypatch.setattr(AA.time, "sleep", lambda s: real_sleep(min(s, 0.01)))
    ag = AA.Angel()
    errs = []

    def run():
        try:
            ag.ensure()
        except Exception as e:
            errs.append(e)
    th = [threading.Thread(target=run) for _ in range(10)]
    [t.start() for t in th]
    [t.join() for t in th]
    assert not errs and calls["n"] == 2 and ag.api is not None        # 1 fail + 1 success — 10 login இல்லை


def test_login_failure_is_runtime_error(monkeypatch):
    monkeypatch.setattr(AA, "angel_login", lambda: (_ for _ in ()).throw(Exception("Invalid totp")))
    ag = AA.Angel()
    try:
        ag.ensure()
        assert False
    except RuntimeError as e:
        assert "Invalid totp" in str(e)                                 # candles() இதை catch பண்ணும் → scan crash இல்லை


def test_session_weekend_falls_back_to_friday():
    import pandas as pd
    sess, live, _ = FS._session(None, pd.Timestamp("2026-11-08 16:00"))      # Sunday, quote இல்லை
    assert str(sess.date()) == "2026-11-06" and not live
    sess, _, _ = FS._session({"exchFeedTime": "06-Nov-2026 15:30:00"}, pd.Timestamp("2026-11-08 16:00"))
    assert str(sess.date()) == "2026-11-06"


def test_daily_levels_saved_every_40(monkeypatch):
    import pandas as pd
    saves = []
    monkeypatch.setattr(FS, "_save_bars", lambda: saves.append(len(FS.C.get("bars") or {})))
    FS.C.update(session=None, levels={}, avgvol={}, swings={}, nifty_daily=None, feat={}, bars={}, first_seen={})
    idx = pd.bdate_range(end="2026-11-06", periods=60)
    df = pd.DataFrame({"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0, "volume": 1e6}, index=idx)

    class Ag:
        def candles(self, *a):
            return df.copy()
    names = [f"S{i}" for i in range(100)]
    FS.ensure_daily(Ag(), {"eq": {n: n for n in names}}, names, pd.Timestamp("2026-11-06"), lambda m: None)
    assert saves == [20, 40, 60, 80, 100] and len(FS.C["bars"]) == 100            # v225: + the tail save                   # இடையிலேயே save ஆகுது
