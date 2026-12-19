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
def forward(d, n=FWD):
    """per day: max gain / max loss over the NEXT n sessions (from that day's close), n-day return, and whether +BIG_UP came before −BIG_DN.
    Used ONLY to score past signals — never as an input to a live signal."""
    c = d["close"].values
    h = d["high"].values
    l = d["low"].values
    N = len(c)
    mfe = np.full(N, np.nan)
    mae = np.full(N, np.nan)
    ret = np.full(N, np.nan)
    big = np.full(N, np.nan)
    bigd = np.full(N, np.nan)
    for i in range(N - n):
        e = c[i]
        hh = h[i + 1:i + 1 + n]
        ll = l[i + 1:i + 1 + n]
        mfe[i] = (hh.max() / e - 1) * 100
        mae[i] = (ll.min() / e - 1) * 100
        ret[i] = (c[i + n] / e - 1) * 100
        up_hit = np.where(hh >= e * (1 + BIG_UP / 100))[0]
        dn_hit = np.where(ll <= e * (1 - BIG_DN / 100))[0]
        u = up_hit[0] if len(up_hit) else 999
        dd = dn_hit[0] if len(dn_hit) else 999
        big[i] = 1.0 if u < dd else 0.0                       # same-day touch of both = counted as a loss (conservative)
        # bearish: −BIG_UP before +BIG_DN
        dn2 = np.where(ll <= e * (1 - BIG_UP / 100))[0]
        up2 = np.where(hh >= e * (1 + BIG_DN / 100))[0]
        bigd[i] = 1.0 if (dn2[0] if len(dn2) else 999) < (up2[0] if len(up2) else 999) else 0.0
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
        T = [trig - 0.5 * height, trig - height, trig - 1.618 * height]
        nxt = [s for s in sup[1:] if s < trig]
        if nxt:
            T[0] = max(T[0], nxt[0]) if nxt[0] < trig - a else T[0]
        stop = min(bh, trig + 2 * a)
        return {"trigger": round(trig, 2), "targets": [round(max(t, 0.01), 2) for t in T], "stop": round(stop, 2), "base": [round(bl, 2), round(bh, 2)]}
    trig = res[0] if res and res[0] < c * 1.15 else bh
    T = [trig + 0.5 * height, trig + height, trig + 1.618 * height]
    stop = max(bl, trig - 2 * a)
    return {"trigger": round(trig, 2), "targets": [round(t, 2) for t in T], "stop": round(stop, 2), "base": [round(bl, 2), round(bh, 2)]}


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


