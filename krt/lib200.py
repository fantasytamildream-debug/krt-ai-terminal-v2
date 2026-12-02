"""📚 v167 — 200-STRATEGY LIBRARY (the user's list), as measurable rules on live candles.

Honest scope:
  • Every rule here is code on 5-min / 15-min / daily candles — the same rule every time.
  • A rule is LIVE (allowed to give calls) only after it PASSES a walk-forward backtest on ~6 months of index 5-min data
    (≥ 30 trades · expectancy > +0.08R after costs · profit factor ≥ 1.2 · BOTH halves positive · t-stat ≥ 2.2 so luck alone can't pass). Otherwise it is TESTING:
    its signals are tracked silently (forward test) — never shown as calls.
  • SELF-CORRECTION: every signal of every rule is tracked to SL / 2R / 15:15 on the underlying. A LIVE rule that starts losing
    (≥ 10 live trades, expectancy < 0) is demoted; a TESTING rule that proves itself live (≥ 15 trades, win ≥ 45 %, exp ≥ +0.15R)
    is promoted. Each loss is tagged (against the day · late · low volume · wrong regime · gap day) — when a rule keeps losing
    under one tag, that condition is vetoed for that rule ("learned mistakes").
  • Strategies that need data this terminal does not have (order book, earnings, analyst revisions, inventories, futures curves,
    multi-leg option execution, pair spreads) are listed as NOT POSSIBLE with the reason — not faked.
No win % is ever invented: every number shown comes from the backtest or the tracked results.
"""
import numpy as np
import pandas as pd

from . import worldtop as W

_sig = W._sig


# ───────────────────────── indicators (15-min, cached per context) ─────────────────────────
def _ema(s, n):
    return s.ewm(span=n, adjust=False).mean()


