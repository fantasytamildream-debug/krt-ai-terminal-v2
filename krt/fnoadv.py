"""🚀 F&O ADVANCED LEVEL (v209) — find the BIG move before it starts (ANGELONE / SKYGOLD / FORCEMOT type), on REAL daily candles only.

What is real here (everything is computed from Angel daily OHLCV, ~5 years, split-adjusted as Angel serves it):
  • 30 measurable daily strategies (each a boolean per closed day) → every one is BACKTESTED on the whole F&O universe:
      after a signal day: 20-day max gain (MFE), max loss (MAE), 20-day return, and BIG = +10 % touched before −7 %.
  • PRE-BIG-MOVE study: every day that started a +20 %-in-20-days move is found; which strategies fired 1–10 days BEFORE it →
      lift = P(big move | signal) / base rate. Only strategies with lift > 1 and enough samples feed the score.
  • 7-stage pipeline (accumulation → forming → ready → breakout → retest → momentum → distribution) + bearish mirror.
  • accumulation / distribution evidence score from price + volume ONLY (OBV, CMF, A/D line, MFI, dry-up pullbacks, rising lows,
      relative strength). It is a proxy — NOT confirmed institutional buying (no delivery / holding / bulk-deal data is used).
  • month / 5–90-day projection = this stock's own history (same calendar day → month end, and all windows of the same length):
      sample size always shown, < 8 = LOW SAMPLE. Target-touch frequency is kept separate from finish-above frequency.
  • pattern match = cosine similarity of the last 30 normalised closes + volume vs every past 30-day window of the universe →
      what happened next (the matches are past data, the outcome is not a promise).
NOT here (no data source in the terminal, never guessed): fundamentals, delivery %, FII / DII / MF / promoter holdings, bulk / block deals,
insider trades, futures rollover / basis history, IV rank history, ML model zoo (XGBoost / LSTM …), intraday 4h / 1h multi-timeframe.
"""
import math

import numpy as np
import pandas as pd

FWD = 20
BIG_UP, BIG_DN = 10.0, 7.0          # backtest: +10 % touched before −7 % inside 20 sessions = BIG win
MOVE20 = 20.0                       # pre-big-move study: +20 % max gain within 20 sessions
LOW_N = 8


# ───────────────────────── indicators ─────────────────────────
def ema(s, n):
    return s.ewm(span=n, adjust=False).mean()


def sma(s, n):
    return s.rolling(n, min_periods=n).mean()