# ───────────────────────── universe run ─────────────────────────
def analyse(D, nifty, sector_of=None, now=None):
    """D: {sym: daily df}. → full result (per-stock latest view + pooled strategy backtest + pre-big-move study)."""
    sector_of = sector_of or {}
    stocks, bt_rows, lib, pre = {}, [], [], {}
    base_n = base_big = 0
    errors = []
    for sym, raw in D.items():
        try:
            if raw is None or len(raw) < 260:
                continue
            d = with_rs(frame(raw), nifty)
            S = signals(d)
            F = forward(d)
            ok = F["big"].notna()
            # strategy backtest rows (signal day → next 20 sessions)
            for col in S.columns:
                m = S[col] & ok
                if m.any():
                    f = F[m]
                    bt_rows.append((col, sym, int(m.sum()), f["mfe"].values, f["mae"].values, f["ret"].values,
                                    (f["bigd"] if col in BEAR else f["big"]).values))
            # pre-big-move: day i starts a +20 % in 20 sessions move → signals on days i-10..i-1
            st = (F["mfe"] >= MOVE20) & ~(F["mfe"].shift().fillna(0) >= MOVE20)
            base_n += int(ok.sum())
            base_big += int((F["mfe"] >= MOVE20).sum())
            win = S.rolling(10, min_periods=1).max().shift().fillna(0).astype(bool)
            for col in S.columns:
                if col in BEAR:
                    continue
                fired = win[col] & ok
                n_f = int(fired.sum())
                if n_f:
                    p = pre.setdefault(col, [0, 0, 0])
                    p[0] += n_f
                    p[1] += int((fired & (F["mfe"] >= MOVE20)).sum())
                    p[2] += int((win[col] & st).sum())
            # pattern library (every 5th day, past only)
            for i in range(60, len(d) - FWD, 5):
                vv = vec(d, i)
                if vv is not None and not np.isnan(F["mfe"].iloc[i]):
                    lib.append((sym, str(d.index[i].date()), vv, float(F["mfe"].iloc[i]), float(F["ret"].iloc[i]), float(F["big"].iloc[i])))
            today = [k for k in S.columns if bool(S[k].iloc[-1])]
            recent = {k: str(S.index[S[k]][-1].date()) for k in S.columns if S[k].iloc[-10:].any()}
            acc, dist, parts, win_acc = accumulation(d)
            stg = stage(d, acc, dist, today)
            x = d.iloc[-1]
            side = stg[2] if stg[2] != "NONE" else ("BULL" if x["close"] > x["ema50"] else "BEAR")
            stocks[sym] = {"symbol": sym, "sector": sector_of.get(sym), "date": str(d.index[-1].date()), "close": round(float(x["close"]), 2),
                           "chg": round(float((x["close"] / d["close"].iloc[-2] - 1) * 100), 2), "rv": round(float(x["rv"]), 2) if pd.notna(x["rv"]) else None,
                           "rsi": round(float(x["rsi"]), 1) if pd.notna(x["rsi"]) else None, "rs21": None if pd.isna(x["rs21"]) else round(float(x["rs21"]), 1),
                           "rs63": None if pd.isna(x["rs63"]) else round(float(x["rs63"]), 1),
                           "from_52h": None if pd.isna(x["hh250"]) else round(float((x["close"] / x["hh250"] - 1) * 100), 1),
                           "acc": acc, "dist": dist, "acc_parts": parts, "acc_window": win_acc, "stage": stg[0], "stage_label": stg[1],
                           "side": stg[2], "why": stg[3], "today": today, "recent": recent, "plan": targets(d, side), "mtf": mtf(d),
                           "above50": bool(x["close"] > x["sma50"]) if pd.notna(x["sma50"]) else None,
                           "above200": bool(x["close"] > x["sma200"]) if pd.notna(x["sma200"]) else None,
                           "vec": vec(d, len(d) - 1)}
        except Exception as e:                           # one bad history never stops the universe
            errors.append(f"{sym}: {type(e).__name__} {str(e)[:60]}")
    # pooled backtest per strategy
    by = {}
    for col, sym, n, mfe, mae, ret, big in bt_rows:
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
    # score every stock: stage + accumulation + PROVEN strategies only (lift > 1.1, n ≥ 30)
    good = {k for k, v in bt.items() if v.get("lift") and v["lift"] > 1.1 and v["n"] >= 30}
    for s in stocks.values():
        recent_good = [k for k in s["recent"] if k in good]
        s["proven_recent"] = recent_good
        lift = max([bt[k]["lift"] for k in recent_good], default=0)
        sc = {0: 0, 1: 35, 2: 50, 3: 65, 4: 70, 5: 72, 6: 60, 7: 20}[s["stage"]] if s["side"] != "BEAR" else 0
        sc += 0.2 * s["acc"] + min(15, 10 * max(0, lift - 1))
        sc += 5 if (s["rs63"] or 0) > 0 else 0
        sc += 5 if s["mtf"]["Weekly"].endswith("Bullish") else 0
        s["score"] = int(min(100, sc))
        bsc = {3: 60, 4: 70, 6: 55, 7: 50}.get(s["stage"], 0) if s["side"] == "BEAR" else 0
        s["bear_score"] = int(min(100, bsc + 0.3 * s["dist"]))
    # market regime + breadth
    vals = list(stocks.values())
    a50 = [s["above50"] for s in vals if s["above50"] is not None]
    a200 = [s["above200"] for s in vals if s["above200"] is not None]
    nh = sum(1 for s in vals if s["from_52h"] is not None and s["from_52h"] >= -1)
    regime = None
    if nifty is not None and len(nifty) > 200:
        n = nifty["close"]
        p50, p200 = (sum(a50) / len(a50) * 100 if a50 else 0), (sum(a200) / len(a200) * 100 if a200 else 0)
        up = n.iloc[-1] > sma(n, 50).iloc[-1] > sma(n, 200).iloc[-1]
        dn = n.iloc[-1] < sma(n, 50).iloc[-1] < sma(n, 200).iloc[-1]
        regime = ("Strong Bull" if up and p50 > 60 else "Weak Bull" if up or (n.iloc[-1] > sma(n, 200).iloc[-1] and p50 > 50)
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
    return {"stocks": stocks, "bt": bt, "base_rate": None if base_rate is None else round(base_rate, 2), "lib": lib, "errors": errors[:20],
            "breadth": {"n": len(vals), "above50": round(sum(a50) / len(a50) * 100) if a50 else None, "above200": round(sum(a200) / len(a200) * 100) if a200 else None,
                        "near_52h": nh, "regime": regime}, "sectors": sectors}


SECTIONS = [
    ("best", "🏆 Best setup today"), ("ready", "🎯 Breakout ready"), ("confirmed", "🚀 Confirmed breakouts"), ("forming", "🧩 Breakout forming"),
    ("accum", "🌱 Early accumulation"), ("retest", "🔁 Retest opportunities"), ("momentum", "📈 Momentum continuation"),
    ("bigmovers", "💥 Potential big movers"), ("bear_ready", "🔻 Breakdown ready"), ("bear_conf", "🔻 Confirmed breakdowns"),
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
        "bigmovers": pick(lambda s: s["side"] == "BULL" and s["proven_recent"] and s["acc"] >= 50, lambda s: -s["score"]),
        "bear_ready": pick(lambda s: s["stage"] == 3 and s["side"] == "BEAR", lambda s: -s["bear_score"]),
        "bear_conf": pick(lambda s: s["stage"] == 4 and s["side"] == "BEAR", lambda s: -s["bear_score"]),
        "bear_trend": pick(lambda s: s["stage"] == 6 and s["side"] == "BEAR", lambda s: (s["rs63"] or 0)),
        "distribution": pick(lambda s: s["stage"] == 7, lambda s: -s["dist"]),
        "false": pick(lambda s: "Failed breakout (bearish)" in s["recent"], lambda s: -s["dist"]),
    }