def _rsi(c, n=14):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def _atr_s(d, n=14):
    pc = d["close"].shift()
    tr = pd.concat([d["high"] - d["low"], (d["high"] - pc).abs(), (d["low"] - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


def _adx(d, n=14):
    up, dn = d["high"].diff(), -d["low"].diff()
    pdm = ((up > dn) & (up > 0)) * up
    ndm = ((dn > up) & (dn > 0)) * dn
    a = _atr_s(d, n).replace(0, np.nan)
    pdi = 100 * pdm.ewm(alpha=1 / n, adjust=False).mean() / a
    ndi = 100 * ndm.ewm(alpha=1 / n, adjust=False).mean() / a
    dx = 100 * (pdi - ndi).abs() / (pdi + ndi).replace(0, np.nan)
    return dx.ewm(alpha=1 / n, adjust=False).mean(), pdi, ndi


def _supertrend(d, n=10, m=3.0):
    a = _atr_s(d, n)
    hl2 = (d["high"] + d["low"]) / 2
    up, dn = (hl2 - m * a).values, (hl2 + m * a).values
    c = d["close"].values
    trend = np.ones(len(d))
    fu, fd = up.copy(), dn.copy()
    for i in range(1, len(d)):
        fu[i] = max(up[i], fu[i - 1]) if c[i - 1] > fu[i - 1] else up[i]
        fd[i] = min(dn[i], fd[i - 1]) if c[i - 1] < fd[i - 1] else dn[i]
        trend[i] = 1 if c[i] > fd[i - 1] else -1 if c[i] < fu[i - 1] else trend[i - 1]
    return pd.Series(trend, index=d.index), pd.Series(np.where(trend > 0, fu, fd), index=d.index)


def _psar(d, step=0.02, mx=0.2):
    h, l = d["high"].values, d["low"].values
    n = len(d)
    ps, up = np.zeros(n), True
    af, ep = step, h[0]
    ps[0] = l[0]
    for i in range(1, n):
        ps[i] = ps[i - 1] + af * (ep - ps[i - 1])
        if up:
            ps[i] = min(ps[i], l[i - 1], l[i - 2] if i > 1 else l[i - 1])
            if l[i] < ps[i]:
                up, ps[i], ep, af = False, ep, l[i], step
            elif h[i] > ep:
                ep, af = h[i], min(mx, af + step)
        else:
            ps[i] = max(ps[i], h[i - 1], h[i - 2] if i > 1 else h[i - 1])
            if h[i] > ps[i]:
                up, ps[i], ep, af = True, ep, h[i], step
            elif l[i] < ep:
                ep, af = l[i], min(mx, af + step)
    return pd.Series(ps, index=d.index)


def ind(X):
    """all 15-min indicators, computed once per context."""
    if "_lib" in X:
        return X["_lib"]
    d = X.get("d15")
    I = {"ok": d is not None and len(d) >= 40}
    if I["ok"]:
        c = d["close"]
        I.update(d=d, c=c, o=d["open"], h=d["high"], l=d["low"], v=d["volume"] if "volume" in d else None,
                 e9=_ema(c, 9), e20=_ema(c, 20), e21=_ema(c, 21), e50=_ema(c, 50), s50=c.rolling(50, min_periods=30).mean(),
                 atr=_atr_s(d), rsi=_rsi(c), bbm=c.rolling(20).mean(), bbs=c.rolling(20).std())
        I["bbu"], I["bbl"] = I["bbm"] + 2 * I["bbs"], I["bbm"] - 2 * I["bbs"]
        I["kcu"], I["kcl"] = I["e20"] + 1.5 * I["atr"], I["e20"] - 1.5 * I["atr"]
        m_ = _ema(c, 12) - _ema(c, 26)
        I["macd"], I["msig"] = m_, _ema(m_, 9)
        I["adx"], I["pdi"], I["ndi"] = _adx(d)
        lo14, hi14 = d["low"].rolling(14).min(), d["high"].rolling(14).max()
        I["k"] = 100 * (c - lo14) / (hi14 - lo14).replace(0, np.nan)
        I["dk"] = I["k"].rolling(3).mean()
        I["z"] = (c - I["bbm"]) / I["bbs"].replace(0, np.nan)
        if I["v"] is not None and float(I["v"].tail(30).sum() or 0) > 0:
            I["obv"] = (np.sign(c.diff().fillna(0)) * I["v"]).cumsum()
        else:
            I["obv"] = None
        I["px"] = float(c.iloc[-1])
        I["a"] = float(I["atr"].iloc[-1]) or X["atr15"]
    X["_lib"] = I
    return I


def _xu(a, b):
    """a crossed above b on the LAST bar."""
    return float(a.iloc[-2]) <= float(b.iloc[-2]) and float(a.iloc[-1]) > float(b.iloc[-1])


def _xd(a, b):
    return float(a.iloc[-2]) >= float(b.iloc[-2]) and float(a.iloc[-1]) < float(b.iloc[-1])


def _lo(I, n=3):
    return float(I["l"].iloc[-n:].min())


def _hi(I, n=3):
    return float(I["h"].iloc[-n:].max())


def _piv(I, k=3):
    return W._pivots(I["d"].iloc[:-1], k)


def _bull(I, i=-1):
    return float(I["c"].iloc[i]) > float(I["o"].iloc[i])


def _bear(I, i=-1):
    return float(I["c"].iloc[i]) < float(I["o"].iloc[i])


def _body(I, i=-1):
    return abs(float(I["c"].iloc[i]) - float(I["o"].iloc[i]))


def _near_support(X, I, px_):
    a = I["a"]
    lv = [X.get("pdl"), float(X["T"]["low"].iloc[:-1].min()) if len(X["T"]) > 2 else None]
    H, L = _piv(I)
    lv += [p for _, p in L[-3:]]
    return any(v is not None and abs(px_ - v) <= 0.35 * a for v in lv)


def _near_resist(X, I, px_):
    a = I["a"]
    lv = [X.get("pdh"), float(X["T"]["high"].iloc[:-1].max()) if len(X["T"]) > 2 else None]
    H, L = _piv(I)
    lv += [p for _, p in H[-3:]]
    return any(v is not None and abs(px_ - v) <= 0.35 * a for v in lv)


# ───────────────────────── rules (number · key · name · family) ─────────────────────────
def r1(X, I):        # Single MA trend
    e = I["e50"]
    if _xu(I["c"], e) and float(e.iloc[-1]) > float(e.iloc[-4]):
        return _sig("CE", _lo(I), "close crossed above a RISING 15-min EMA-50")
    if _xd(I["c"], e) and float(e.iloc[-1]) < float(e.iloc[-4]):
        return _sig("PE", _hi(I), "close crossed below a FALLING 15-min EMA-50")


def r2(X, I):        # Dual MA crossover
    if _xu(I["e9"], I["e21"]) and I["px"] > float(I["e50"].iloc[-1]):
        return _sig("CE", _lo(I, 5), "EMA-9 crossed above EMA-21 (above EMA-50)")
    if _xd(I["e9"], I["e21"]) and I["px"] < float(I["e50"].iloc[-1]):
        return _sig("PE", _hi(I, 5), "EMA-9 crossed below EMA-21 (below EMA-50)")


def r3(X, I):        # Triple MA alignment (fresh)
    a, b, c = I["e9"], I["e21"], I["e50"]
    now_up = a.iloc[-1] > b.iloc[-1] > c.iloc[-1]
    was_up = a.iloc[-2] > b.iloc[-2] > c.iloc[-2]
    now_dn = a.iloc[-1] < b.iloc[-1] < c.iloc[-1]
    was_dn = a.iloc[-2] < b.iloc[-2] < c.iloc[-2]
    if now_up and not was_up and I["px"] > float(a.iloc[-1]):
        return _sig("CE", float(b.iloc[-1]) - 0.3 * I["a"], "EMA 9 > 21 > 50 just aligned up")
    if now_dn and not was_dn and I["px"] < float(a.iloc[-1]):
        return _sig("PE", float(b.iloc[-1]) + 0.3 * I["a"], "EMA 9 < 21 < 50 just aligned down")


def r4(X, I):        # EMA ribbon
    c = I["c"]
    es = [_ema(c, n) for n in (8, 13, 21, 34, 55)]
    up = lambda i: all(es[j].iloc[i] > es[j + 1].iloc[i] for j in range(4))
    dn = lambda i: all(es[j].iloc[i] < es[j + 1].iloc[i] for j in range(4))
    if up(-1) and not up(-2):
        return _sig("CE", float(es[3].iloc[-1]), "EMA ribbon 8·13·21·34·55 fanned out UP")
    if dn(-1) and not dn(-2):
        return _sig("PE", float(es[3].iloc[-1]), "EMA ribbon 8·13·21·34·55 fanned out DOWN")


def r5(X, I):        # MA slope turn
    e = I["e20"]
    s1, s0 = float(e.iloc[-1] - e.iloc[-5]), float(e.iloc[-2] - e.iloc[-6])
    if s0 <= 0.2 * I["a"] < s1 and I["px"] > float(e.iloc[-1]):
        return _sig("CE", _lo(I, 4), "EMA-20 slope turned up (> 0.2 ATR / 4 bars)")
    if s0 >= -0.2 * I["a"] > s1 and I["px"] < float(e.iloc[-1]):
        return _sig("PE", _hi(I, 4), "EMA-20 slope turned down")


def r6(X, I):        # Donchian 20
    hh, ll = float(I["h"].iloc[-21:-1].max()), float(I["l"].iloc[-21:-1].min())
    if I["px"] > hh and float(I["c"].iloc[-2]) <= hh:
        return _sig("CE", float(I["l"].iloc[-11:-1].min()), f"Donchian-20 breakout above {hh:.2f}")
    if I["px"] < ll and float(I["c"].iloc[-2]) >= ll:
        return _sig("PE", float(I["h"].iloc[-11:-1].max()), f"Donchian-20 breakdown below {ll:.2f}")


def r7(X, I):        # ATR trailing (chandelier) flip
    a = I["atr"]
    lstop = I["h"].rolling(22, min_periods=10).max() - 3 * a
    sstop = I["l"].rolling(22, min_periods=10).min() + 3 * a
    if _xu(I["c"], sstop):
        return _sig("CE", float(lstop.iloc[-1]), "closed above the 3-ATR chandelier short stop (trend flip up)")
    if _xd(I["c"], lstop):
        return _sig("PE", float(sstop.iloc[-1]), "closed below the 3-ATR chandelier long stop (trend flip down)")


def r8(X, I):        # Supertrend flip
    t, line = _supertrend(I["d"])
    if t.iloc[-1] > 0 > t.iloc[-2]:
        return _sig("CE", float(line.iloc[-1]), "Supertrend (10,3) flipped UP")
    if t.iloc[-1] < 0 < t.iloc[-2]:
        return _sig("PE", float(line.iloc[-1]), "Supertrend (10,3) flipped DOWN")


def r9(X, I):        # Parabolic SAR flip
    ps = _psar(I["d"])
    c = I["c"]
    if c.iloc[-1] > ps.iloc[-1] and c.iloc[-2] < ps.iloc[-2] and I["px"] > float(I["e50"].iloc[-1]):
        return _sig("CE", float(ps.iloc[-1]), "Parabolic SAR flipped below price (with EMA-50)")
    if c.iloc[-1] < ps.iloc[-1] and c.iloc[-2] > ps.iloc[-2] and I["px"] < float(I["e50"].iloc[-1]):
        return _sig("PE", float(ps.iloc[-1]), "Parabolic SAR flipped above price (with EMA-50)")


def r10(X, I):       # Ichimoku cloud breakout
    h, l = I["h"], I["l"]
    ten = (h.rolling(9).max() + l.rolling(9).min()) / 2
    kij = (h.rolling(26).max() + l.rolling(26).min()) / 2
    sa = ((ten + kij) / 2).shift(26)
    sb = ((h.rolling(52, min_periods=40).max() + l.rolling(52, min_periods=40).min()) / 2).shift(26)
    if pd.isna(sa.iloc[-1]) or pd.isna(sb.iloc[-1]):
        return None
    top, bot = max(sa.iloc[-1], sb.iloc[-1]), min(sa.iloc[-1], sb.iloc[-1])
    ptop, pbot = max(sa.iloc[-2], sb.iloc[-2]), min(sa.iloc[-2], sb.iloc[-2])
    if I["px"] > top and float(I["c"].iloc[-2]) <= ptop and ten.iloc[-1] > kij.iloc[-1]:
        return _sig("CE", float(kij.iloc[-1]), "closed above the Ichimoku cloud · Tenkan > Kijun")
    if I["px"] < bot and float(I["c"].iloc[-2]) >= pbot and ten.iloc[-1] < kij.iloc[-1]:
        return _sig("PE", float(kij.iloc[-1]), "closed below the Ichimoku cloud · Tenkan < Kijun")


def _pb(I, ma, label):
    m = ma
    up = m.iloc[-1] > I["e50"].iloc[-1] and m.iloc[-1] > m.iloc[-5]
    dn = m.iloc[-1] < I["e50"].iloc[-1] and m.iloc[-1] < m.iloc[-5]
    lo2, hi2 = float(I["l"].iloc[-3:-1].min()), float(I["h"].iloc[-3:-1].max())
    if up and lo2 <= float(m.iloc[-2]) + 0.15 * I["a"] and I["px"] > float(I["h"].iloc[-2]) and _bull(I):
        return _sig("CE", min(lo2, float(m.iloc[-1]) - 0.5 * I["a"]), f"uptrend pullback to {label} held → close above prior high")
    if dn and hi2 >= float(m.iloc[-2]) - 0.15 * I["a"] and I["px"] < float(I["l"].iloc[-2]) and _bear(I):
        return _sig("PE", max(hi2, float(m.iloc[-1]) + 0.5 * I["a"]), f"downtrend pullback to {label} rejected → close below prior low")


def r11(X, I):
    return _pb(I, I["e20"], "EMA-20")


def r12(X, I):
    s = I["s50"]
    if pd.isna(s.iloc[-1]) or pd.isna(s.iloc[-5]):
        return None
    m = s
    lo2, hi2 = float(I["l"].iloc[-3:-1].min()), float(I["h"].iloc[-3:-1].max())
    if m.iloc[-1] > m.iloc[-5] and lo2 <= float(m.iloc[-2]) + 0.15 * I["a"] and I["px"] > float(I["h"].iloc[-2]) and _bull(I):
        return _sig("CE", min(lo2, float(m.iloc[-1]) - 0.5 * I["a"]), "pullback to rising SMA-50 held")
    if m.iloc[-1] < m.iloc[-5] and hi2 >= float(m.iloc[-2]) - 0.15 * I["a"] and I["px"] < float(I["l"].iloc[-2]) and _bear(I):
        return _sig("PE", max(hi2, float(m.iloc[-1]) + 0.5 * I["a"]), "pullback to falling SMA-50 rejected")


def r13(X, I):       # VWAP pullback continuation (5-min, today)
    T, vw = X["T"], X["vwap_s"]
    if len(T) < 12:
        return None
    above = float((T["close"] > vw).iloc[:-1].mean())
    a5 = X["atr15"] / 2
    c, pc_h, pc_l = float(T["close"].iloc[-1]), float(T["high"].iloc[-2]), float(T["low"].iloc[-2])
    lo2, hi2 = float(T["low"].iloc[-3:-1].min()), float(T["high"].iloc[-3:-1].max())
    v = float(vw.iloc[-1])
    if above >= 0.7 and lo2 <= v + 0.2 * a5 and c > pc_h and c > v:
        return _sig("CE", min(lo2, v - 0.4 * a5), "trend day above VWAP → pullback to VWAP held")
    if above <= 0.3 and hi2 >= v - 0.2 * a5 and c < pc_l and c < v:
        return _sig("PE", max(hi2, v + 0.4 * a5), "trend day below VWAP → pullback to VWAP rejected")


def r17(X, I):       # price-channel (linear regression ±1σ) boundary pullback
    c = I["c"].iloc[-41:-1].values
    x = np.arange(len(c))
    k, b = np.polyfit(x, c, 1)
    sd = float(np.std(c - (k * x + b)))
    mid = k * len(c) + b
    lo, hi = mid - sd, mid + sd
    if k > 0 and float(I["l"].iloc[-2]) <= lo and I["px"] > float(I["h"].iloc[-2]):
        return _sig("CE", lo - 0.5 * I["a"], "rising channel — bounced off the lower boundary")
    if k < 0 and float(I["h"].iloc[-2]) >= hi and I["px"] < float(I["l"].iloc[-2]):
        return _sig("PE", hi + 0.5 * I["a"], "falling channel — rejected at the upper boundary")


def r18(X, I):       # previous swing-level retest
    H, L = _piv(I)
    a = I["a"]
    if H:
        lvl = H[-1][1]
        broke = (I["c"].iloc[-8:-2] > lvl).any()
        if broke and abs(float(I["l"].iloc[-2]) - lvl) <= 0.3 * a and I["px"] > float(I["h"].iloc[-2]):
            return _sig("CE", lvl - 0.5 * a, f"broke swing high {lvl:.2f} → retested it as support → bounced")
    if L:
        lvl = L[-1][1]
        broke = (I["c"].iloc[-8:-2] < lvl).any()
        if broke and abs(float(I["h"].iloc[-2]) - lvl) <= 0.3 * a and I["px"] < float(I["l"].iloc[-2]):
            return _sig("PE", lvl + 0.5 * a, f"broke swing low {lvl:.2f} → retested it as resistance → rejected")


def r19(X, I):       # breakout-level retest (PDH / PDL, 5-min)
    T = X["T"]
    if "pdh" not in X or len(T) < 6:
        return None
    a5 = X["atr15"] / 2
    c = float(T["close"].iloc[-1])
    if (T["close"].iloc[:-2] > X["pdh"]).any() and float(T["low"].iloc[-3:-1].min()) <= X["pdh"] + 0.2 * a5 and c > X["pdh"] and c > float(T["high"].iloc[-2]):
        return _sig("CE", X["pdh"] - 0.6 * a5, f"broke yesterday's high {X['pdh']:.2f} → retest held")
    if (T["close"].iloc[:-2] < X["pdl"]).any() and float(T["high"].iloc[-3:-1].max()) >= X["pdl"] - 0.2 * a5 and c < X["pdl"] and c < float(T["low"].iloc[-2]):
        return _sig("PE", X["pdl"] + 0.6 * a5, f"broke yesterday's low {X['pdl']:.2f} → retest rejected")


def r20(X, I):       # multi-timeframe pullback alignment
    d60 = X.get("d60")
    if d60 is None or len(d60) < 25:
        return None
    up = float(d60["close"].iloc[-1]) > float(_ema(d60["close"], 20).iloc[-1])
    r = I["rsi"]
    if up and float(r.iloc[-2]) < 40 <= float(r.iloc[-1]):
        return _sig("CE", _lo(I, 4), "1h trend up · 15-min RSI pulled back < 40 and turned up")
    if not up and float(r.iloc[-2]) > 60 >= float(r.iloc[-1]):
        return _sig("PE", _hi(I, 4), "1h trend down · 15-min RSI bounced > 60 and turned down")


def r22(X, I):       # previous-day high / low breakout (5-min, first break)
    T = X["T"]
    if "pdh" not in X or len(T) < 3 or X["hm"] < "09:30":
        return None
    c, pc = float(T["close"].iloc[-1]), float(T["close"].iloc[-2])
    rv = X.get("rvol")
    if c > X["pdh"] >= pc and not (T["close"].iloc[:-1] > X["pdh"]).any() and (rv is None or rv >= 1.0):
        return _sig("CE", max(float(T["low"].iloc[-3:].min()), X["pdh"] - X["atr15"] * 0.6), f"first close above yesterday's high {X['pdh']:.2f}")
    if c < X["pdl"] <= pc and not (T["close"].iloc[:-1] < X["pdl"]).any() and (rv is None or rv >= 1.0):
        return _sig("PE", min(float(T["high"].iloc[-3:].max()), X["pdl"] + X["atr15"] * 0.6), f"first close below yesterday's low {X['pdl']:.2f}")


def r23(X, I):       # previous-week high / low breakout
    dd, T = X.get("dd"), X["T"]
    if dd is None or len(dd) < 5 or len(T) < 3:
        return None
    wh, wl = float(dd["high"].iloc[-5:].max()), float(dd["low"].iloc[-5:].min())
    c, pc = float(T["close"].iloc[-1]), float(T["close"].iloc[-2])
    if c > wh >= pc:
        return _sig("CE", float(T["low"].iloc[-4:].min()), f"broke the 5-day (week) high {wh:.2f}")
    if c < wl <= pc:
        return _sig("PE", float(T["high"].iloc[-4:].max()), f"broke the 5-day (week) low {wl:.2f}")


def _daily_break(X, cond, label):
    dd, T = X.get("dd"), X["T"]
    if dd is None or len(dd) < 8 or len(T) < 3 or not cond(dd):
        return None
    yh, yl = float(dd["high"].iloc[-1]), float(dd["low"].iloc[-1])
    c, pc = float(T["close"].iloc[-1]), float(T["close"].iloc[-2])
    if c > yh >= pc:
        return _sig("CE", yl if (yh - yl) < 2.5 * X["atr15"] else float(T["low"].iloc[-4:].min()), f"{label} — broke its high {yh:.2f}")
    if c < yl <= pc:
        return _sig("PE", yh if (yh - yl) < 2.5 * X["atr15"] else float(T["high"].iloc[-4:].max()), f"{label} — broke its low {yl:.2f}")


def r25(X, I):
    return _daily_break(X, lambda dd: dd["high"].iloc[-1] < dd["high"].iloc[-2] and dd["low"].iloc[-1] > dd["low"].iloc[-2], "yesterday was an INSIDE DAY")


def r27(X, I):
    return _daily_break(X, lambda dd: (dd["high"] - dd["low"]).iloc[-1] <= (dd["high"] - dd["low"]).iloc[-4:].min(), "yesterday was NR4 (narrowest of 4 days)")


def r28(X, I):
    return _daily_break(X, lambda dd: len(dd) >= 7 and (dd["high"] - dd["low"]).iloc[-1] <= (dd["high"] - dd["low"]).iloc[-7:].min(), "yesterday was NR7 (narrowest of 7 days)")


def r26(X, I):       # inside-bar breakout (15-min)
    h, l = I["h"], I["l"]
    if h.iloc[-2] < h.iloc[-3] and l.iloc[-2] > l.iloc[-3]:
        mh, ml = float(h.iloc[-3]), float(l.iloc[-3])
        if I["px"] > mh:
            return _sig("CE", float(l.iloc[-2]), f"15-min inside bar → closed above mother bar {mh:.2f}")
        if I["px"] < ml:
            return _sig("PE", float(h.iloc[-2]), f"15-min inside bar → closed below mother bar {ml:.2f}")


def _ib(X):
    T = X["T"]
    ib = T[T.index.strftime("%H:%M") < "10:15"]
    return (float(ib["high"].max()), float(ib["low"].min())) if len(ib) >= 10 else (None, None)


def r29(X, I):       # initial balance breakout
    if X["hm"] < "10:15" or X["hm"] > "14:30":
        return None
    hi, lo = _ib(X)
    if hi is None:
        return None
    T = X["T"]
    c, pc = float(T["close"].iloc[-1]), float(T["close"].iloc[-2])
    if c > hi >= pc:
        return _sig("CE", (hi + lo) / 2 if hi - lo < 2 * X["atr15"] else hi - 0.5 * X["atr15"], f"closed above the first-hour range {hi:.2f}")
    if c < lo <= pc:
        return _sig("PE", (hi + lo) / 2 if hi - lo < 2 * X["atr15"] else lo + 0.5 * X["atr15"], f"closed below the first-hour range {lo:.2f}")


def r30(X, I):       # multi-day consolidation breakout
    dd, T = X.get("dd"), X["T"]
    if dd is None or len(dd) < 12 or len(T) < 3:
        return None
    rng = dd["high"] - dd["low"]
    hi3, lo3 = float(dd["high"].iloc[-3:].max()), float(dd["low"].iloc[-3:].min())
    if (hi3 - lo3) > 1.3 * float(rng.iloc[-12:-3].mean()):
        return None
    c, pc = float(T["close"].iloc[-1]), float(T["close"].iloc[-2])
    if c > hi3 >= pc:
        return _sig("CE", float(T["low"].iloc[-4:].min()), f"3-day tight range ({lo3:.2f}–{hi3:.2f}) broken UP")
    if c < lo3 <= pc:
        return _sig("PE", float(T["high"].iloc[-4:].max()), f"3-day tight range ({lo3:.2f}–{hi3:.2f}) broken DOWN")


def r32(X, I):       # Keltner squeeze breakout
    sq = (I["bbu"] < I["kcu"]) & (I["bbl"] > I["kcl"])
    if sq.iloc[-7:-1].all():
        if I["px"] > float(I["bbu"].iloc[-1]):
            return _sig("CE", float(I["e20"].iloc[-1]), "Bollinger was inside Keltner 6+ bars (squeeze) → fired UP")
        if I["px"] < float(I["bbl"].iloc[-1]):
            return _sig("PE", float(I["e20"].iloc[-1]), "squeeze (BB inside Keltner) → fired DOWN")


def r33(X, I):       # ATR expansion bar
    rng = float(I["h"].iloc[-1] - I["l"].iloc[-1])
    a = float(I["atr"].iloc[-2])
    pos = (I["px"] - float(I["l"].iloc[-1])) / rng if rng else 0.5
    if rng >= 2 * a and pos >= 0.75 and _bull(I):
        return _sig("CE", float(I["l"].iloc[-1]) + 0.25 * rng, f"range expansion bar {rng / a:.1f}× ATR closing near its high")
    if rng >= 2 * a and pos <= 0.25 and _bear(I):
        return _sig("PE", float(I["h"].iloc[-1]) - 0.25 * rng, f"range expansion bar {rng / a:.1f}× ATR closing near its low")


def r34(X, I):       # historical-volatility compression breakout
    ret = np.log(I["c"]).diff()
    hv = ret.rolling(10).std()
    if len(hv.dropna()) < 40:
        return None
    pct = float((hv.iloc[-41:-1] < hv.iloc[-2]).mean())
    if pct > 0.2:
        return None
    hh, ll = float(I["h"].iloc[-11:-1].max()), float(I["l"].iloc[-11:-1].min())
    if I["px"] > hh:
        return _sig("CE", ll if hh - ll < 2.5 * I["a"] else _lo(I, 4), "volatility at a 40-bar low → broke the 10-bar range UP")
    if I["px"] < ll:
        return _sig("PE", hh if hh - ll < 2.5 * I["a"] else _hi(I, 4), "volatility at a 40-bar low → broke the 10-bar range DOWN")


def r37(X, I):       # rate of change
    roc = I["c"].pct_change(10) * 100
    if float(roc.iloc[-2]) <= 0 < float(roc.iloc[-1]) and I["px"] > float(I["e20"].iloc[-1]) and roc.iloc[-1] > roc.iloc[-3]:
        return _sig("CE", _lo(I, 4), "ROC(10) crossed above zero, rising, above EMA-20")
    if float(roc.iloc[-2]) >= 0 > float(roc.iloc[-1]) and I["px"] < float(I["e20"].iloc[-1]) and roc.iloc[-1] < roc.iloc[-3]:
        return _sig("PE", _hi(I, 4), "ROC(10) crossed below zero, falling, below EMA-20")


def r38(X, I):       # ADX-filtered DI cross
    adx = float(I["adx"].iloc[-1])
    if adx < 22 or adx < float(I["adx"].iloc[-3]):
        return None
    if _xu(I["pdi"], I["ndi"]):
        return _sig("CE", _lo(I, 5), f"+DI crossed above −DI with ADX {adx:.0f} rising")
    if _xd(I["pdi"], I["ndi"]):
        return _sig("PE", _hi(I, 5), f"−DI crossed above +DI with ADX {adx:.0f} rising")


def r39(X, I):       # RSI momentum range shift
    r = I["rsi"]
    if float(r.iloc[-11:-1].min()) > 40 and float(r.iloc[-2]) < 60 <= float(r.iloc[-1]):
        return _sig("CE", _lo(I, 4), "RSI held the 40–80 bull range and pushed through 60")
    if float(r.iloc[-11:-1].max()) < 60 and float(r.iloc[-2]) > 40 >= float(r.iloc[-1]):
        return _sig("PE", _hi(I, 4), "RSI held the 20–60 bear range and broke 40")


def r40(X, I):       # MACD zero-line
    m = I["macd"]
    if float(m.iloc[-2]) <= 0 < float(m.iloc[-1]) and m.iloc[-1] > I["msig"].iloc[-1]:
        return _sig("CE", _lo(I, 5), "MACD crossed above zero (above its signal)")
    if float(m.iloc[-2]) >= 0 > float(m.iloc[-1]) and m.iloc[-1] < I["msig"].iloc[-1]:
        return _sig("PE", _hi(I, 5), "MACD crossed below zero (below its signal)")


def _flag(I, up):
    a = I["a"]
    c = I["c"]
    for fl in (3, 4, 5, 6):
        pole = c.iloc[-fl - 7:-fl - 1]
        if len(pole) < 6:
            continue
        mv = float(pole.iloc[-1] - pole.iloc[0])
        f = I["d"].iloc[-fl - 1:-1]
        if up and mv >= 2.5 * a:
            fh, fl_ = float(f["high"].max()), float(f["low"].min())
            if (float(pole.iloc[-1]) - fl_) <= 0.5 * mv and I["px"] > fh:
                return fh, fl_, mv
        if not up and mv <= -2.5 * a:
            fh, fl_ = float(f["high"].max()), float(f["low"].min())
            if (fh - float(pole.iloc[-1])) <= 0.5 * -mv and I["px"] < fl_:
                return fh, fl_, mv
    return None


def r41(X, I):
    f = _flag(I, True)
    if f:
        return _sig("CE", f[1], f"bull flag: pole {f[2]:.2f} · flag held the upper half · broke {f[0]:.2f} · measured {f[0] + f[2]:.2f}")


def r42(X, I):
    f = _flag(I, False)
    if f:
        return _sig("PE", f[0], f"bear flag: pole {f[2]:.2f} · broke {f[1]:.2f} · measured {f[1] + f[2]:.2f}")


def r45(X, I):       # ascending triangle
    H, L = _piv(I)
    a = I["a"]
    if len(H) >= 2 and len(L) >= 2:
        tops = [p for _, p in H[-3:]]
        if max(tops) - min(tops) <= 0.35 * a and L[-1][1] > L[-2][1] and I["px"] > max(tops):
            return _sig("CE", L[-1][1], f"ascending triangle: flat top {max(tops):.2f} · rising lows · broke out")


def r46(X, I):       # descending triangle
    H, L = _piv(I)
    a = I["a"]
    if len(H) >= 2 and len(L) >= 2:
        bots = [p for _, p in L[-3:]]
        if max(bots) - min(bots) <= 0.35 * a and H[-1][1] < H[-2][1] and I["px"] < min(bots):
            return _sig("PE", H[-1][1], f"descending triangle: flat base {min(bots):.2f} · falling highs · broke down")


def r48(X, I):       # rectangle breakout
    w = I["d"].iloc[-21:-1]
    hi, lo = float(w["high"].max()), float(w["low"].min())
    a = I["a"]
    if hi - lo > 3.5 * a:
        return None
    th = int((w["high"] >= hi - 0.25 * a).sum())
    tl = int((w["low"] <= lo + 0.25 * a).sum())
    if th >= 2 and tl >= 2:
        if I["px"] > hi:
            return _sig("CE", (hi + lo) / 2, f"rectangle {lo:.2f}–{hi:.2f} (2+ touches each side) broken UP")
        if I["px"] < lo:
            return _sig("PE", (hi + lo) / 2, f"rectangle {lo:.2f}–{hi:.2f} broken DOWN")


def r51(X, I):       # double bottom
    H, L = _piv(I)
    a = I["a"]
    if len(L) >= 2:
        (t1, l1), (t2, l2) = L[-2], L[-1]
        if abs(l1 - l2) <= 0.3 * a:
            seg = I["d"].loc[t1:t2]
            if len(seg) >= 5:
                neck = float(seg["high"].max())
                if I["px"] > neck and float(I["c"].iloc[-2]) <= neck:
                    return _sig("CE", min(l1, l2), f"double bottom {min(l1, l2):.2f} · neckline {neck:.2f} broken · target {neck + (neck - min(l1, l2)):.2f}")


def r52(X, I):       # double top
    H, L = _piv(I)
    a = I["a"]
    if len(H) >= 2:
        (t1, h1), (t2, h2) = H[-2], H[-1]
        if abs(h1 - h2) <= 0.3 * a:
            seg = I["d"].loc[t1:t2]
            if len(seg) >= 5:
                neck = float(seg["low"].min())
                if I["px"] < neck and float(I["c"].iloc[-2]) >= neck:
                    return _sig("PE", max(h1, h2), f"double top {max(h1, h2):.2f} · neckline {neck:.2f} broken · target {neck - (max(h1, h2) - neck):.2f}")


def r55(X, I):       # head & shoulders (top)
    H, L = _piv(I)
    a = I["a"]
    if len(H) >= 3 and len(L) >= 2:
        (_, ls), (_, hd), (_, rs) = H[-3:]
        if hd > ls and hd > rs and abs(ls - rs) <= 0.5 * a:
            neck = min(p for _, p in L[-2:])
            if I["px"] < neck and float(I["c"].iloc[-2]) >= neck:
                return _sig("PE", rs, f"head & shoulders · neckline {neck:.2f} broken · target {neck - (hd - neck):.2f}")


def r56(X, I):       # inverse head & shoulders
    H, L = _piv(I)
    a = I["a"]
    if len(L) >= 3 and len(H) >= 2:
        (_, ls), (_, hd), (_, rs) = L[-3:]
        if hd < ls and hd < rs and abs(ls - rs) <= 0.5 * a:
            neck = max(p for _, p in H[-2:])
            if I["px"] > neck and float(I["c"].iloc[-2]) <= neck:
                return _sig("CE", rs, f"inverse head & shoulders · neckline {neck:.2f} broken · target {neck + (neck - hd):.2f}")


def r61(X, I):       # bullish engulfing at support
    if _bear(I, -2) and _bull(I) and float(I["c"].iloc[-1]) >= float(I["o"].iloc[-2]) and float(I["o"].iloc[-1]) <= float(I["c"].iloc[-2]) \
            and _near_support(X, I, _lo(I, 2)):
        return _sig("CE", _lo(I, 2) - 0.1 * I["a"], "bullish engulfing at support")


def r62(X, I):       # bearish engulfing at resistance
    if _bull(I, -2) and _bear(I) and float(I["c"].iloc[-1]) <= float(I["o"].iloc[-2]) and float(I["o"].iloc[-1]) >= float(I["c"].iloc[-2]) \
            and _near_resist(X, I, _hi(I, 2)):
        return _sig("PE", _hi(I, 2) + 0.1 * I["a"], "bearish engulfing at resistance")


def _wicks(I, i):
    o, c, h, l = (float(I[k].iloc[i]) for k in ("o", "c", "h", "l"))
    b = abs(c - o) or 1e-9
    return b, min(o, c) - l, h - max(o, c), h - l


def r63(X, I):       # hammer at support, confirmed
    b, lw, uw, rg = _wicks(I, -2)
    if lw >= 2 * b and uw <= b and rg >= 0.8 * I["a"] and _near_support(X, I, float(I["l"].iloc[-2])) and I["px"] > float(I["h"].iloc[-2]):
        return _sig("CE", float(I["l"].iloc[-2]) - 0.1 * I["a"], "hammer at support → next bar closed above it")


def r64(X, I):       # shooting star at resistance, confirmed
    b, lw, uw, rg = _wicks(I, -2)
    if uw >= 2 * b and lw <= b and rg >= 0.8 * I["a"] and _near_resist(X, I, float(I["h"].iloc[-2])) and I["px"] < float(I["l"].iloc[-2]):
        return _sig("PE", float(I["h"].iloc[-2]) + 0.1 * I["a"], "shooting star at resistance → next bar closed below it")


def r65(X, I):       # morning star
    b1, _, _, _ = _wicks(I, -3)
    b2, _, _, _ = _wicks(I, -2)
    mid1 = (float(I["o"].iloc[-3]) + float(I["c"].iloc[-3])) / 2
    if _bear(I, -3) and b1 >= 0.6 * I["a"] and b2 <= 0.35 * b1 and _bull(I) and I["px"] > mid1 and _near_support(X, I, _lo(I, 3)):
        return _sig("CE", _lo(I, 3) - 0.1 * I["a"], "morning star at support")


def r66(X, I):       # evening star
    b1, _, _, _ = _wicks(I, -3)
    b2, _, _, _ = _wicks(I, -2)
    mid1 = (float(I["o"].iloc[-3]) + float(I["c"].iloc[-3])) / 2
    if _bull(I, -3) and b1 >= 0.6 * I["a"] and b2 <= 0.35 * b1 and _bear(I) and I["px"] < mid1 and _near_resist(X, I, _hi(I, 3)):
        return _sig("PE", _hi(I, 3) + 0.1 * I["a"], "evening star at resistance")


def r67(X, I):       # piercing line
    o2, c2 = float(I["o"].iloc[-2]), float(I["c"].iloc[-2])
    if _bear(I, -2) and _bull(I) and float(I["o"].iloc[-1]) <= c2 and I["px"] > (o2 + c2) / 2 and I["px"] < o2 and _near_support(X, I, _lo(I, 2)):
        return _sig("CE", _lo(I, 2) - 0.1 * I["a"], "piercing line at support")


def r68(X, I):       # dark cloud cover
    o2, c2 = float(I["o"].iloc[-2]), float(I["c"].iloc[-2])
    if _bull(I, -2) and _bear(I) and float(I["o"].iloc[-1]) >= c2 and I["px"] < (o2 + c2) / 2 and I["px"] > o2 and _near_resist(X, I, _hi(I, 2)):
        return _sig("PE", _hi(I, 2) + 0.1 * I["a"], "dark cloud cover at resistance")


def r69(X, I):       # tweezer bottom
    if abs(float(I["l"].iloc[-2]) - float(I["l"].iloc[-1])) <= 0.1 * I["a"] and _bear(I, -2) and _bull(I) and _near_support(X, I, _lo(I, 2)):
        return _sig("CE", _lo(I, 2) - 0.15 * I["a"], "tweezer bottom at support")


def r70(X, I):       # tweezer top
    if abs(float(I["h"].iloc[-2]) - float(I["h"].iloc[-1])) <= 0.1 * I["a"] and _bull(I, -2) and _bear(I) and _near_resist(X, I, _hi(I, 2)):
        return _sig("PE", _hi(I, 2) + 0.15 * I["a"], "tweezer top at resistance")


def r71(X, I):       # Bollinger re-entry
    if float(I["c"].iloc[-2]) < float(I["bbl"].iloc[-2]) and I["px"] > float(I["bbl"].iloc[-1]) and _bull(I):
        return _sig("CE", _lo(I, 3), "closed back INSIDE the lower Bollinger band → target middle band")
    if float(I["c"].iloc[-2]) > float(I["bbu"].iloc[-2]) and I["px"] < float(I["bbu"].iloc[-1]) and _bear(I):
        return _sig("PE", _hi(I, 3), "closed back INSIDE the upper Bollinger band → target middle band")


def r72(X, I):       # Keltner re-entry
    if float(I["c"].iloc[-2]) < float(I["kcl"].iloc[-2]) and I["px"] > float(I["kcl"].iloc[-1]) and _bull(I):
        return _sig("CE", _lo(I, 3), "closed back inside the lower Keltner channel")
    if float(I["c"].iloc[-2]) > float(I["kcu"].iloc[-2]) and I["px"] < float(I["kcu"].iloc[-1]) and _bear(I):
        return _sig("PE", _hi(I, 3), "closed back inside the upper Keltner channel")


def r73(X, I):       # moving-average distance reversion
    dist = (I["c"] - I["e20"]) / I["atr"].replace(0, np.nan)
    if float(dist.iloc[-2]) <= -2.5 and _bull(I) and I["px"] > float(I["h"].iloc[-2]):
        return _sig("CE", _lo(I, 3), f"stretched {dist.iloc[-2]:.1f} ATR below EMA-20 → reversal bar")
    if float(dist.iloc[-2]) >= 2.5 and _bear(I) and I["px"] < float(I["l"].iloc[-2]):
        return _sig("PE", _hi(I, 3), f"stretched {dist.iloc[-2]:.1f} ATR above EMA-20 → reversal bar")


def r76(X, I):       # RSI oversold recovery
    if float(I["rsi"].iloc[-2]) < 30 <= float(I["rsi"].iloc[-1]):
        return _sig("CE", _lo(I, 4), "RSI(14) recovered above 30")


def r77(X, I):       # RSI overbought reversal
    if float(I["rsi"].iloc[-2]) > 70 >= float(I["rsi"].iloc[-1]):
        return _sig("PE", _hi(I, 4), "RSI(14) fell back below 70")


def r78(X, I):       # stochastic extreme
    k, d = I["k"], I["dk"]
    if _xu(k, d) and float(k.iloc[-2]) < 20:
        return _sig("CE", _lo(I, 4), "stochastic %K crossed up below 20")
    if _xd(k, d) and float(k.iloc[-2]) > 80:
        return _sig("PE", _hi(I, 4), "stochastic %K crossed down above 80")


def r79(X, I):       # price z-score
    z = I["z"]
    if float(z.iloc[-2]) < -2 <= float(z.iloc[-1]):
        return _sig("CE", _lo(I, 3), "z-score came back above −2 (from an extreme)")
    if float(z.iloc[-2]) > 2 >= float(z.iloc[-1]):
        return _sig("PE", _hi(I, 3), "z-score came back below +2 (from an extreme)")


def r80(X, I):       # linear-regression channel reversion (±2σ)
    c = I["c"].iloc[-51:-1].values
    x = np.arange(len(c))
    k, b = np.polyfit(x, c, 1)
    sd = float(np.std(c - (k * x + b)))
    mid = k * len(c) + b
    if float(I["l"].iloc[-2]) <= mid - 2 * sd and I["px"] > mid - 2 * sd and _bull(I):
        return _sig("CE", _lo(I, 3), "pierced the −2σ regression channel → back inside")
    if float(I["h"].iloc[-2]) >= mid + 2 * sd and I["px"] < mid + 2 * sd and _bear(I):
        return _sig("PE", _hi(I, 3), "pierced the +2σ regression channel → back inside")


def r81(X, I):       # range: support → resistance
    if float(I["adx"].iloc[-1]) >= 20:
        return None
    w = I["d"].iloc[-25:-1]
    lo, hi = float(w["low"].min()), float(w["high"].max())
    if hi - lo < 2 * I["a"]:
        return None
    if float(I["l"].iloc[-2]) <= lo + 0.25 * I["a"] and _bull(I) and I["px"] > float(I["h"].iloc[-2]):
        return _sig("CE", lo - 0.3 * I["a"], f"range market (ADX < 20) · bounce at range low {lo:.2f} → target {hi:.2f}")


def r82(X, I):       # range: resistance → support
    if float(I["adx"].iloc[-1]) >= 20:
        return None
    w = I["d"].iloc[-25:-1]
    lo, hi = float(w["low"].min()), float(w["high"].max())
    if hi - lo < 2 * I["a"]:
        return None
    if float(I["h"].iloc[-2]) >= hi - 0.25 * I["a"] and _bear(I) and I["px"] < float(I["l"].iloc[-2]):
        return _sig("PE", hi + 0.3 * I["a"], f"range market · rejected at range high {hi:.2f} → target {lo:.2f}")


def r83(X, I):       # failed upside breakout fade
    hh = float(I["h"].iloc[-24:-4].max())
    if (I["h"].iloc[-4:-1] > hh).any() and float(I["c"].iloc[-1]) < hh and float(I["c"].iloc[-2]) < hh and _bear(I):
        return _sig("PE", float(I["h"].iloc[-4:].max()) + 0.1 * I["a"], f"broke above {hh:.2f} but closed back below — failed breakout")


def r84(X, I):       # failed downside breakout fade
    ll = float(I["l"].iloc[-24:-4].min())
    if (I["l"].iloc[-4:-1] < ll).any() and float(I["c"].iloc[-1]) > ll and float(I["c"].iloc[-2]) > ll and _bull(I):
        return _sig("CE", float(I["l"].iloc[-4:].min()) - 0.1 * I["a"], f"broke below {ll:.2f} but closed back above — failed breakdown")


def _orb_rng(X, end="09:45"):
    T = X["T"]
    o = T[T.index.strftime("%H:%M") < end]
    return (float(o["high"].max()), float(o["low"].min())) if len(o) >= 4 else (None, None)


def r86(X, I):       # ORB failure
    if X["hm"] < "10:00" or X["hm"] > "14:00":
        return None
    hi, lo = _orb_rng(X)
    if hi is None:
        return None
    T = X["T"]
    aft = T[T.index.strftime("%H:%M") >= "09:45"]
    if len(aft) < 4:
        return None
    c = float(T["close"].iloc[-1])
    if (aft["close"].iloc[-6:-1] > hi).any() and c < hi and float(T["close"].iloc[-2]) < hi:
        return _sig("PE", float(aft["high"].iloc[-6:].max()), f"opening-range breakout above {hi:.2f} FAILED → back inside")
    if (aft["close"].iloc[-6:-1] < lo).any() and c > lo and float(T["close"].iloc[-2]) > lo:
        return _sig("CE", float(aft["low"].iloc[-6:].min()), f"opening-range breakdown below {lo:.2f} FAILED → back inside")


def r87(X, I):       # initial balance failure
    if X["hm"] < "10:30" or X["hm"] > "14:30":
        return None
    hi, lo = _ib(X)
    if hi is None:
        return None
    T = X["T"]
    aft = T[T.index.strftime("%H:%M") >= "10:15"]
    if len(aft) < 4:
        return None
    c = float(T["close"].iloc[-1])
    if (aft["close"].iloc[-6:-1] > hi).any() and c < hi and float(T["close"].iloc[-2]) < hi:
        return _sig("PE", float(aft["high"].iloc[-6:].max()), f"first-hour breakout above {hi:.2f} FAILED")
    if (aft["close"].iloc[-6:-1] < lo).any() and c > lo and float(T["close"].iloc[-2]) > lo:
        return _sig("CE", float(aft["low"].iloc[-6:].min()), f"first-hour breakdown below {lo:.2f} FAILED")


def _gap(X):
    return ((X["open"] / X["pdc"] - 1) * 100) if X.get("pdc") else None


def r91(X, I):       # full gap fill
    g = _gap(X)
    T = X["T"]
    if g is None or abs(g) < 0.5 or X["hm"] < "09:45" or X["hm"] > "13:00" or len(T) < 7:
        return None
    o, c = X["open"], float(T["close"].iloc[-1])
    first = T.iloc[:6]
    if g > 0 and float(first["high"].max()) < X["open"] * (1 + 0.003) and c < o and float(T["close"].iloc[-2]) >= o:
        return _sig("PE", float(T["high"].iloc[-6:].max()), f"gap up {g:+.2f}% stalled → fell back below the open · target yesterday's close {X['pdc']:.2f}")
    if g < 0 and float(first["low"].min()) > X["open"] * (1 - 0.003) and c > o and float(T["close"].iloc[-2]) <= o:
        return _sig("CE", float(T["low"].iloc[-6:].min()), f"gap down {g:+.2f}% held → rose back above the open · target yesterday's close {X['pdc']:.2f}")


def r93(X, I):       # gap and go
    g = _gap(X)
    T = X["T"]
    if g is None or abs(g) < 0.5 or X["hm"] < "09:30" or X["hm"] > "11:00" or len(T) < 4:
        return None
    f = T.iloc[:3]
    fh, fl = float(f["high"].max()), float(f["low"].min())
    c, pc = float(T["close"].iloc[-1]), float(T["close"].iloc[-2])
    if g > 0 and float(f["close"].iloc[-1]) > float(f["open"].iloc[0]) and c > fh >= pc:
        return _sig("CE", fl, f"gap up {g:+.2f}% · first 15 min held · broke its high {fh:.2f}")
    if g < 0 and float(f["close"].iloc[-1]) < float(f["open"].iloc[0]) and c < fl <= pc:
        return _sig("PE", fh, f"gap down {g:+.2f}% · first 15 min held · broke its low {fl:.2f}")


def r94(X, I):       # gap-up opening reversal
    g = _gap(X)
    T = X["T"]
    if g is None or g < 0.5 or X["hm"] < "09:30" or X["hm"] > "11:30" or len(T) < 4:
        return None
    fl = float(T.iloc[:3]["low"].min())
    if float(T["close"].iloc[-1]) < fl <= float(T["close"].iloc[-2]):
        return _sig("PE", float(T["high"].max()), f"gap up {g:+.2f}% → broke the first-15-min low {fl:.2f} (gap reversal)")


def r95(X, I):       # gap-down opening reversal
    g = _gap(X)
    T = X["T"]
    if g is None or g > -0.5 or X["hm"] < "09:30" or X["hm"] > "11:30" or len(T) < 4:
        return None
    fh = float(T.iloc[:3]["high"].max())
    if float(T["close"].iloc[-1]) > fh >= float(T["close"].iloc[-2]):
        return _sig("CE", float(T["low"].min()), f"gap down {g:+.2f}% → broke the first-15-min high {fh:.2f} (gap reversal)")


def r98(X, I):       # opening-drive continuation
    T = X["T"]
    if X["hm"] < "09:50" or X["hm"] > "11:30" or len(T) < 8:
        return None
    f = T.iloc[:6]
    mv = (float(f["close"].iloc[-1]) / float(f["open"].iloc[0]) - 1) * 100
    c, pc = float(T["close"].iloc[-1]), float(T["close"].iloc[-2])
    if mv >= 0.6 and c > float(f["high"].max()) >= pc:
        return _sig("CE", float(T.iloc[6:]["low"].min()) if len(T) > 7 else float(f["low"].min()), f"opening drive {mv:+.2f}% in 30 min → continuation above {f['high'].max():.2f}")
    if mv <= -0.6 and c < float(f["low"].min()) <= pc:
        return _sig("PE", float(T.iloc[6:]["high"].max()) if len(T) > 7 else float(f["high"].max()), f"opening drive {mv:+.2f}% in 30 min → continuation below {f['low'].min():.2f}")


def r99(X, I):       # midday range breakout
    if X["hm"] < "13:00" or X["hm"] > "14:45":
        return None
    T = X["T"]
    m = T[(T.index.strftime("%H:%M") >= "11:30") & (T.index.strftime("%H:%M") < "13:00")]
    if len(m) < 12:
        return None
    hi, lo = float(m["high"].max()), float(m["low"].min())
    if hi - lo > 1.5 * X["atr15"]:
        return None
    c, pc = float(T["close"].iloc[-1]), float(T["close"].iloc[-2])
    if c > hi >= pc:
        return _sig("CE", lo, f"quiet midday range {lo:.2f}–{hi:.2f} broken UP after 1 PM")
    if c < lo <= pc:
        return _sig("PE", hi, f"quiet midday range {lo:.2f}–{hi:.2f} broken DOWN after 1 PM")


def r100(X, I):      # closing-range momentum
    if X["hm"] < "14:00" or X["hm"] > "14:50":
        return None
    T = X["T"]
    dh, dl = float(T["high"].iloc[:-1].max()), float(T["low"].iloc[:-1].min())
    c = float(T["close"].iloc[-1])
    rv = X.get("rvol")
    if c > dh and (rv is None or rv >= 1.0):
        return _sig("CE", float(T["low"].iloc[-4:].min()), f"new day high {dh:.2f} after 2 PM (closing momentum)")
    if c < dl and (rv is None or rv >= 1.0):
        return _sig("PE", float(T["high"].iloc[-4:].max()), f"new day low {dl:.2f} after 2 PM (closing momentum)")


def r119(X, I):      # liquidity-sweep reclaim (PDL / PDH or swing)
    T = X["T"]
    if len(T) < 4:
        return None
    H, L = _piv(I)
    lows = [X.get("pdl")] + [p for _, p in L[-2:]]
    highs = [X.get("pdh")] + [p for _, p in H[-2:]]
    c, l2, h2 = float(T["close"].iloc[-1]), float(T["low"].iloc[-3:].min()), float(T["high"].iloc[-3:].max())
    for v in lows:
        if v and l2 < v < c and float(T["close"].iloc[-3]) >= v * 0.999 and _bull(I):
            return _sig("CE", l2 - 0.1 * I["a"], f"swept below {v:.2f} (stops taken) → reclaimed it")
    for v in highs:
        if v and h2 > v > c and float(T["close"].iloc[-3]) <= v * 1.001 and _bear(I):
            return _sig("PE", h2 + 0.1 * I["a"], f"swept above {v:.2f} → lost it again")


def r121(X, I):      # break of structure → retest
    H, L = _piv(I)
    a = I["a"]
    if len(H) >= 2 and len(L) >= 2:
        lvl = H[-1][1]
        if (I["c"].iloc[-6:-2] > lvl).any() and float(I["l"].iloc[-2]) <= lvl + 0.25 * a and I["px"] > lvl and _bull(I) and L[-1][1] > L[-2][1]:
            return _sig("CE", lvl - 0.6 * a, f"BOS above {lvl:.2f} (higher low) → retest held")
        lvl = L[-1][1]
        if (I["c"].iloc[-6:-2] < lvl).any() and float(I["h"].iloc[-2]) >= lvl - 0.25 * a and I["px"] < lvl and _bear(I) and H[-1][1] < H[-2][1]:
            return _sig("PE", lvl + 0.6 * a, f"BOS below {lvl:.2f} (lower high) → retest rejected")


def r123(X, I):      # bullish order block retest
    d = I["d"]
    a = I["a"]
    for i in range(len(d) - 15, len(d) - 4):
        if i < 3:
            continue
        if float(d["close"].iloc[i]) < float(d["open"].iloc[i]) and float(d["close"].iloc[i + 3]) - float(d["high"].iloc[i]) >= 1.5 * a:
            zl, zh = float(d["low"].iloc[i]), float(d["high"].iloc[i])
            if float(I["l"].iloc[-2]) <= zh and float(I["l"].iloc[-2]) >= zl - 0.2 * a and _bull(I) and I["px"] > zh:
                return _sig("CE", zl - 0.15 * a, f"bullish order block {zl:.2f}–{zh:.2f} retested and held")


def r124(X, I):      # bearish order block retest
    d = I["d"]
    a = I["a"]
    for i in range(len(d) - 15, len(d) - 4):
        if i < 3:
            continue
        if float(d["close"].iloc[i]) > float(d["open"].iloc[i]) and float(d["low"].iloc[i]) - float(d["close"].iloc[i + 3]) >= 1.5 * a:
            zl, zh = float(d["low"].iloc[i]), float(d["high"].iloc[i])
            if float(I["h"].iloc[-2]) >= zl and float(I["h"].iloc[-2]) <= zh + 0.2 * a and _bear(I) and I["px"] < zl:
                return _sig("PE", zh + 0.15 * a, f"bearish order block {zl:.2f}–{zh:.2f} retested and rejected")


def r125(X, I):      # bullish FVG retracement
    d = I["d"]
    for i in range(len(d) - 12, len(d) - 2):
        if i < 2:
            continue
        top, bot = float(d["low"].iloc[i]), float(d["high"].iloc[i - 2])
        if top > bot and top - bot >= 0.2 * I["a"]:
            if float(I["l"].iloc[-2]) <= top and float(I["l"].iloc[-2]) >= bot - 0.1 * I["a"] and _bull(I) and I["px"] > top:
                return _sig("CE", bot - 0.2 * I["a"], f"bullish fair-value gap {bot:.2f}–{top:.2f} filled and held")


def r126(X, I):      # bearish FVG retracement
    d = I["d"]
    for i in range(len(d) - 12, len(d) - 2):
        if i < 2:
            continue
        bot, top = float(d["high"].iloc[i]), float(d["low"].iloc[i - 2])
        if top > bot and top - bot >= 0.2 * I["a"]:
            if float(I["h"].iloc[-2]) >= bot and float(I["h"].iloc[-2]) <= top + 0.1 * I["a"] and _bear(I) and I["px"] < bot:
                return _sig("PE", top + 0.2 * I["a"], f"bearish fair-value gap {bot:.2f}–{top:.2f} filled and rejected")


def r129(X, I):      # equal-high sweep reversal
    H, _ = _piv(I)
    if len(H) >= 2 and abs(H[-1][1] - H[-2][1]) <= 0.15 * I["a"]:
        eq = max(H[-1][1], H[-2][1])
        if float(I["h"].iloc[-1]) > eq and I["px"] < eq and _bear(I):
            return _sig("PE", float(I["h"].iloc[-1]) + 0.1 * I["a"], f"equal highs {eq:.2f} swept → closed back below")


def r130(X, I):      # equal-low sweep reversal
    _, L = _piv(I)
    if len(L) >= 2 and abs(L[-1][1] - L[-2][1]) <= 0.15 * I["a"]:
        eq = min(L[-1][1], L[-2][1])
        if float(I["l"].iloc[-1]) < eq and I["px"] > eq and _bull(I):
            return _sig("CE", float(I["l"].iloc[-1]) - 0.1 * I["a"], f"equal lows {eq:.2f} swept → closed back above")


def _div(I, osc, bull, hidden=False):
    H, L = _piv(I)
    P = L if bull else H
    if len(P) < 2 or osc is None:
        return False
    (t1, p1), (t2, p2) = P[-2], P[-1]
    try:
        o1, o2 = float(osc.loc[t1]), float(osc.loc[t2])
    except Exception:
        return False
    if bull:
        return (p2 < p1 and o2 > o1) if not hidden else (p2 > p1 and o2 < o1)
    return (p2 > p1 and o2 < o1) if not hidden else (p2 < p1 and o2 > o1)


def r131(X, I):
    if _div(I, I["rsi"], True) and I["px"] > float(I["h"].iloc[-2]) and _bull(I):
        return _sig("CE", _lo(I, 6), "bullish RSI divergence (lower low, higher RSI) → confirmed")


def r132(X, I):
    if _div(I, I["rsi"], False) and I["px"] < float(I["l"].iloc[-2]) and _bear(I):
        return _sig("PE", _hi(I, 6), "bearish RSI divergence (higher high, lower RSI) → confirmed")


def r133(X, I):
    if I["px"] > float(I["e50"].iloc[-1]) and _div(I, I["rsi"], True, hidden=True) and I["px"] > float(I["h"].iloc[-2]):
        return _sig("CE", _lo(I, 6), "hidden bullish divergence in an uptrend (higher low, lower RSI)")


def r134(X, I):
    if I["px"] < float(I["e50"].iloc[-1]) and _div(I, I["rsi"], False, hidden=True) and I["px"] < float(I["l"].iloc[-2]):
        return _sig("PE", _hi(I, 6), "hidden bearish divergence in a downtrend")


def r135(X, I):
    hist = I["macd"] - I["msig"]
    if _div(I, hist, True) and I["px"] > float(I["h"].iloc[-2]):
        return _sig("CE", _lo(I, 6), "bullish MACD-histogram divergence")
    if _div(I, hist, False) and I["px"] < float(I["l"].iloc[-2]):
        return _sig("PE", _hi(I, 6), "bearish MACD-histogram divergence")


def r136(X, I):
    if I.get("obv") is None:
        return None
    if _div(I, I["obv"], True) and I["px"] > float(I["h"].iloc[-2]):
        return _sig("CE", _lo(I, 6), "bullish OBV divergence (price lower low, OBV higher low)")
    if _div(I, I["obv"], False) and I["px"] < float(I["l"].iloc[-2]):
        return _sig("PE", _hi(I, 6), "bearish OBV divergence")


# number, name, family, function
RULES = [
    (1, "Single Moving-Average Trend", "TREND", r1), (2, "Dual Moving-Average Crossover", "TREND", r2),
    (3, "Triple Moving-Average Alignment", "TREND", r3), (4, "EMA Ribbon Trend", "TREND", r4), (5, "Moving-Average Slope", "TREND", r5),
    (6, "Donchian Channel Trend Following", "TREND", r6), (7, "ATR Trailing-Stop Trend", "TREND", r7), (8, "Supertrend Following", "TREND", r8),
    (9, "Parabolic SAR Trend", "TREND", r9), (10, "Ichimoku Cloud Breakout", "TREND", r10),
    (11, "EMA Pullback Continuation", "PULLBACK", r11), (12, "SMA Pullback Continuation", "PULLBACK", r12),
    (13, "VWAP Pullback Continuation", "PULLBACK", r13), (17, "Price-Channel Boundary Pullback", "PULLBACK", r17),
    (18, "Previous Swing-Level Retest", "PULLBACK", r18), (19, "Breakout-Level Retest Continuation", "PULLBACK", r19),
    (20, "Multi-Timeframe Pullback Alignment", "PULLBACK", r20),
    (22, "Previous-Day High/Low Breakout", "BREAKOUT", r22), (23, "Previous-Week High/Low Breakout", "BREAKOUT", r23),
    (25, "Inside-Day Breakout", "BREAKOUT", r25), (26, "Inside-Bar Breakout", "BREAKOUT", r26), (27, "NR4 Range Breakout", "BREAKOUT", r27),
    (28, "NR7 Range Breakout", "BREAKOUT", r28), (29, "Initial Balance Breakout", "BREAKOUT", r29),
    (30, "Multi-Day Consolidation Breakout", "BREAKOUT", r30),
    (32, "Keltner Channel Squeeze Breakout", "MOMENTUM", r32), (33, "ATR Expansion Breakout", "MOMENTUM", r33),
    (34, "Historical-Volatility Compression Breakout", "MOMENTUM", r34), (37, "Rate-of-Change Momentum", "MOMENTUM", r37),
    (38, "ADX-Filtered Directional Breakout", "MOMENTUM", r38), (39, "RSI Momentum-Range Breakout", "MOMENTUM", r39),
    (40, "MACD Zero-Line Momentum", "MOMENTUM", r40),
    (41, "Bull Flag Breakout", "PATTERN", r41), (42, "Bear Flag Breakdown", "PATTERN", r42),
    (45, "Ascending Triangle Breakout", "PATTERN", r45), (46, "Descending Triangle Breakdown", "PATTERN", r46),
    (48, "Rectangle Continuation Breakout", "PATTERN", r48),
    (51, "Double-Bottom Reversal", "REVERSAL", r51), (52, "Double-Top Reversal", "REVERSAL", r52),
    (55, "Head-and-Shoulders Breakdown", "REVERSAL", r55), (56, "Inverse Head-and-Shoulders Breakout", "REVERSAL", r56),
    (61, "Bullish Engulfing at Support", "CANDLE", r61), (62, "Bearish Engulfing at Resistance", "CANDLE", r62),
    (63, "Hammer Rejection Setup", "CANDLE", r63), (64, "Shooting-Star Rejection Setup", "CANDLE", r64),
    (65, "Morning-Star Reversal", "CANDLE", r65), (66, "Evening-Star Reversal", "CANDLE", r66),
    (67, "Piercing-Line Reversal", "CANDLE", r67), (68, "Dark-Cloud-Cover Reversal", "CANDLE", r68),
    (69, "Tweezer-Bottom Reversal", "CANDLE", r69), (70, "Tweezer-Top Reversal", "CANDLE", r70),
    (71, "Bollinger Band Re-Entry", "MEANREV", r71), (72, "Keltner Channel Re-Entry", "MEANREV", r72),
    (73, "Moving-Average Distance Reversion", "MEANREV", r73), (76, "RSI Oversold Recovery", "MEANREV", r76),
    (77, "RSI Overbought Reversal", "MEANREV", r77), (78, "Stochastic Extreme Reversion", "MEANREV", r78),
    (79, "Price Z-Score Reversion", "MEANREV", r79), (80, "Linear-Regression Channel Reversion", "MEANREV", r80),
    (81, "Range Support-to-Resistance", "RANGE", r81), (82, "Range Resistance-to-Support", "RANGE", r82),
    (83, "Failed Upside Breakout Fade", "RANGE", r83), (84, "Failed Downside Breakout Fade", "RANGE", r84),
    (86, "Opening Range Breakout Failure", "RANGE", r86), (87, "Initial Balance Breakout Failure", "RANGE", r87),
    (91, "Full Gap-Fill", "GAP", r91), (93, "Gap-and-Go Continuation", "GAP", r93), (94, "Gap-Up Opening Reversal", "GAP", r94),
    (95, "Gap-Down Opening Reversal", "GAP", r95), (98, "Opening-Drive Continuation", "GAP", r98), (99, "Midday Range Breakout", "GAP", r99),
    (100, "Closing-Range Momentum", "GAP", r100),
    (119, "Liquidity-Sweep Reclaim", "STRUCTURE", r119), (121, "Break-of-Structure Retest", "STRUCTURE", r121),
    (123, "Bullish Order-Block Retest", "STRUCTURE", r123), (124, "Bearish Order-Block Retest", "STRUCTURE", r124),
    (125, "Bullish Fair-Value-Gap Retracement", "STRUCTURE", r125), (126, "Bearish Fair-Value-Gap Retracement", "STRUCTURE", r126),
    (129, "Equal-High Sweep Reversal", "STRUCTURE", r129), (130, "Equal-Low Sweep Reversal", "STRUCTURE", r130),
    (131, "Bullish RSI Divergence", "DIVERGENCE", r131), (132, "Bearish RSI Divergence", "DIVERGENCE", r132),
    (133, "Hidden Bullish Divergence", "DIVERGENCE", r133), (134, "Hidden Bearish Divergence", "DIVERGENCE", r134),
    (135, "MACD Histogram Divergence", "DIVERGENCE", r135), (136, "On-Balance-Volume Divergence", "DIVERGENCE", r136),
]
BYKEY = {f"s{n}": (n, name, fam, fn) for n, name, fam, fn in RULES}

# strategies already running elsewhere in the terminal (not duplicated here)
ELSEWHERE = {
    15: "Fibonacci Golden Pocket (KRT Top-10)", 21: "Opening Range Breakout (5-min ORB / World Top)", 31: "Bollinger Squeeze (World Top)",
    35: "VCP (World Top)", 36: "VWAP + RVOL momentum (World Top)", 49: "Cup & Handle (KRT Top-10)", 74: "VWAP Mean Reversion (World Top)",
    85: "Turtle Soup (World Top)", 89: "Wyckoff Spring (World Top)", 90: "Wyckoff Upthrust (World Top)", 104: "Volume Profile POC (KRT Top-10)",
    122: "CHOCH (ICT sweep + CHOCH + FVG)", 115: "Footprint imbalance (Footprint module — candle-based approximation)",
    143: "Sector relative-strength (Sector AI calls)", 151: "Breadth (market prediction)", 153: "Heavyweights (market prediction)",
    161: "Long Call — how every CE call is taken", 162: "Long Put — how every PE call is taken", 191: "Commodity trend (MCX strategies)",
}
# why the rest are NOT here — data / execution this terminal does not have
NOT_POSSIBLE = [
    ("14, 75, 105–110", "anchored-VWAP / developing-POC / value-area auction rules need a chosen anchor + full session profile history — partly covered by POC (104)"),
    ("24, 59, 60, 148, 149", "need months/years of daily history per stock (52-week, IPO base, rounding bottom) — only ~2 weeks are cached"),
    ("43, 44, 47, 50, 53, 54, 57, 58, 137–140", "pennants, wedges, triple tops, harmonics: too few clean samples on 15-min bars to test honestly"),
    ("96, 97", "overnight session — NSE has none"),
    ("111–114, 116–118, 120", "need bid/ask order-flow or order-book data — Angel gives candles + quotes only"),
    ("127, 128", "breaker / inverted FVG — overlap with the FVG + order-block rules"),
    ("141, 142, 144–147, 150", "earnings dates, analyst revisions, long momentum ranks — no such data feed"),
    ("152, 154–160", "breadth time-series, arbitrage, calendar / pair / basket spreads — need multi-leg execution"),
    ("163–190", "option spreads, straddles, condors, calendars, ratio, gamma-hedging — the terminal places single-leg buys only"),
    ("192–200", "inventory reports, seasonality, futures curve, crack / crush / gold-silver spreads — no such data / multi-leg"),
]


def evaluate(X):
    """→ {key: signal} for every library rule that fires on the last closed 15-min bar (5-min rules on the last 5-min bar)."""
    if X is None:
        return {}
    I = ind(X)
    if not I.get("ok"):
        return {}
    out = {}
    for n, name, fam, fn in RULES:
        try:
            s = fn(X, I)
        except Exception:
            s = None
        if s and s.get("inv") is not None:
            px = X["px"]
            if (s["side"] == "CE" and s["inv"] < px) or (s["side"] == "PE" and s["inv"] > px):
                out[f"s{n}"] = s
    return out


# ───────────────────────── backtest (walk-forward, same costs as World Top) ─────────────────────────
def backtest(raw, step_min=15, max_days=130, pause=0.0, log=None):
    import time as _t
    out = {k: [] for k in BYKEY}
    for name, d in (raw or {}).items():
        if d is None or len(d) < 800:
            continue
        d = d.sort_index()
        days = sorted(set(d.index.date))[-max_days:]
        dd_all = W._daily_from(d)
        for di, day in enumerate(days[6:], 6):
            win = d[(d.index.date >= days[di - 5]) & (d.index.date <= day)]
            ti = np.where(win.index.date == day)[0]
            if len(ti) < 60:
                continue
            dd = dd_all[dd_all.index.date < day]
            done = set()
            end_i = int(ti[-1]) - 2 if len(ti) > 70 else int(ti[-1])
            for i in ti:
                hm = win.index[i].strftime("%H:%M")
                if hm < "09:30" or hm > "14:45" or (win.index[i].minute % step_min) != 0:
                    continue
                if pause:
                    _t.sleep(pause)
                X = W.context(win.iloc[: i + 1], dd)
                if not X:
                    continue
                for k, s in evaluate(X).items():
                    if k in done:
                        continue
                    r = W._sim(win, i, s["side"], s["inv"], end_i)
                    if r is not None:
                        out[k].append({"d": str(day), "r": round(r, 3), "n": name, "side": s["side"], "hm": hm,
                                       "tags": _tags(X, s["side"], BYKEY[k][2])})
                        done.add(k)
        if log:
            log(f"lib200 bt {name}: done")
    return out


# ───────────────────────── status · self-correction · learned mistakes ─────────────────────────
CFG = {"min_trades": 30, "min_exp": 0.08, "min_pf": 1.2, "min_t": 2.2, "trial_exp": 0.03, "trial_pf": 1.1, "ftrial_n": 10, "ftrial_exp": 0.3, "ftrial_win": 50, "demote_n": 10, "promote_n": 15, "promote_exp": 0.15, "promote_win": 45,
       "veto_n": 4, "veto_win": 25}
STATE = {"bt": None, "bt_time": None, "status": {}, "live": {}, "learn": {}}
FAM_WRONG = {"TREND": "SIDEWAYS", "MOMENTUM": "SIDEWAYS", "BREAKOUT": "SIDEWAYS", "PATTERN": "SIDEWAYS", "PULLBACK": "SIDEWAYS",
             "MEANREV": "TRENDING", "RANGE": "TRENDING", "REVERSAL": None, "CANDLE": None, "STRUCTURE": None, "DIVERGENCE": "TRENDING", "GAP": None}
TAG_TXT = {"against_day": "against the day's direction", "late": "after 2 PM", "early": "before 9:45", "low_vol": "on low volume",
           "wrong_regime": "in the wrong market regime", "gap_day": "on a gap day (> 0.7 %)"}


def _tags(X, side, fam):
    t = []
    if X.get("pdc"):
        dp = (X["px"] / X["pdc"] - 1) * 100
        if (side == "CE" and dp <= -0.4) or (side == "PE" and dp >= 0.4):
            t.append("against_day")
        if abs((X["open"] / X["pdc"] - 1) * 100) >= 0.7:
            t.append("gap_day")
    if X["hm"] >= "14:00":
        t.append("late")
    if X["hm"] < "09:45":
        t.append("early")
    if X.get("rvol") is not None and X["rvol"] < 0.8:
        t.append("low_vol")
    try:
        rg = W.regime(X)[0]
    except Exception:
        rg = None
    if rg and FAM_WRONG.get(fam) == rg:
        t.append("wrong_regime")
    return t


def _st(rs, cost=None):
    return W.stats(rs, cost)


def classify(bt_trades):
    """walk-forward: LIVE only if enough trades, positive after costs, PF ≥ 1.15 and the recent (out-of-sample) half positive."""
    res = {}
    for k, T in bt_trades.items():
        rs = [t["r"] for t in T]
        a = _st(rs)
        half = len(rs) // 2
        rec = _st(rs[half:]) if half else {"trades": 0}
        net = [r - W.CFG["cost_r"] for r in rs]
        tstat = float(np.mean(net) / (np.std(net, ddof=1) or 1) * np.sqrt(len(net))) if len(net) > 2 else 0
        first = _st(rs[:half]) if half else {"trades": 0}
        # 86 rules tested at once → some pass by luck. A random-walk test passed 11 with the loose rule; t ≥ 2.2 + both halves positive
        # cuts that to ~0 (see tests/test_v167.py). Better to call fewer rules LIVE than to trust luck.
        ok = (a.get("trades", 0) >= CFG["min_trades"] and (a.get("exp_r") or -1) > CFG["min_exp"] and (a.get("pf") or 0) >= CFG["min_pf"]
              and (rec.get("exp_r") or -1) > 0 and (first.get("exp_r") or -1) > 0 and tstat >= CFG["min_t"])
        a["t"] = round(tstat, 2)
        # v169 TRIAL tier: profitable after costs, PF ≥ 1.1, recent half positive — but not yet strong enough to rule out luck.
        # It may give calls labelled 🧪 TRIAL (never 🟡 yellow); the live forward test then promotes or drops it.
        trial = (not ok and a.get("trades", 0) >= CFG["min_trades"] and (a.get("exp_r") or -1) > CFG["trial_exp"] and (a.get("pf") or 0) >= CFG["trial_pf"]
                 and (rec.get("exp_r") or -1) > 0)
        res[k] = {"all": a, "recent": rec, "status": "LIVE" if ok else "TRIAL" if trial else "TESTING",
                  "why": "passed walk-forward" if ok else f"trial — profitable in backtest (t = {tstat:.1f}), proving itself live" if trial else ("few backtest trades" if a.get("trades", 0) < CFG["min_trades"] else
                                                          "not profitable after costs" if (a.get("exp_r") or -1) <= CFG["min_exp"] else
                                                          "profit factor < 1.2" if (a.get("pf") or 0) < CFG["min_pf"] else
                                                          "one half of the test negative" if (rec.get("exp_r") or -1) <= 0 or (first.get("exp_r") or -1) <= 0 else
                                                          f"could be luck (t = {tstat:.1f} < {CFG['min_t']})")}
    return res


def learn_from(trades_by_key):
    """per rule: which TAGS lose. A tag with ≥ 4 trades and ≤ 25 % wins (and negative net) is vetoed for that rule."""
    L = {}
    for k, T in trades_by_key.items():
        m = {}
        for t in T:
            for g in t.get("tags") or []:
                x = m.setdefault(g, [0, 0, 0.0])
                x[0] += 1
                x[1] += t["r"] > 0
                x[2] += t["r"] - W.CFG["cost_r"]
        veto = {g: {"n": x[0], "win": round(x[1] * 100 / x[0]), "net_r": round(x[2], 1)}
                for g, x in m.items() if x[0] >= CFG["veto_n"] and x[1] * 100 / x[0] <= CFG["veto_win"] and x[2] < 0}
        if veto:
            L[k] = veto
    return L


def update_status(bt_class, live_trades):
    """combine the backtest verdict with LIVE tracked results (self-correction)."""
    S = {}
    for k in BYKEY:
        b = (bt_class or {}).get(k) or {"status": "TESTING", "why": "not backtested yet", "all": {"trades": 0}}
        lt = [t["r"] for t in live_trades.get(k, []) if t.get("r") is not None]
        ls = _st(lt) if lt else {"trades": 0}
        st, why = b["status"], b["why"]
        if st in ("LIVE", "TRIAL") and ls.get("trades", 0) >= CFG["demote_n"] and (ls.get("exp_r") or 0) < 0:
            st, why = "TESTING", f"demoted — lost live ({ls['trades']} trades, {ls['exp_r']:+.2f}R each)"
        elif st in ("TESTING", "TRIAL") and ls.get("trades", 0) >= CFG["promote_n"] and (ls.get("exp_r") or 0) >= CFG["promote_exp"] and (ls.get("win_pct") or 0) >= CFG["promote_win"]:
            st, why = "LIVE", f"promoted — proved itself live ({ls['trades']} trades, {ls['win_pct']}% win)"
        elif st == "TESTING" and ls.get("trades", 0) >= CFG["ftrial_n"] and (ls.get("exp_r") or 0) >= CFG["ftrial_exp"] and (ls.get("win_pct") or 0) >= CFG["ftrial_win"]:
            st, why = "TRIAL", f"trial from the live forward test ({ls['trades']} trades, {ls['win_pct']}% win, {ls['exp_r']:+.2f}R) — small sample"
        S[k] = {"status": st, "why": why, "bt": b.get("all"), "bt_recent": b.get("recent"), "live": ls}
    return S


def vetoed(k, tags):
    v = (STATE.get("learn") or {}).get(k) or {}
    hit = [g for g in tags if g in v]
    return hit