def atr(d, n=14):
    pc = d["close"].shift()
    tr = pd.concat([d["high"] - d["low"], (d["high"] - pc).abs(), (d["low"] - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


def rsi(c, n=14):
    x = c.diff()
    up = x.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-x.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def frame(df):
    """daily OHLCV → indicator frame (all causal: each row only uses data up to that row)."""
    d = df[["open", "high", "low", "close", "volume"]].astype(float).copy()
    d = d[~d.index.duplicated(keep="last")].sort_index()
    c, h, l, v = d["close"], d["high"], d["low"], d["volume"]
    d["ema20"], d["ema50"] = ema(c, 20), ema(c, 50)
    d["sma50"], d["sma150"], d["sma200"] = sma(c, 50), sma(c, 150), sma(c, 200)
    d["atr"] = atr(d, 14)
    d["atr10"], d["atr50"] = atr(d, 10), atr(d, 50)
    d["rsi"] = rsi(c)
    d["vavg"] = v.rolling(50, min_periods=20).mean()
    d["rv"] = v / d["vavg"]
    m20, s20 = c.rolling(20).mean(), c.rolling(20).std(ddof=0)
    d["bbw"] = 4 * s20 / m20
    d["bbw_rank"] = d["bbw"].rolling(120, min_periods=60).rank(pct=True)
    kc = 1.5 * atr(d, 20)
    d["ttm_on"] = (m20 + 2 * s20 < m20 + kc) & (m20 - 2 * s20 > m20 - kc)
    d["hh20"], d["ll20"] = h.rolling(20).max().shift(), l.rolling(20).min().shift()
    d["hh55"], d["ll55"] = h.rolling(55).max().shift(), l.rolling(55).min().shift()
    d["hh250"], d["ll250"] = h.rolling(250, min_periods=200).max().shift(), l.rolling(250, min_periods=200).min().shift()
    d["hh_all"] = h.cummax().shift()
    d["ll_all"] = l.cummin().shift()
    # multi-year resistance = highest high of the window that ended 60 sessions ago (an old ceiling, not the latest swing)
    d["hh_old"] = h.shift(60).rolling(750, min_periods=250).max()
    d["ll_old"] = l.shift(60).rolling(750, min_periods=250).min()
    rng = (h - l).replace(0, np.nan)
    d["clv"] = ((c - l) - (h - c)) / rng
    d["obv"] = (np.sign(c.diff()).fillna(0) * v).cumsum()
    d["adl"] = (d["clv"].fillna(0) * v).cumsum()
    d["cmf"] = (d["clv"].fillna(0) * v).rolling(20).sum() / v.rolling(20).sum()
    tp = (h + l + c) / 3
    mf = tp * v
    pos = mf.where(tp > tp.shift(), 0).rolling(14).sum()
    neg = mf.where(tp < tp.shift(), 0).rolling(14).sum()
    d["mfi"] = 100 - 100 / (1 + pos / neg.replace(0, np.nan))
    d["tr"] = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    d["nr7"] = d["tr"] <= d["tr"].rolling(7).min()
    d["inside"] = (h <= h.shift()) & (l >= l.shift())
    # calendar levels (previous week / month, closed)
    wk = d.index.to_period("W")
    mo = d.index.to_period("M")
    wh = h.groupby(wk).max()
    wl = l.groupby(wk).min()
    mh = h.groupby(mo).max()
    ml = l.groupby(mo).min()
    d["pwh"] = [wh.get(p - 1, np.nan) for p in wk]
    d["pwl"] = [wl.get(p - 1, np.nan) for p in wk]
    d["pmh"] = [mh.get(p - 1, np.nan) for p in mo]
    d["pml"] = [ml.get(p - 1, np.nan) for p in mo]
    return d


def with_rs(d, nifty):
    """relative strength vs NIFTY (63-day and 21-day return difference, %)."""
    if nifty is None or not len(nifty):
        d["rs63"] = d["rs21"] = np.nan
        return d
    n = nifty["close"].reindex(d.index).ffill()
    d["rs63"] = (d["close"].pct_change(63) - n.pct_change(63)) * 100
    d["rs21"] = (d["close"].pct_change(21) - n.pct_change(21)) * 100
    return d


# ───────────────────────── strategies (measurable, causal) ─────────────────────────
def signals(d):
    """→ DataFrame of bool columns, one per strategy. Every rule uses CLOSED candles up to that day only."""
    c, h, l, o, v = d["close"], d["high"], d["low"], d["open"], d["volume"]
    rv = d["rv"]
    up_close = (c - l) >= 0.6 * (h - l)
    dn_close = (h - c) >= 0.6 * (h - l)
    S = {}
    tt = ((c > d["sma150"]) & (d["sma150"] > d["sma200"]) & (d["sma200"] > d["sma200"].shift(20)) & (d["sma50"] > d["sma150"])
          & (c > d["sma50"]) & (c >= 1.3 * d["ll250"]) & (c >= 0.75 * d["hh250"]) & (d["rs63"].fillna(0) > 0))
    S["Minervini Trend Template"] = tt & ~tt.shift().fillna(False).astype(bool)
    # VCP proxy: 3 shrinking pullbacks (range of 3 consecutive 15-day blocks contracting) + volume dry-up + break of the pivot
    r1 = (h.rolling(15).max() - l.rolling(15).min()) / c
    r2, r3 = r1.shift(15), r1.shift(30)
    vcp_base = (r1 < r2) & (r2 < r3) & (r1 < 0.10) & (v.rolling(10).mean() < 0.8 * d["vavg"])
    S["VCP breakout"] = vcp_base.shift().fillna(False).astype(bool) & (c > h.rolling(15).max().shift()) & (rv >= 1.4)
    stage2 = (c > d["sma150"]) & (c.shift() <= d["sma150"].shift()) & (d["sma150"] >= d["sma150"].shift(10)) & (rv >= 1.8)
    S["Weinstein Stage 2 breakout"] = stage2
    box_ok = ((h.rolling(15).max() - l.rolling(15).min()) / c).shift() <= 0.12
    S["Darvas box breakout"] = box_ok & (c > h.rolling(15).max().shift()) & (rv >= 1.5)
    S["Turtle 55-day breakout"] = c > d["hh55"]
    S["Donchian 20 breakout"] = (c > d["hh20"]) & (c.shift() <= d["hh20"].shift())
    S["BB squeeze breakout"] = (d["bbw_rank"].shift() <= 0.10) & (c > d["hh20"])
    S["TTM squeeze fire (up)"] = d["ttm_on"].shift().fillna(False).astype(bool) & ~d["ttm_on"] & (c > d["ema20"]) & (c > c.shift())
    S["ATR contraction breakout"] = ((d["atr10"] / d["atr50"]).shift() < 0.7) & (c > d["hh20"])
    S["NR7 breakout"] = d["nr7"].shift().fillna(False).astype(bool) & (c > h.shift())
    S["Inside bar breakout"] = d["inside"].shift().fillna(False).astype(bool) & (c > h.shift(2))
    downv = v.where(c < c.shift(), 0).rolling(10).max().shift()
    S["Pocket pivot"] = (c > c.shift()) & (v > downv) & (c > d["sma50"]) & (c > d["ema20"])
    gap = o / c.shift() - 1
    S["Buyable gap up"] = (gap >= np.maximum(0.03, 0.75 * d["atr"].shift() / c.shift())) & (rv >= 1.5) & up_close
    S["52-week high breakout"] = (c > d["hh250"]) & (c.shift() <= d["hh250"].shift())
    S["All-time high breakout"] = (c > d["hh_all"]) & (c.shift() <= d["hh_all"].shift()) & d["hh250"].notna()
    S["Multi-year resistance breakout"] = (c > d["hh_old"]) & (c.shift() <= d["hh_old"].shift())
    S["Previous month high breakout"] = (c > d["pmh"]) & (c.shift() <= d["pmh"].shift())
    S["Previous week high breakout"] = (c > d["pwh"]) & (c.shift() <= d["pwh"].shift()) & (rv >= 1.3)
    S["Range expansion (up)"] = (d["tr"] >= 2 * d["atr"].shift()) & up_close & (c > c.shift())
    base = ((h.rolling(25).max() - l.rolling(25).min()) / c).shift() <= 0.15
    S["Flat base breakout"] = base & (c > h.rolling(25).max().shift()) & (rv >= 1.3)
    # breakout retest: a 20-day breakout 3–10 days ago, price came back within 2 % of that level and closed up today
    lvl = d["hh20"].where(c > d["hh20"]).ffill(limit=10)
    brk_age = (c > d["hh20"]).astype(int).replace(0, np.nan).ffill(limit=10).notna()
    S["Breakout retest"] = brk_age & ~(c > d["hh20"]) & (l <= lvl * 1.02) & (c > lvl) & (c > o)
    # double bottom: two lows within 3 %, 10–60 days apart, now closing above the high between them
    lo20 = l.rolling(10).min()
    prev_lo = lo20.shift(15).rolling(45).min()
    neck = h.rolling(30).max().shift()
    S["Double bottom"] = ((lo20 - prev_lo).abs() / prev_lo <= 0.03) & (c > neck) & (c.shift() <= neck.shift())
    # ── bearish mirrors ──
    S["52-week low breakdown"] = (c < d["ll250"]) & (c.shift() >= d["ll250"].shift())
    S["Donchian 20 breakdown"] = (c < d["ll20"]) & (c.shift() >= d["ll20"].shift())
    S["Previous month low breakdown"] = (c < d["pml"]) & (c.shift() >= d["pml"].shift())
    S["Range expansion (down)"] = (d["tr"] >= 2 * d["atr"].shift()) & dn_close & (c < c.shift())
    S["Failed breakout (bearish)"] = ((c.shift(1) > d["hh20"].shift(1)) | (c.shift(2) > d["hh20"].shift(2))) & (c < d["hh20"].shift(3)) & (c < o)
    S["Multi-year support breakdown"] = (c < d["ll_old"]) & (c.shift() >= d["ll_old"].shift())
    out = pd.DataFrame(S, index=d.index).fillna(False).astype(bool)
    return out


BEAR = {"52-week low breakdown", "Donchian 20 breakdown", "Previous month low breakdown", "Range expansion (down)",
        "Failed breakout (bearish)", "Multi-year support breakdown"}


# ───────────────────────── forward outcomes (for backtest only) ─────────────────────────
def forward(d, n=FWD, up=None, dn=None):
    """per day: max gain / max loss over the NEXT n sessions (from that day's close), n-day return, and whether +up % came before −dn %.
    Vectorised (sliding windows). Used ONLY to score past signals — never as an input to a live signal."""
    up = BIG_UP if up is None else up
    dn = BIG_DN if dn is None else dn
    from numpy.lib.stride_tricks import sliding_window_view as sw
    c = d["close"].values.astype(float)
    h = d["high"].values.astype(float)
    l = d["low"].values.astype(float)
    N = len(c)
    mfe = np.full(N, np.nan)
    mae = np.full(N, np.nan)
    ret = np.full(N, np.nan)
    big = np.full(N, np.nan)
    bigd = np.full(N, np.nan)
    if N > n + 1:
        m = N - n
        Hw = sw(h[1:], n)[:m]
        Lw = sw(l[1:], n)[:m]
        e = c[:m][:, None]
        mfe[:m] = (Hw.max(1) / c[:m] - 1) * 100
        mae[:m] = (Lw.min(1) / c[:m] - 1) * 100
        ret[:m] = (c[n:n + m] / c[:m] - 1) * 100

        def first(mask):
            anyh = mask.any(1)
            return np.where(anyh, mask.argmax(1), 999)
        u = first(Hw >= e * (1 + up / 100))
        dd = first(Lw <= e * (1 - dn / 100))
        big[:m] = (u < dd).astype(float)                   # same-bar touch of both = loss (conservative)
        d2 = first(Lw <= e * (1 - up / 100))
        u2 = first(Hw >= e * (1 + dn / 100))
        bigd[:m] = (d2 < u2).astype(float)
    return pd.DataFrame({"mfe": mfe, "mae": mae, "ret": ret, "big": big, "bigd": bigd}, index=d.index)


# ───────────────────────── accumulation / distribution evidence ─────────────────────────
def accumulation(d):
    """0–100 evidence (price + volume proxies only). Returns (score, dist_score, parts)."""
    x = d.iloc[-1]
    c = d["close"]
    p = []

    def add(name, w, val, txt):
        p.append([name, round(w * max(0.0, min(1.0, val))), w, txt])
    obv_s = (d["obv"].iloc[-1] - d["obv"].iloc[-21]) / (d["volume"].iloc[-21:].sum() or 1)
    add("OBV rising (20 d)", 15, obv_s / 0.3 + 0.5, f"{obv_s:+.2f}")
    add("Chaikin money flow", 15, (x["cmf"] + 0.05) / 0.2, f"CMF {x['cmf']:+.2f}")
    adl_s = d["adl"].iloc[-1] > d["adl"].iloc[-21]
    add("A/D line rising", 10, 1.0 if adl_s else 0.0, "✓" if adl_s else "✗")
    mfi = x["mfi"] if pd.notna(x["mfi"]) else 50
    add("Money flow index 50–80", 10, 1.0 if 50 <= mfi <= 80 else 0.5 if 45 <= mfi < 50 else 0.0, f"MFI {mfi:.0f}")
    last = d.iloc[-30:]
    upv = last["volume"][last["close"] > last["close"].shift()].mean()
    dnv = last["volume"][last["close"] < last["close"].shift()].mean()
    ratio = (upv / dnv) if dnv and not math.isnan(dnv) and not math.isnan(upv) else 1.0
    add("Up-day volume > pullback volume", 15, (ratio - 0.9) / 0.6, f"{ratio:.2f}×")
    lows = [d["low"].iloc[-60:-40].min(), d["low"].iloc[-40:-20].min(), d["low"].iloc[-20:].min()]
    rising = lows[0] < lows[1] < lows[2]
    add("Rising lows (3 × 20 d)", 15, 1.0 if rising else 0.5 if lows[1] < lows[2] else 0.0, " → ".join(f"{v:,.0f}" for v in lows))
    rs = x.get("rs21")
    rs63 = x.get("rs63")
    add("Relative strength improving", 10, 1.0 if (pd.notna(rs) and pd.notna(rs63) and rs > 0 and rs > rs63 / 3) else 0.5 if pd.notna(rs) and rs > 0 else 0.0,
        f"RS 21d {rs:+.1f} / 63d {rs63:+.1f}" if pd.notna(rs) and pd.notna(rs63) else "NIFTY data இல்லை")
    hvnr = ((last["rv"] >= 1.5) & ((last["high"] - last["low"]) <= 0.7 * last["atr"]) & (last["close"] >= last["open"])).sum()
    add("High-volume narrow-range up candles", 10, hvnr / 3, f"{int(hvnr)} in 30 d")
    acc = sum(r[1] for r in p)
    # distribution mirror
    dist = 0
    dist += 15 if obv_s < -0.1 else 0
    dist += 15 if x["cmf"] < -0.05 else 0
    dist += 10 if not adl_s else 0
    dist += 15 if ratio < 0.8 else 0
    dist += 15 if (lows[0] > lows[1] > lows[2]) else 0
    hi3 = [d["high"].iloc[-60:-40].max(), d["high"].iloc[-40:-20].max(), d["high"].iloc[-20:].max()]
    dist += 15 if hi3[0] > hi3[1] > hi3[2] else 0
    dist += 15 if (pd.notna(rs) and rs < 0) else 0
    # accumulation window: longest recent stretch with range ≤ 15 % that ended in the last 10 days
    start, lo_, hi_ = None, None, None
    for k in range(20, min(180, len(d) - 1), 5):
        w = d.iloc[-k:]
        if (w["high"].max() - w["low"].min()) / w["close"].iloc[-1] <= 0.18:
            start, lo_, hi_ = str(w.index[0].date()), float(w["low"].min()), float(w["high"].max())
        else:
            break
    return int(acc), int(min(100, dist)), p, {"start": start, "days": None if not start else int((d.index[-1] - pd.Timestamp(start)).days),
                                               "low": lo_, "high": hi_}


# ───────────────────────── structure, levels, stage ─────────────────────────
def pivots(d, k=5, look=250):
    w = d.iloc[-look:]
    H, L = w["high"].values, w["low"].values
    ph, pl = [], []
    for i in range(k, len(w) - k):
        if H[i] == H[i - k:i + k + 1].max():
            ph.append((w.index[i], float(H[i])))
        if L[i] == L[i - k:i + k + 1].min():
            pl.append((w.index[i], float(L[i])))
    return ph, pl


def levels(d):
    c = float(d["close"].iloc[-1])
    ph, pl = pivots(d)
    res = sorted({round(v, 2) for _, v in ph if v > c * 1.002})
    sup = sorted({round(v, 2) for _, v in pl if v < c * 0.998}, reverse=True)
    x = d.iloc[-1]
    for v in (x["hh250"], x["pmh"], x["pwh"]):
        if pd.notna(v) and v > c * 1.002:
            res.append(round(float(v), 2))
    for v in (x["ll250"], x["pml"], x["pwl"]):
        if pd.notna(v) and v < c * 0.998:
            sup.append(round(float(v), 2))
    res, sup = sorted(set(res)), sorted(set(sup), reverse=True)
    return res[:6], sup[:6], ph[-6:], pl[-6:]


def stage(d, acc, dist, sig_today):
    """7-stage pipeline (bull) + bear mirror. → (stage_no, label, side, reasons)."""
    x = d.iloc[-1]
    c = float(x["close"])
    res, sup, ph, pl = levels(d)
    r1 = res[0] if res else None
    s1 = sup[0] if sup else None
    dr = (r1 / c - 1) * 100 if r1 else None
    ds = (1 - s1 / c) * 100 if s1 else None
    tight5 = (d["high"].iloc[-5:].max() - d["low"].iloc[-5:].min()) / c * 100
    squeeze = bool((pd.notna(x["bbw_rank"]) and x["bbw_rank"] <= 0.2) or x["ttm_on"] or (x["atr10"] / x["atr50"] < 0.75))
    hl = len(pl) >= 2 and pl[-1][1] > pl[-2][1]
    hh = len(ph) >= 2 and ph[-1][1] > ph[-2][1]
    lh = len(ph) >= 2 and ph[-1][1] < ph[-2][1]
    ll = len(pl) >= 2 and pl[-1][1] < pl[-2][1]
    up_tr = c > x["ema20"] > x["ema50"]
    dn_tr = c < x["ema20"] < x["ema50"]
    bull_today = [k for k in sig_today if k not in BEAR]
    bear_today = [k for k in sig_today if k in BEAR]
    why = []
    rsi_div = d["close"].iloc[-1] >= d["close"].iloc[-30:].max() * 0.99 and d["rsi"].iloc[-1] < d["rsi"].iloc[-30:].max() - 8
    # bearish side first when it clearly dominates
    if dist >= 55 and (lh or rsi_div) and c < x["ema20"]:
        return 7, "🔻 Distribution / Exit", "BEAR", ["distribution score " + str(dist), "lower high" if lh else "RSI divergence", "EMA20 கீழ close"]
    if bear_today and (x["rv"] >= 1.3):
        return 4, "🔻 Breakdown confirmed", "BEAR", bear_today[:3] + [f"volume {x['rv']:.1f}×"]
    if dn_tr and lh and ll and (x.get("rs21") if pd.notna(x.get("rs21")) else 0) < 0:
        return 6, "🔻 Strong bearish trend", "BEAR", ["LH + LL", "EMA20 < EMA50", "NIFTY-ஐ விட weak"]
    if ds is not None and ds < 2 and dn_tr and tight5 < 4:
        return 3, "🔻 Breakdown ready", "BEAR", [f"support ₹{s1:,.2f} {ds:.1f}% கீழ", f"5-day range {tight5:.1f}%"]
    # bullish pipeline
    if bull_today and x["rv"] >= 1.3:
        return 4, "🚀 Breakout confirmed", "BULL", bull_today[:3] + [f"volume {x['rv']:.1f}×"]
    if "Breakout retest" in sig_today:
        return 5, "🔁 Retest holding", "BULL", ["breakout level-ஐ retest பண்ணி மேல close"]
    if up_tr and hh and hl and (x.get("rs21") if pd.notna(x.get("rs21")) else 0) > 0:
        return 6, "📈 Momentum continuation", "BULL", ["HH + HL", "EMA20 > EMA50", "NIFTY-ஐ விட strong"]
    if dr is not None and dr < 2 and tight5 < 5 and c > x["ema20"]:
        return 3, "🎯 Breakout ready", "BULL", [f"resistance ₹{r1:,.2f} வெறும் {dr:.1f}% மேல", f"5-day range {tight5:.1f}%"]
    if squeeze and hl and dr is not None and dr < 8:
        return 2, "🧩 Breakout forming", "BULL", ["volatility squeeze", "higher lows", f"resistance {dr:.1f}% மேல"]
    if acc >= 60 and dr is not None and 2 <= dr <= 8:
        return 1, "🌱 Early accumulation", "BULL", [f"accumulation {acc}/100", f"resistance {dr:.1f}% மேல"]
    if dist >= 55:
        return 7, "⚠ Distribution signs", "BEAR", [f"distribution {dist}/100"]
    return 0, "— neutral", "NONE", []


def trendlines(d, look=180, k=4):
    """🤖 auto trendlines from CONFIRMED pivots (k bars each side). Resistance = line through the last two pivot highs that no CLOSE
    crossed between them; support = same with pivot lows. → points as (date, price) + today's value of the extended line."""
    w = d.iloc[-look:]
    n = len(w)
    H, L, C = w["high"].values, w["low"].values, w["close"].values
    ph = [i for i in range(k, n - k) if H[i] == H[i - k:i + k + 1].max()]
    pl = [i for i in range(k, n - k) if L[i] == L[i - k:i + k + 1].min()]

    def fit(idx, arr, above):
        for a_ in range(len(idx) - 1, 0, -1):
            for b_ in range(a_ - 1, max(-1, a_ - 5), -1):
                i, j = idx[b_], idx[a_]
                if j - i < 8:
                    continue
                slope = (arr[j] - arr[i]) / (j - i)
                line = arr[i] + slope * (np.arange(i, j + 1) - i)
                seg = C[i:j + 1]
                if (above and (seg > line * 1.003).any()) or (not above and (seg < line * 0.997).any()):
                    continue
                now = arr[i] + slope * (n - 1 - i)
                return {"p1": [str(w.index[i].date()), round(float(arr[i]), 2)], "p2": [str(w.index[j].date()), round(float(arr[j]), 2)],
                        "now": round(float(now), 2), "slope_pct": round(float(slope / arr[j] * 100), 3),
                        "broken": bool(C[-1] > now) if above else bool(C[-1] < now)}
        return None
    return {"res": fit(ph, H, True), "sup": fit(pl, L, False)}


def zones(d, look=250, k=4):
    """price ZONES (not single lines): confirmed pivot highs + lows clustered within 0.6 × ATR → [low, high] band, strength = touches."""
    w = d.iloc[-look:]
    a = float(d["atr"].iloc[-1]) or float(w["close"].iloc[-1]) * 0.02
    H, L = w["high"].values, w["low"].values
    pts = [float(H[i]) for i in range(k, len(w) - k) if H[i] == H[i - k:i + k + 1].max()]
    pts += [float(L[i]) for i in range(k, len(w) - k) if L[i] == L[i - k:i + k + 1].min()]
    for col in ("hh250", "ll250"):
        v = d[col].iloc[-1]
        if pd.notna(v):
            pts.append(float(v))
    pts.sort()
    Z, cur = [], []
    for p_ in pts:
        if cur and p_ - cur[0] > 0.8 * a:
            Z.append(cur)
            cur = []
        cur.append(p_)
    if cur:
        Z.append(cur)
    out = []
    for z in Z:
        lo, hi = min(z), max(z)
        if hi - lo < 0.3 * a:
            mid = (hi + lo) / 2
            lo, hi = mid - 0.15 * a, mid + 0.15 * a
        out.append({"lo": round(lo, 2), "hi": round(hi, 2), "touches": len(z)})
    c = float(d["close"].iloc[-1])
    inside = [z for z in out if z["lo"] <= c <= z["hi"]]
    # price INSIDE a zone: its upper part acts as resistance, its lower part as support (so the nearest level is never skipped)
    for z in inside:
        if z["hi"] - c >= 0.2 * a:
            out.append({"lo": round(c + 0.05 * a, 2), "hi": z["hi"], "touches": z["touches"], "inside": True})
        if c - z["lo"] >= 0.75 * a:                     # a support right under the price = whipsaw → only when ≥ 0.75 ATR below
            out.append({"lo": z["lo"], "hi": round(c - 0.5 * a, 2), "touches": z["touches"], "inside": True})
    res = sorted([z for z in out if z["lo"] > c], key=lambda z: z["lo"])
    sup = sorted([z for z in out if z["hi"] < c and c - z["lo"] >= 0.75 * a], key=lambda z: -z["hi"])
    return {"res": res[:4], "sup": sup[:4], "inside": inside[:1], "atr": round(a, 2)}


def story(d, s):
    """TMPV-style read-out: zones → BULLISH ABOVE / BEARISH BELOW plans + plain-language bullets + 4 tiles. All from the candles."""
    Z = zones(d)
    c = float(d["close"].iloc[-1])
    a = Z["atr"]
    R, Sp = Z["res"], Z["sup"]
    r1, r2 = (R + [None, None])[:2]
    s1, s2 = (Sp + [None, None])[:2]
    # bull: above the nearest resistance zone's LOW edge
    bt = (r1["hi"] if r1.get("inside") or r1["lo"] - c < 0.3 * a else r1["lo"]) if r1 else c + 1.5 * a
    bT = [r1["hi"] if r1 and r1["hi"] - bt >= 0.7 * a else bt + 1.5 * a]
    bT.append(r2["lo"] if r2 and r2["lo"] > bT[0] + 0.5 * a else bT[0] + 1.5 * a)
    bT.append(r2["hi"] if r2 and r2["hi"] > bT[1] + 0.5 * a else bT[1] + 1.5 * a)
    bstop = s1["hi"] if s1 and bt - s1["hi"] <= 3.5 * a else bt - 2 * a
    # bear: below the nearest support zone's LOW edge
    st = s1["lo"] if s1 else c - 1.5 * a
    sT = [s2["hi"] if s2 and st - s2["hi"] >= 0.7 * a else st - 1.5 * a]
    sT.append(s2["lo"] if s2 and s2["lo"] < sT[0] - 0.5 * a else sT[0] - 1.5 * a)
    sT.append(sT[1] - 1.5 * a)
    sstop = min(c, r1["lo"]) if r1 else c
    ph, pl = pivots(d, k=4, look=120)
    lh = len(ph) >= 2 and ph[-1][1] < ph[-2][1]
    ll = len(pl) >= 2 and pl[-1][1] < pl[-2][1]
    hh = len(ph) >= 2 and ph[-1][1] > ph[-2][1]
    hl = len(pl) >= 2 and pl[-1][1] > pl[-2][1]
    x = d.iloc[-1]
    struct = ("Higher highs + higher lows (uptrend)" if hh and hl else "Lower highs + lower lows (downtrend)" if lh and ll
              else "Lower highs (selling on rallies)" if lh else "Higher lows (buying on dips)" if hl else "Sideways range")
    trend = "UP" if c > x["ema50"] > x["sma200"] else "DOWN" if c < x["ema50"] < x["sma200"] else "SIDE"
    rsi_ = float(x["rsi"]) if pd.notna(x["rsi"]) else 50
    mom = int(max(0, min(100, rsi_ * 0.6 + (20 if c > x["ema20"] else 0) + (20 if x["ema20"] > d["ema20"].iloc[-6] else 0))))
    mom_lbl = "Strong — buyers in control" if mom >= 70 else "Positive" if mom >= 55 else "Weak — sellers in control" if mom < 40 else "Neutral"
    zt = lambda z: f"₹{z['lo']:,.0f}–{z['hi']:,.0f}" if z else "—"
    near_s = s1 and (c - s1["hi"]) <= 1.2 * a
    near_r = r1 and (r1["lo"] - c) <= 1.2 * a
    big = [("Stock clear uptrend-ல (EMA50 > SMA200 மேல)" if trend == "UP" else "Stock downtrend-ல (EMA50 < SMA200 கீழ)" if trend == "DOWN" else "Stock sideways / தெளிவான trend இல்லை"),
           struct,
           (f"Price support zone {zt(s1)} அருகில்" if near_s else f"Price resistance zone {zt(r1)} அருகில்" if near_r else f"Price இரண்டு zones நடுவுல ({zt(s1)} ↔ {zt(r1)})"),
           f"Sellers active: {zt(r1)}" + (f" · major resistance {zt(r2)}" if r2 else ""),
           (f"Trend மாற {zt(r1)} மேல strong breakout வேணும்" if trend != "UP" else f"Trend தொடர {zt(s1)} hold ஆகணும்")]
    what = [struct.split(" (")[0] + " உருவாகுது",
            f"கடைசி 20 நாள் range ₹{d['low'].iloc[-20:].min():,.0f}–{d['high'].iloc[-20:].max():,.0f}",
            f"₹{bt:,.0f} மேல daily close → fresh upside ({' → '.join(f'{t:,.0f}' for t in bT)})",
            f"₹{st:,.0f} கீழ close → downside ({' → '.join(f'{t:,.0f}' for t in sT)})"]
    if s.get("today"):
        what.append("இன்னைக்கு signals: " + ", ".join(s["today"][:3]))
    take = [(f"Bias bullish — ₹{st:,.0f} கீழ போகாத வரைக்கும்" if trend == "UP" else f"Bias bearish — ₹{bt:,.0f} உடைக்காத வரைக்கும்" if trend == "DOWN"
             else f"₹{st:,.0f}–₹{bt:,.0f} range-க்குள்ள காத்திருங்க"),
            f"{zt(s1)} = key support ({s1['touches'] if s1 else 0} தடவை தொட்டது)",
            f"Upside-க்கு ₹{bt:,.0f} மேல volume-ஓட breakout பாருங்க",
            "Daily candle close confirmation-க்கு அப்புறம் தான் entry"]
    return {"zones": Z, "bull": {"trigger": round(bt, 2), "targets": [round(t, 2) for t in bT], "stop": round(bstop, 2)},
            "bear": {"trigger": round(st, 2), "targets": [round(max(t, 0.01), 2) for t in sT], "stop": round(sstop, 2)},
            "big": big, "what": what, "take": take,
            "tiles": {"structure": struct, "bias": ("Bullish above ₹%s" % f"{st:,.0f}") if trend == "UP" else ("Bearish till ₹%s" % f"{bt:,.0f}") if trend == "DOWN" else f"Range ₹{st:,.0f}–{bt:,.0f}",
                      "support": f"{zt(s1)} · {s1['touches'] if s1 else 0} touches" if s1 else "—", "momentum": mom, "momentum_lbl": mom_lbl}}


def smc(d, look=160, k=3):
    """daily Smart-Money read (price-action interpretation, NOT confirmed institutional orders):
    BOS / CHoCH from confirmed swings · liquidity sweeps · last un-mitigated order blocks · un-filled fair-value gaps · volume spikes ·
    lifecycle markers (🟡 pocket pivot → 🟢 breakout → 🔵 retest → 🔴 failed) · STRONG BUY / SELL days."""
    if "rs63" not in d:
        d = with_rs(d.copy(), None)
    w = d.iloc[-look:]
    n = len(w)
    O, H, L, C, V = (w[c].values for c in ("open", "high", "low", "close", "volume"))
    av = w["vavg"].values
    T = [str(i.date()) for i in w.index]
    sh = [i for i in range(k, n - k) if H[i] == H[i - k:i + k + 1].max()]
    sl = [i for i in range(k, n - k) if L[i] == L[i - k:i + k + 1].min()]
    marks, events = [], []
    trend = 0
    last_h = last_l = None
    hi_i = lo_i = 0
    for i in range(n):
        while hi_i < len(sh) and sh[hi_i] + k <= i:          # a swing is only known k bars after it
            last_h = sh[hi_i]
            hi_i += 1
        while lo_i < len(sl) and sl[lo_i] + k <= i:
            last_l = sl[lo_i]
            lo_i += 1
        if last_h is not None and C[i] > H[last_h] and (i == 0 or C[i - 1] <= H[last_h]):
            kind = "BOS" if trend >= 0 else "CHoCH"
            events.append({"t": T[i], "kind": kind, "side": "UP", "price": round(float(H[last_h]), 2)})
            trend = 1
            # bullish order block = last down candle before the move
            for j in range(i - 1, max(-1, i - 12), -1):
                if C[j] < O[j]:
                    events[-1]["ob"] = {"lo": round(float(L[j]), 2), "hi": round(float(H[j]), 2), "t": T[j], "side": "UP"}
                    break
        if last_l is not None and C[i] < L[last_l] and (i == 0 or C[i - 1] >= L[last_l]):
            kind = "BOS" if trend <= 0 else "CHoCH"
            events.append({"t": T[i], "kind": kind, "side": "DN", "price": round(float(L[last_l]), 2)})
            trend = -1
            for j in range(i - 1, max(-1, i - 12), -1):
                if C[j] > O[j]:
                    events[-1]["ob"] = {"lo": round(float(L[j]), 2), "hi": round(float(H[j]), 2), "t": T[j], "side": "DN"}
                    break
        # liquidity sweep: wick through the last swing, close back inside
        if last_l is not None and L[i] < L[last_l] and C[i] > L[last_l]:
            marks.append({"t": T[i], "kind": "SWEEP_UP", "price": round(float(L[i]), 2)})
        if last_h is not None and H[i] > H[last_h] and C[i] < H[last_h]:
            marks.append({"t": T[i], "kind": "SWEEP_DN", "price": round(float(H[i]), 2)})
        if av[i] and V[i] >= 2.5 * av[i]:
            marks.append({"t": T[i], "kind": "VOLSPIKE", "price": round(float(H[i] if C[i] >= O[i] else L[i]), 2), "x": round(float(V[i] / av[i]), 1)})
    # order blocks still un-mitigated (price never CLOSED through them afterwards)
    obs = []
    for e in reversed(events):
        ob = e.get("ob")
        if not ob:
            continue
        j = T.index(ob["t"])
        after = C[j + 1:]
        if (ob["side"] == "UP" and (after < ob["lo"]).any()) or (ob["side"] == "DN" and (after > ob["hi"]).any()):
            continue
        obs.append(ob)
        if len(obs) >= 4:
            break
    fvg = []
    for i in range(n - 1, 2, -1):
        if L[i] > H[i - 2] and (L[i + 1:] > H[i - 2]).all() if i + 1 < n else L[i] > H[i - 2]:
            fvg.append({"lo": round(float(H[i - 2]), 2), "hi": round(float(L[i]), 2), "t": T[i - 1], "side": "UP"})
        elif H[i] < L[i - 2] and ((H[i + 1:] < L[i - 2]).all() if i + 1 < n else True):
            fvg.append({"lo": round(float(H[i]), 2), "hi": round(float(L[i - 2]), 2), "t": T[i - 1], "side": "DN"})
        if len(fvg) >= 4:
            break
    # lifecycle from the strategy signals (same causal rules as the backtest)
    S = signals(d).iloc[-look:]
    life = []
    for t_, row in S.iterrows():
        tt = str(t_.date())
        if row.get("Failed breakout (bearish)"):
            life.append({"t": tt, "kind": "FAILED"})
        elif row.get("Breakout retest"):
            life.append({"t": tt, "kind": "RETEST"})
        elif row.get("52-week high breakout") or row.get("Donchian 20 breakout") or row.get("Flat base breakout") or row.get("Darvas box breakout") \
                or row.get("All-time high breakout") or row.get("VCP breakout"):
            life.append({"t": tt, "kind": "BREAKOUT"})
        elif row.get("Pocket pivot"):
            life.append({"t": tt, "kind": "POCKET"})
    # STRONG BUY / SELL days: ≥ 3 of 5 agree on that close
    strong = []
    e20, e50, rv = w["ema20"].values, w["ema50"].values, w["rv"].values
    ev_up = {e["t"] for e in events if e["side"] == "UP"}
    ev_dn = {e["t"] for e in events if e["side"] == "DN"}
    brk = {x["t"] for x in life if x["kind"] == "BREAKOUT"}
    for i in range(n):
        up = [T[i] in brk, rv[i] >= 1.8, C[i] > e20[i] > e50[i], T[i] in ev_up, C[i] >= H[i] - 0.25 * (H[i] - L[i])]
        dn = [S["Donchian 20 breakdown"].iloc[i] or S["52-week low breakdown"].iloc[i], rv[i] >= 1.8, C[i] < e20[i] < e50[i], T[i] in ev_dn,
              C[i] <= L[i] + 0.25 * (H[i] - L[i])]
        if sum(up) >= 4:
            strong.append({"t": T[i], "kind": "STRONG_BUY", "n": int(sum(up))})
        elif sum(dn) >= 4:
            strong.append({"t": T[i], "kind": "STRONG_SELL", "n": int(sum(dn))})
    # keep the chart clean: last 60 sessions, one of a kind per 5 sessions, few sweeps / spikes
    cut = T[max(0, n - 60)]

    def thin(rows, gap=5, cap=6):
        out, lastk = [], {}
        for r in rows:
            if r["t"] < cut:
                continue
            i = T.index(r["t"])
            if r["kind"] in lastk and i - lastk[r["kind"]] < gap:
                continue
            lastk[r["kind"]] = i
            out.append(r)
        return out[-cap:]
    sw_ = thin([m for m in marks if m["kind"].startswith("SWEEP")], 8, 2)
    vs_ = thin([m for m in marks if m["kind"] == "VOLSPIKE"], 5, 3)
    return {"events": thin(events, 5, 4), "marks": sorted(sw_ + vs_, key=lambda m: m["t"]), "obs": obs, "fvg": fvg,
            "life": thin(life, 5, 6), "strong": thin(strong, 5, 2)}


def monitor(d, st, sm):
    """SETUP MONITOR — one status from the dual plan + confirmations (all on the last CLOSED daily candle)."""
    c = float(d["close"].iloc[-1])
    x = d.iloc[-1]
    B, R = st["bull"], st["bear"]
    rv = float(x["rv"]) if pd.notna(x["rv"]) else 0
    life = sm.get("life") or []
    last5 = {e["kind"] for e in life if e["t"] >= str(d.index[-5].date())}
    if "FAILED" in last5:
        stt, col, why = "⚠ FAILED BREAKOUT", "#dc2626", "breakout-க்கு அப்புறம் level கீழ close — fake breakout, entry வேண்டாம்"
    elif c > B["trigger"] and rv >= 1.5:
        stt, col, why = "🟢 BREAKOUT CONFIRMED", "#16a34a", f"₹{B['trigger']:,.2f} மேல close + volume {rv:.1f}×"
    elif c > B["trigger"]:
        stt, col, why = "🟠 BREAKOUT — volume weak", "#f59e0b", f"மேல close ஆனா volume {rv:.1f}× (1.5× வேணும்) — fake breakout risk"
    elif life and life[-1]["kind"] == "BREAKOUT" and life[-1]["t"] == str(d.index[-1].date()):
        stt, col, why = "🟢 BREAKOUT SIGNAL — confirm பண்ணணும்", "#22c55e", f"இன்னைக்கு breakout signal; zone top ₹{B['trigger']:,.2f} மேல daily close + volume 1.5× வந்தா confirm"
    elif "RETEST" in last5:
        stt, col, why = "🔵 RETEST — ENTRY SETUP", "#0ea5e9", "breakout level-ஐ retest பண்ணி மேல close — stop base கீழ"
    elif c < R["trigger"]:
        stt, col, why = "🔴 BREAKDOWN", "#dc2626", f"₹{R['trigger']:,.2f} கீழ close"
    elif "POCKET" in last5:
        stt, col, why = "🟡 EARLY WATCH (pocket pivot)", "#eab308", "pocket pivot — base-க்குள்ள வாங்குறவங்க வர்றாங்க, breakout-க்கு காத்திரு"
    else:
        stt, col, why = "⏳ WAIT FOR CLOSE", "#eab308", f"₹{R['trigger']:,.2f} – ₹{B['trigger']:,.2f} range-க்குள்ள — daily close-க்கு காத்திரு"
    rng = max(B["trigger"] - R["trigger"], 1e-9)
    return {"status": stt, "color": col, "why": why, "pos": round(max(0.0, min(1.0, (c - R["trigger"]) / rng)) * 100),
            "confirm": [["Daily close", "✓ மேல" if c > B["trigger"] else "✓ கீழ" if c < R["trigger"] else "Pending"],
                        ["Volume", f"{rv:.1f}× / 1.5×"], ["Retest", "✓ seen" if "RETEST" in last5 else "Waiting"],
                        ["Fake-breakout check", "⚠ failed recently" if "FAILED" in last5 else "OK"]],
            "strong": (sm.get("strong") or [None])[-1]}


def targets(d, side):
    """trigger + 3 targets from the base (measured move) and ATR; stop = base / swing invalidation."""
    c = float(d["close"].iloc[-1])
    a = float(d["atr"].iloc[-1])
    res, sup, ph, pl = levels(d)
    w = d.iloc[-40:]
    bh, bl = float(w["high"].max()), float(w["low"].min())
    height = max(bh - bl, 2 * a)
    if side == "BEAR":
        trig = sup[0] if sup else bl
        if trig >= c:
            trig = min(c, bl)
        T = [trig - 1.5 * a, trig - 3 * a, trig - max(3.5 * a, min(5 * a, height))]
        real = [x for x in sup if x < trig * 0.997]
        for i in range(3):
            near = [x for x in real if abs(x - T[i]) <= 0.6 * a]
            if near:
                T[i] = near[0]
        T = sorted(T, reverse=True)
        stop = min(bh, trig + 2 * a, c + 2.5 * a)
        return {"trigger": round(trig, 2), "targets": [round(max(t, 0.01), 2) for t in T], "stop": round(stop, 2), "base": [round(bl, 2), round(bh, 2)],
                "atr": round(a, 2), "rr1": round((trig - T[0]) / max(stop - trig, 1e-9), 2)}
    trig = res[0] if res and res[0] < c * 1.15 else bh
    if trig <= c:                                       # already broken out → next resistance / recent high is the trigger
        trig = max(c, bh)
    # v210: realistic targets — 1.5 / 3 / min(5 ATR, base height) above the trigger, snapped to a REAL resistance when one sits in range
    T = [trig + 1.5 * a, trig + 3 * a, trig + max(3.5 * a, min(5 * a, height))]
    real = [r for r in res if r > trig * 1.003]
    for i in range(3):
        near = [r for r in real if abs(r - T[i]) <= 0.6 * a]
        if near:
            T[i] = near[0]
    T = sorted(T)
    stop = max(bl, trig - 2 * a, c - 2.5 * a)
    return {"trigger": round(trig, 2), "targets": [round(t, 2) for t in T], "stop": round(stop, 2), "base": [round(bl, 2), round(bh, 2)],
            "atr": round(a, 2), "rr1": round((T[0] - trig) / max(trig - stop, 1e-9), 2)}


def mtf(d):
    def lab(s):
        if len(s) < 25:
            return "data குறைவு"
        c, e1, e2 = s["close"].iloc[-1], ema(s["close"], 10).iloc[-1], ema(s["close"], 20).iloc[-1]
        if c > e1 > e2:
            return "Strong Bullish" if s["close"].iloc[-1] > s["close"].iloc[-6] * 1.05 else "Bullish"
        if c < e1 < e2:
            return "Strong Bearish" if s["close"].iloc[-1] < s["close"].iloc[-6] * 0.95 else "Bearish"
        return "Sideways"
    agg = {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}
    return {"Monthly": lab(d.resample("ME").agg(agg).dropna()), "Weekly": lab(d.resample("W").agg(agg).dropna()), "Daily": lab(d)}


# ───────────────────────── projections (this stock's own history) ─────────────────────────
def projection(d):
    c = d["close"]
    last = d.index[-1]
    cur = float(c.iloc[-1])
    mstart = d[d.index.to_period("M") == last.to_period("M")]
    bdays_left = len(pd.bdate_range(last + pd.Timedelta(days=1), (last + pd.offsets.MonthEnd(0))))
    out = {"price": round(cur, 2), "month_open": round(float(mstart["open"].iloc[0]), 2), "month_high": round(float(mstart["high"].max()), 2),
           "month_low": round(float(mstart["low"].min()), 2), "sessions_left": bdays_left, "horizons": {}}

    def stats(rets, mfe=None, mae=None):
        r = np.array([x for x in rets if not np.isnan(x)])
        if not len(r):
            return None
        s = {"n": int(len(r)), "up": round(float((r > 0).mean() * 100)), "down": round(float((r < 0).mean() * 100)),
             "flat": round(float((np.abs(r) <= 1).mean() * 100)), "median": round(float(np.median(r)), 2),
             "p10": round(float(np.percentile(r, 10)), 2), "p90": round(float(np.percentile(r, 90)), 2),
             "max_up": round(float(r.max()), 2), "max_dn": round(float(r.min()), 2), "low": len(r) < LOW_N}
        if mfe is not None:
            m = np.array(mfe)
            mm = np.array(mae)
            s["touch5"] = round(float((m >= 5).mean() * 100))
            s["touch10"] = round(float((m >= 10).mean() * 100))
            s["touch_dn5"] = round(float((mm <= -5).mean() * 100))
        s["range"] = [round(cur * (1 + s["p10"] / 100), 2), round(cur * (1 + s["p90"] / 100), 2)]
        return s
    # same calendar day → month end, past years
    same = []
    for y in sorted(set(d.index.year)):
        if y == last.year:
            continue
        try:
            dd = d[(d.index.year == y) & (d.index.month == last.month)]
        except Exception:
            continue
        if not len(dd):
            continue
        a = dd[dd.index.day <= last.day]
        if not len(a):
            continue
        same.append((float(dd["close"].iloc[-1]) / float(a["close"].iloc[-1]) - 1) * 100)
    out["same_day_to_month_end"] = stats(same)
    C = c.values
    H = d["high"].values
    L = d["low"].values
    for n in (5, 10, 20, 30, 60, 90) + ((bdays_left,) if bdays_left else ()):
        rets, mfe, mae = [], [], []
        for i in range(0, len(C) - n - 1, max(1, n // 5)):
            rets.append((C[i + n] / C[i] - 1) * 100)
            mfe.append((H[i + 1:i + 1 + n].max() / C[i] - 1) * 100)
            mae.append((L[i + 1:i + 1 + n].min() / C[i] - 1) * 100)
        out["horizons"][f"{n} sessions" if n != bdays_left else f"மாத இறுதி ({n} sessions)"] = stats(rets, mfe, mae)
    return out


# ───────────────────────── pattern matching (cosine, causal) ─────────────────────────
def vec(d, i, n=30):
    w = d.iloc[i - n + 1:i + 1]
    c = w["close"].values
    v = w["volume"].values
    if len(c) < n or c[0] <= 0:
        return None
    p = c / c[0] - 1
    vv = v / (v.mean() or 1) - 1
    x = np.r_[p - p.mean(), 0.25 * (vv - vv.mean())]
    nrm = np.linalg.norm(x)
    return x / nrm if nrm else None


def match(cur, library, top=25):
    """library: list of (sym, date, vector, mfe, ret, big). → nearest past windows + what followed."""
    if cur is None or not library:
        return None
    M = np.array([x[2] for x in library])
    sim = M @ cur
    idx = np.argsort(-sim)[:top]
    rows = [library[i] for i in idx]
    mfe = np.array([r[3] for r in rows])
    ret = np.array([r[4] for r in rows])
    big = np.array([r[5] for r in rows])
    return {"n": len(rows), "similarity": round(float(sim[idx].mean()) * 100), "win": round(float((ret > 0).mean() * 100)),
            "big": round(float(big.mean() * 100)), "avg": round(float(ret.mean()), 2), "median": round(float(np.median(ret)), 2),
            "mfe": round(float(mfe.mean()), 2), "examples": [{"sym": r[0], "date": r[1], "sim": round(float(sim[i]) * 100), "mfe": round(r[3], 1), "ret": round(r[4], 1)}
                                                            for r, i in zip(rows[:8], idx[:8])]}


def base_info(d, max_len=200):
    """the current base: longest recent window (≥ 20 days) whose high-low depth ≤ 35 % and whose top is within 15 % of today's close."""
    c = float(d["close"].iloc[-1])
    best = None
    for k in range(20, min(max_len, len(d) - 1) + 1, 5):
        w = d.iloc[-k:]
        hi, lo = float(w["high"].max()), float(w["low"].min())
        depth = (hi - lo) / hi * 100
        if depth <= 35 and c >= hi * 0.85:
            best = {"days": k, "hi": round(hi, 2), "lo": round(lo, 2), "depth": round(depth, 1), "from_top": round((c / hi - 1) * 100, 1)}
        elif best and depth > 35:
            break
    return best


def big_history(d, n=60, up=50.0):
    """how many times THIS stock gained +50 % within 60 sessions in its history (non-overlapping) — the "does it make big moves" fact."""
    c, h = d["close"].values, d["high"].values
    out, i = [], 0
    while i < len(c) - n:
        g = (h[i + 1:i + 1 + n].max() / c[i] - 1) * 100
        if g >= up:
            out.append([str(d.index[i].date()), round(g)])
            i += n
        else:
            i += 5
    return out[-5:]


# ───────────────────────── universe run ─────────────────────────
CFG0 = {"fwd": FWD, "up": BIG_UP, "dn": BIG_DN, "move": MOVE20, "pre": 10, "lib_step": 5, "min_bars": 260}


def one(sym, raw, nifty, cfg=None, sector_of=None):
    """everything for ONE stock → part dict (stock row + backtest rows + pre-move counts + pattern windows). Independent of the others,
    so a big universe can be analysed while it is still downloading (partial results)."""
    cfg = dict(CFG0, **(cfg or {}))
    FW, MV = cfg["fwd"], cfg["move"]
    if raw is None or len(raw) < cfg["min_bars"]:
        return None
    d = with_rs(frame(raw), nifty)
    S = signals(d)
    F = forward(d, FW, cfg["up"], cfg["dn"])
    cl_ = d["close"]
    rs_raw = float(np.nansum([0.4 * (cl_.iloc[-1] / cl_.iloc[-63] - 1), 0.2 * (cl_.iloc[-1] / cl_.iloc[-126] - 1),
                              0.2 * (cl_.iloc[-1] / cl_.iloc[-189] - 1), 0.2 * (cl_.iloc[-1] / cl_.iloc[-252] - 1)])) if len(cl_) > 252 else np.nan
    ok = F["big"].notna()
    bt_rows = []
    for col in S.columns:
        m = S[col] & ok
        if m.any():
            f = F[m]
            bt_rows.append((col, int(m.sum()), f["mfe"].values, f["mae"].values, f["ret"].values, (f["bigd"] if col in BEAR else f["big"]).values))
    st = (F["mfe"] >= MV) & ~(F["mfe"].shift().fillna(0) >= MV)
    base_n, base_big = int(ok.sum()), int((F["mfe"] >= MV).sum())
    win = S.rolling(cfg["pre"], min_periods=1).max().shift().fillna(0).astype(bool)
    pre = {}
    for col in S.columns:
        if col in BEAR:
            continue
        fired = win[col] & ok
        n_f = int(fired.sum())
        if n_f:
            pre[col] = [n_f, int((fired & (F["mfe"] >= MV)).sum()), int((win[col] & st).sum())]
    lib = []
    for i in range(60, len(d) - FW, cfg["lib_step"]):
        vv = vec(d, i)
        if vv is not None and not np.isnan(F["mfe"].iloc[i]):
            lib.append((sym, str(d.index[i].date()), vv.astype(np.float32), float(F["mfe"].iloc[i]), float(F["ret"].iloc[i]), float(F["big"].iloc[i])))
    today = [k for k in S.columns if bool(S[k].iloc[-1])]
    recent = {k: str(S.index[S[k]][-1].date()) for k in S.columns if S[k].iloc[-10:].any()}
    acc, dist, parts, win_acc = accumulation(d)
    stg = stage(d, acc, dist, today)
    x = d.iloc[-1]
    side = stg[2] if stg[2] != "NONE" else ("BULL" if x["close"] > x["ema50"] else "BEAR")
    row = {"symbol": sym, "sector": (sector_of or {}).get(sym), "date": str(d.index[-1].date()), "close": round(float(x["close"]), 2),
           "chg": round(float((x["close"] / d["close"].iloc[-2] - 1) * 100), 2), "rv": round(float(x["rv"]), 2) if pd.notna(x["rv"]) else None,
           "rsi": round(float(x["rsi"]), 1) if pd.notna(x["rsi"]) else None, "rs21": None if pd.isna(x["rs21"]) else round(float(x["rs21"]), 1),
           "rs63": None if pd.isna(x["rs63"]) else round(float(x["rs63"]), 1),
           "from_52h": None if pd.isna(x["hh250"]) else round(float((x["close"] / x["hh250"] - 1) * 100), 1),
           "acc": acc, "dist": dist, "acc_parts": parts, "acc_window": win_acc, "stage": stg[0], "stage_label": stg[1],
           "side": stg[2], "why": stg[3], "today": today, "recent": recent, "plan": targets(d, side), "mtf": mtf(d),
           "above50": bool(x["close"] > x["sma50"]) if pd.notna(x["sma50"]) else None,
           "above200": bool(x["close"] > x["sma200"]) if pd.notna(x["sma200"]) else None,
           "vec": vec(d, len(d) - 1), "base": base_info(d), "turnover_cr": round(float((d["close"] * d["volume"]).iloc[-50:].mean() / 1e7), 2),
           "hi_all": round(float(d["high"].max()), 2), "big_moves": big_history(d)}
    return {"sym": sym, "row": row, "bt": bt_rows, "pre": pre, "base_n": base_n, "base_big": base_big, "lib": lib, "rs_raw": rs_raw}


def combine(parts, nifty, errors=None):
    """pooled result from per-stock parts (cheap — can be called again and again while a universe downloads)."""
    stocks = {p["sym"]: dict(p["row"]) for p in parts}
    lib = [x for p in parts for x in p["lib"]]
    base_n = sum(p["base_n"] for p in parts)
    base_big = sum(p["base_big"] for p in parts)
    pre = {}
    for p in parts:
        for k, v in p["pre"].items():
            q = pre.setdefault(k, [0, 0, 0])
            for z in range(3):
                q[z] += v[z]
    vals_ = sorted(p["rs_raw"] for p in parts if not np.isnan(p["rs_raw"]))
    for p in parts:
        v = p["rs_raw"]
        stocks[p["sym"]]["rs_rating"] = None if np.isnan(v) or not vals_ else int(max(1, min(99, round(np.searchsorted(vals_, v) / len(vals_) * 99))))
    by = {}
    for p in parts:
        for col, n, mfe, mae, ret, big in p["bt"]:
            b = by.setdefault(col, {"n": 0, "mfe": [], "mae": [], "ret": [], "big": [], "stocks": 0})
            b["n"] += n
            b["stocks"] += 1
            for k, arr in (("mfe", mfe), ("mae", mae), ("ret", ret), ("big", big)):
                b[k].append(arr)
    base_rate = base_big / base_n * 100 if base_n else None
    bt = {}
    for col, b in by.items():
        mfe, mae, ret, big = (np.concatenate(b[k]) for k in ("mfe", "mae", "ret", "big"))
        bear = col in BEAR
        p = pre.get(col)
        bt[col] = {"n": int(b["n"]), "stocks": b["stocks"], "side": "BEAR" if bear else "BULL",
                   "win20": round(float(((ret < 0) if bear else (ret > 0)).mean() * 100)), "big": round(float(big.mean() * 100)),
                   "avg20": round(float(ret.mean()), 2), "mfe": round(float(mfe.mean()), 2), "mae": round(float(mae.mean()), 2),
                   "p_move20": round(p[1] / p[0] * 100, 2) if p and p[0] else None, "starts_caught": p[2] if p else 0,
                   "lift": round((p[1] / p[0] * 100) / base_rate, 2) if p and p[0] and base_rate else None, "low": b["n"] < 30}
    good = {k for k, v in bt.items() if v.get("lift") and v["lift"] > 1.1 and v["n"] >= 30}
    for s in stocks.values():
        P = s["plan"]
        near = P.get("trigger") and s["side"] == "BULL" and 0 <= (P["trigger"] / s["close"] - 1) * 100 <= 3
        s["breakout_soon"] = bool(near and s["stage"] in (1, 2, 3))
        recent_good = [k for k in s["recent"] if k in good]
        s["proven_recent"] = recent_good
        lift = max([bt[k]["lift"] for k in recent_good], default=0)
        sc = {0: 0, 1: 35, 2: 50, 3: 65, 4: 70, 5: 72, 6: 60, 7: 20}[s["stage"]] if s["side"] != "BEAR" else 0
        sc += 0.2 * s["acc"] + min(15, 10 * max(0, lift - 1))
        sc += 5 if (s["rs63"] or 0) > 0 else 0
        sc += 5 if s["mtf"]["Weekly"].endswith("Bullish") else 0
        s["score"] = int(min(100, sc))
        jk = [("stage 2–5", s["stage"] in (2, 3, 4, 5) and s["side"] == "BULL"), ("accumulation ≥ 65", s["acc"] >= 65),
              ("proven signal (lift > 1.1)", bool(recent_good)), ("NIFTY-ஐ விட strong (RS 63d > 0)", (s["rs63"] or 0) > 0),
              ("weekly bullish", s["mtf"]["Weekly"].endswith("Bullish")), ("52W high-க்கு 15 %-க்குள்", s["from_52h"] is not None and s["from_52h"] >= -15)]
        s["jackpot_checks"] = [[a_, bool(b_)] for a_, b_ in jk]
        s["jackpot"] = all(b_ for _, b_ in jk)
        bsc = {3: 60, 4: 70, 6: 55, 7: 50}.get(s["stage"], 0) if s["side"] == "BEAR" else 0
        s["bear_score"] = int(min(100, bsc + 0.3 * s["dist"]))
    vals = list(stocks.values())
    a50 = [s["above50"] for s in vals if s["above50"] is not None]
    a200 = [s["above200"] for s in vals if s["above200"] is not None]
    nh = sum(1 for s in vals if s["from_52h"] is not None and s["from_52h"] >= -1)
    regime = None
    if nifty is not None and len(nifty) > 200:
        nn = nifty["close"]
        p50 = (sum(a50) / len(a50) * 100 if a50 else 0)
        up = nn.iloc[-1] > sma(nn, 50).iloc[-1] > sma(nn, 200).iloc[-1]
        dn = nn.iloc[-1] < sma(nn, 50).iloc[-1] < sma(nn, 200).iloc[-1]
        regime = ("Strong Bull" if up and p50 > 60 else "Weak Bull" if up or (nn.iloc[-1] > sma(nn, 200).iloc[-1] and p50 > 50)
                  else "Strong Bear" if dn and p50 < 40 else "Weak Bear" if dn else "Sideways")
    sec = {}
    for s in vals:
        if s["sector"]:
            sec.setdefault(s["sector"], []).append(s)
    sectors = sorted([{"sector": k, "n": len(v), "chg": round(float(np.mean([x["chg"] for x in v])), 2),
                       "rs21": round(float(np.nanmean([x["rs21"] if x["rs21"] is not None else np.nan for x in v])), 1),
                       "above50": round(100 * float(np.mean([1 if x["above50"] else 0 for x in v]))),
                       "leaders": [x["symbol"] for x in sorted(v, key=lambda x: -(x["rs21"] or -99))[:3]],
                       "laggards": [x["symbol"] for x in sorted(v, key=lambda x: (x["rs21"] or 99))[:3]]} for k, v in sec.items() if len(v) >= 2],
                     key=lambda r: -(r["rs21"] if not math.isnan(r["rs21"]) else -99))
    return {"stocks": stocks, "bt": bt, "base_rate": None if base_rate is None else round(base_rate, 2), "lib": lib, "errors": (errors or [])[:20],
            "breadth": {"n": len(vals), "above50": round(sum(a50) / len(a50) * 100) if a50 else None, "above200": round(sum(a200) / len(a200) * 100) if a200 else None,
                        "near_52h": nh, "regime": regime}, "sectors": sectors}


def analyse(D, nifty, sector_of=None, now=None, cfg=None):
    """D: {sym: daily df} → full result (per-stock latest view + pooled strategy backtest + pre-big-move study)."""
    parts, errors = [], []
    for sym, raw in D.items():
        try:
            p = one(sym, raw, nifty, cfg, sector_of)
            if p:
                parts.append(p)
        except Exception as e:                           # one bad history never stops the universe
            errors.append(f"{sym}: {type(e).__name__} {str(e)[:60]}")
    return combine(parts, nifty, errors)


SECTIONS = [
    ("best", "🏆 Best setup today"), ("bigmovers", "🎰 Jackpot / big movers"), ("soon", "⏰ Breakout விரைவில் (≤3 %)"), ("ready", "🎯 Breakout ready"), ("confirmed", "🚀 Confirmed breakouts"), ("forming", "🧩 Breakout forming"),
    ("accum", "🌱 Early accumulation"), ("retest", "🔁 Retest opportunities"), ("momentum", "📈 Momentum continuation"),
    ("bear_ready", "🔻 Breakdown ready"), ("bear_conf", "🔻 Confirmed breakdowns"),
    ("bear_trend", "🔻 Strong bearish"), ("distribution", "⚠ Distribution / exit"), ("false", "🪤 False breakout"),
]


def lists(R):
    S = list(R["stocks"].values())
    pick = lambda f, key, n=15: [s["symbol"] for s in sorted([s for s in S if f(s)], key=key)[:n]]
    return {
        "best": pick(lambda s: s["side"] == "BULL" and s["stage"] in (2, 3, 4, 5) and s["score"] >= 70, lambda s: -s["score"], 10),
        "ready": pick(lambda s: s["stage"] == 3 and s["side"] == "BULL", lambda s: -s["score"]),
        "confirmed": pick(lambda s: s["stage"] == 4 and s["side"] == "BULL", lambda s: -s["score"]),
        "forming": pick(lambda s: s["stage"] == 2, lambda s: -s["score"]),
        "accum": pick(lambda s: s["stage"] == 1, lambda s: -s["acc"]),
        "retest": pick(lambda s: s["stage"] == 5, lambda s: -s["score"]),
        "momentum": pick(lambda s: s["stage"] == 6 and s["side"] == "BULL", lambda s: -(s["rs63"] or 0)),
        "bigmovers": pick(lambda s: s["jackpot"] or (s["side"] == "BULL" and s["proven_recent"] and s["acc"] >= 60), lambda s: (not s["jackpot"], -s["score"])),
        "soon": pick(lambda s: s["breakout_soon"], lambda s: -s["score"]),
        "bear_ready": pick(lambda s: s["stage"] == 3 and s["side"] == "BEAR", lambda s: -s["bear_score"]),
        "bear_conf": pick(lambda s: s["stage"] == 4 and s["side"] == "BEAR", lambda s: -s["bear_score"]),
        "bear_trend": pick(lambda s: s["stage"] == 6 and s["side"] == "BEAR", lambda s: (s["rs63"] or 0)),
        "distribution": pick(lambda s: s["stage"] == 7, lambda s: -s["dist"]),
        "false": pick(lambda s: "Failed breakout (bearish)" in s["recent"], lambda s: -s["dist"]),
    }


SECTIONS_HOLD = [
    ("multi", "🎰 Multibagger watch"), ("soon", "⏰ Breakout விரைவில் (≤5 %)"), ("fresh", "🚀 Fresh breakout (5 நாள்)"),
    ("leaders", "👑 RS leaders (≥ 90)"), ("bases", "🌱 Accumulation bases"), ("pullback", "🔁 Uptrend pullback"),
]


def hold_flags(s):
    """holding-horizon read of one stock (same per-stock data, different rules)."""
    b = s.get("base") or {}
    rs = s.get("rs_rating") or 0
    tt = s["mtf"]["Weekly"].endswith("Bullish")
    stage2 = s.get("above200") and s.get("above50")
    chk = [("Stage 2 (50 / 200 DMA மேல)", bool(stage2)), (f"RS rating {rs} ≥ 80", rs >= 80), (f"accumulation {s['acc']} ≥ 50", s["acc"] >= 50),
           (f"base {b.get('days', 0)} நாள் ≥ 30, depth {b.get('depth', 0)} % ≤ 35", bool(b) and b.get("days", 0) >= 30 and b.get("depth", 99) <= 35),
           (f"base top-க்கு {b.get('from_top', -99)} % (≤ 10 %)", bool(b) and b.get("from_top", -99) >= -10),
           ("weekly bullish", tt)]
    s["hold_checks"] = [[a, bool(v)] for a, v in chk]
    s["multi"] = all(v for _, v in chk)
    s["hold_score"] = int(sum(1 for _, v in chk if v) / len(chk) * 70 + min(30, rs * 0.3))
    return s


def lists_hold(R):
    S = [hold_flags(s) for s in R["stocks"].values()]
    pick = lambda f, key, n=25: [s["symbol"] for s in sorted([s for s in S if f(s)], key=key)[:n]]
    recent_brk = lambda s: any(k in s["recent"] for k in ("52-week high breakout", "All-time high breakout", "Multi-year resistance breakout",
                                                         "Flat base breakout", "VCP breakout", "Darvas box breakout", "Weinstein Stage 2 breakout"))
    return {
        "multi": pick(lambda s: s["multi"], lambda s: -s["hold_score"]),
        "soon": pick(lambda s: (s.get("base") or {}).get("from_top", -99) >= -5 and (s.get("base") or {}).get("days", 0) >= 25 and s.get("above50")
                     and (s.get("rs_rating") or 0) >= 60, lambda s: -s["hold_score"]),
        "fresh": pick(lambda s: recent_brk(s) and (s["rv"] or 0) >= 1.0 and s.get("above200"), lambda s: -(s.get("rs_rating") or 0)),
        "leaders": pick(lambda s: (s.get("rs_rating") or 0) >= 90 and s.get("above50"), lambda s: -(s.get("rs_rating") or 0)),
        "bases": pick(lambda s: s["stage"] in (1, 2) and s["acc"] >= 60, lambda s: -s["acc"]),
        "pullback": pick(lambda s: s.get("above200") and (s.get("rs_rating") or 0) >= 70 and s["close"] <= s["plan"]["trigger"] * 0.93 and s["acc"] >= 50
                         and s["dist"] < 40, lambda s: -(s.get("rs_rating") or 0)),
    }
