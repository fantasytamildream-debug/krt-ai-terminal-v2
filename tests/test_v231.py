import os
import sys
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import server as S  # noqa: E402

H = open(os.path.join(os.path.dirname(__file__), "..", "web", "index.html"), encoding="utf-8").read()


def _frame(prev_close, today_path):
    t = S.now_ist().floor("5min").tz_localize(None) if S.now_ist().tzinfo else S.now_ist().floor("5min")
    n = len(today_path)
    idx_today = pd.date_range(end=t - pd.Timedelta(minutes=5), periods=n, freq="5min")
    idx_prev = pd.date_range(end=idx_today[0] - pd.Timedelta(days=1), periods=30, freq="5min")
    close = np.r_[np.full(30, prev_close), today_path]
    vol = np.r_[np.full(30, 100.0), np.full(n - 2, 100.0), [300.0, 300.0]]
    df = pd.DataFrame({"open": close, "high": close * 1.001, "low": close * 0.999, "close": close, "volume": vol}, index=idx_prev.append(idx_today))
    return {"5M": df, "has_vol": True}


def _run(monkeypatch, prev, path):
    from krt import commodity as CM
    S.MCXBM.clear()
    monkeypatch.setattr(CM, "FR", {"NATURALGAS": (None, _frame(prev, path))})
    return S.mcx_big_moves()


def test_drop_on_up_day_is_dip_not_crash(monkeypatch):
    path = list(np.linspace(100, 102.5, 28)) + [102.5, 101.9]      # day ≈ +1.9 %, last 10 min −0.6 %
    r = _run(monkeypatch, 100.0, path)
    assert r, "no move detected"
    assert r[0]["side"] == "CRASH" and r[0]["real"] is False and r[0]["kind"] == "DIP" and r[0]["day"] > 1


def test_drop_on_red_day_is_real_crash(monkeypatch):
    path = list(np.linspace(100, 99.6, 28)) + [99.6, 98.9]
    r = _run(monkeypatch, 100.0, path)
    assert r, "no move detected"
    assert r[0]["real"] is True and r[0]["kind"] == "CRASH" and r[0]["day"] < 0


def test_frontend_short_flash_and_no_contradiction():
    assert "PG_FLASH_MS=20000" in H and "PG_BAN_MS=180000" in H
    assert "ease-in-out infinite" not in H[H.index("body.pg-danger::before"):H.index("#pgBanner{")]
    assert "function pgBlock(sym,up)" in H and "const pb=typeof pgBlock" in H
    assert 'if(typeof pgBlock==="function"&&pgBlock(a.symbol,a.side!=="PE")) continue;' in H
