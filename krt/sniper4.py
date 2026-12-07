"""🎯 STRATEGY 4 V2.0 — KRT ADAPTIVE PRICE ACTION SNIPER (intraday, 5-min underlying, closed candles only).

  regime      Strong bull / Strong bear / Weak trend / Sideways / Volatility expansion / Volatility compression / Reversal
              (ADX + DI, ATR & Bollinger-width percentile, 15-min structure, VWAP slope)
  entry       A Trend pullback · B Breakout retest · C Gap continuation · D Gap-fill reversal · E Liquidity-sweep reversal · F Momentum expansion
              — each model only in the regimes it is meant for (not every rule everywhere)
  filters     closed candle · fresh data · ATR entry distance (no chasing) · structural SL + ATR buffer, not too far · R:R ≥ 1:2 to T2 ·
              no conflicting side · event risk · no duplicates → any failure = NO TRADE, whatever the score
  score       structure 20 · S/R 15 · volume & momentum 15 · MTF 10 · VWAP 10 · liquidity/OI 10 · candlestick 10 · sector/index 5 · ADX 5
              (90+ premium candidate · 80–89 strong · 70–79 watch · < 70 no trade) — setup quality, NOT a win probability
  candles     35 candlestick patterns (single, double, triple) used as the "price action confirmation"
  backtest    every entry model separately, walk-forward on the underlying (signal from closed bars only, T2 = 2R vs SL by 15:15),
              cost allowance 0.1R per trade, by regime → expectancy, PF, win %, max DD. Underlying test ≠ option P&L (option history not stored).
"""
import numpy as np
import pandas as pd

CFG = {"adx": 25, "rvol": 1.5, "atr_n": 14, "dist_atr": 1.2, "sl_atr": 0.25, "max_sl_atr": 2.2, "min_rr": 2.0, "gap": 0.5,
       "expand": 1.8, "cost_r": 0.1, "fresh_bars": 3}
MODELS = {"A": "Trend Pullback Entry", "B": "Breakout Retest Entry", "C": "Gap Opening Continuation", "D": "Gap Fill Reversal",
          "E": "Liquidity Sweep Reversal", "F": "Momentum Expansion Entry"}
FIT = {"A": ("STRONG_BULL", "STRONG_BEAR", "WEAK_TREND"), "B": ("STRONG_BULL", "STRONG_BEAR", "WEAK_TREND", "VOL_EXPANSION"),
       "C": ("STRONG_BULL", "STRONG_BEAR", "VOL_EXPANSION"), "D": ("SIDEWAYS", "REVERSAL", "WEAK_TREND"),
       "E": ("SIDEWAYS", "REVERSAL", "VOL_EXPANSION", "WEAK_TREND"), "F": ("VOL_COMPRESSION", "VOL_EXPANSION", "STRONG_BULL", "STRONG_BEAR")}
REG_TXT = {"STRONG_BULL": "Strong bullish trend", "STRONG_BEAR": "Strong bearish trend", "WEAK_TREND": "Weak trend", "SIDEWAYS": "Sideways",
           "VOL_EXPANSION": "Volatility expansion", "VOL_COMPRESSION": "Volatility compression", "REVERSAL": "Reversal environment"}


# ───────────────────────────── candlestick patterns (35) ─────────────────────────────
def candles(df, i=None):
    """patterns completed on bar i (default: last). → [{name, bias}] — bias BULL / BEAR / NEUTRAL."""
    O, H, L, C = (df[k].values for k in ("open", "high", "low", "close"))
    i = len(C) - 1 if i is None else i
    if i < 3:
        return []
    out = []

    def b(k):
        return abs(C[k] - O[k])

    def r(k):
        return max(H[k] - L[k], 1e-9)

    def up(k):
        return C[k] > O[k]

    def dn(k):
        return C[k] < O[k]

    def uw(k):
        return H[k] - max(O[k], C[k])

    def lw(k):
        return min(O[k], C[k]) - L[k]
    avg = float(np.mean([r(k) for k in range(max(0, i - 14), i)])) or r(i)
    tr_dn = C[i - 1] < C[max(0, i - 6)]           # small context: was it falling into this bar?
    tr_up = C[i - 1] > C[max(0, i - 6)]
    add = lambda n, bias: out.append({"name": n, "bias": bias})
    # single-bar
    if b(i) <= 0.1 * r(i):
        if lw(i) >= 0.6 * r(i):
            add("Dragonfly Doji", "BULL")
        elif uw(i) >= 0.6 * r(i):
            add("Gravestone Doji", "BEAR")
        elif uw(i) >= 0.3 * r(i) and lw(i) >= 0.3 * r(i) and r(i) > 1.3 * avg:
            add("Long-legged Doji", "NEUTRAL")
        else:
            add("Doji", "NEUTRAL")
    if lw(i) >= 2 * b(i) and uw(i) <= 0.3 * max(b(i), 1e-9) + 0.1 * r(i) and b(i) > 0.1 * r(i):
        add("Hammer" if tr_dn else "Hanging Man", "BULL" if tr_dn else "BEAR")
    if uw(i) >= 2 * b(i) and lw(i) <= 0.1 * r(i) + 0.3 * b(i) and b(i) > 0.1 * r(i):
        add("Inverted Hammer" if tr_dn else "Shooting Star", "BULL" if tr_dn else "BEAR")
    if b(i) >= 0.9 * r(i) and r(i) > avg:
        add("Bullish Marubozu" if up(i) else "Bearish Marubozu", "BULL" if up(i) else "BEAR")
    elif 0.1 * r(i) < b(i) <= 0.3 * r(i) and uw(i) > b(i) and lw(i) > b(i):
        add("Spinning Top", "NEUTRAL")
    if lw(i) >= 0.66 * r(i) and r(i) > avg:
        add("Bullish Pin Bar", "BULL")
    if uw(i) >= 0.66 * r(i) and r(i) > avg:
        add("Bearish Pin Bar", "BEAR")
    if up(i) and O[i] <= L[i] + 0.05 * r(i) and b(i) >= 0.6 * r(i):
        add("Bullish Belt Hold", "BULL")
    if dn(i) and O[i] >= H[i] - 0.05 * r(i) and b(i) >= 0.6 * r(i):
        add("Bearish Belt Hold", "BEAR")
    # two-bar
    p = i - 1
    if dn(p) and up(i) and O[i] <= C[p] and C[i] >= O[p] and b(i) > b(p):
        add("Bullish Engulfing", "BULL")
    if up(p) and dn(i) and O[i] >= C[p] and C[i] <= O[p] and b(i) > b(p):
        add("Bearish Engulfing", "BEAR")
    if dn(p) and up(i) and max(O[i], C[i]) < O[p] and min(O[i], C[i]) > C[p] and b(p) > avg * 0.6:
        add("Bullish Harami", "BULL")
    if up(p) and dn(i) and max(O[i], C[i]) < C[p] and min(O[i], C[i]) > O[p] and b(p) > avg * 0.6:
        add("Bearish Harami", "BEAR")
    if dn(p) and up(i) and O[i] < C[p] and C[i] > (O[p] + C[p]) / 2 and C[i] < O[p]:
        add("Piercing Line", "BULL")
    if up(p) and dn(i) and O[i] > C[p] and C[i] < (O[p] + C[p]) / 2 and C[i] > O[p]:
        add("Dark Cloud Cover", "BEAR")
    if abs(L[i] - L[p]) <= 0.05 * avg and tr_dn and up(i):
        add("Tweezer Bottom", "BULL")
    if abs(H[i] - H[p]) <= 0.05 * avg and tr_up and dn(i):
        add("Tweezer Top", "BEAR")
    if H[i] <= H[p] and L[i] >= L[p]:
        add("Inside Bar", "NEUTRAL")
    if H[i] > H[p] and L[i] < L[p]:
        add("Outside Bar", "BULL" if up(i) else "BEAR")
    if dn(p) and up(i) and O[i] > O[p] and b(p) > 0.6 * r(p) and b(i) > 0.6 * r(i):
        add("Bullish Kicker", "BULL")
    if up(p) and dn(i) and O[i] < O[p] and b(p) > 0.6 * r(p) and b(i) > 0.6 * r(i):
        add("Bearish Kicker", "BEAR")
    # three-bar
    q = i - 2
    if dn(q) and b(q) > 0.6 * r(q) and b(p) <= 0.3 * r(p) and up(i) and C[i] > (O[q] + C[q]) / 2:
        add("Morning Star", "BULL")
        if H[p] < L[q] and H[p] < L[i]:
            add("Bullish Abandoned Baby", "BULL")
    if up(q) and b(q) > 0.6 * r(q) and b(p) <= 0.3 * r(p) and dn(i) and C[i] < (O[q] + C[q]) / 2:
        add("Evening Star", "BEAR")
        if L[p] > H[q] and L[p] > H[i]:
            add("Bearish Abandoned Baby", "BEAR")
    if all(up(k) and b(k) > 0.5 * r(k) for k in (q, p, i)) and C[q] < C[p] < C[i] and O[p] > O[q] and O[i] > O[p]:
        add("Three White Soldiers", "BULL")
    if all(dn(k) and b(k) > 0.5 * r(k) for k in (q, p, i)) and C[q] > C[p] > C[i] and O[p] < O[q] and O[i] < O[p]:
        add("Three Black Crows", "BEAR")
    if dn(q) and up(p) and max(O[p], C[p]) < O[q] and min(O[p], C[p]) > C[q] and up(i) and C[i] > O[q]:
        add("Three Inside Up", "BULL")
    if up(q) and dn(p) and max(O[p], C[p]) < C[q] and min(O[p], C[p]) > O[q] and dn(i) and C[i] < O[q]:
        add("Three Inside Down", "BEAR")
    if dn(q) and up(p) and O[p] <= C[q] and C[p] >= O[q] and up(i) and C[i] > C[p]:
        add("Three Outside Up", "BULL")
    if up(q) and dn(p) and O[p] >= C[q] and C[p] <= O[q] and dn(i) and C[i] < C[p]:
        add("Three Outside Down", "BEAR")
    if i >= 4:
        a = i - 4
        mid = range(a + 1, i)
        if up(a) and b(a) > 0.6 * r(a) and all(H[k] < H[a] and L[k] > L[a] for k in mid) and up(i) and C[i] > H[a]:
            add("Rising Three Methods", "BULL")
        if dn(a) and b(a) > 0.6 * r(a) and all(H[k] < H[a] and L[k] > L[a] for k in mid) and dn(i) and C[i] < L[a]:
            add("Falling Three Methods", "BEAR")
    return out


CANDLE_NAMES = ["Doji", "Long-legged Doji", "Dragonfly Doji", "Gravestone Doji", "Hammer", "Hanging Man", "Inverted Hammer", "Shooting Star",
                "Bullish Marubozu", "Bearish Marubozu", "Spinning Top", "Bullish Pin Bar", "Bearish Pin Bar", "Bullish Belt Hold", "Bearish Belt Hold",
                "Bullish Engulfing", "Bearish Engulfing", "Bullish Harami", "Bearish Harami", "Piercing Line", "Dark Cloud Cover", "Tweezer Bottom",
                "Tweezer Top", "Inside Bar", "Outside Bar", "Bullish Kicker", "Bearish Kicker", "Morning Star", "Evening Star", "Bullish Abandoned Baby",
                "Bearish Abandoned Baby", "Three White Soldiers", "Three Black Crows", "Three Inside Up", "Three Inside Down", "Three Outside Up",
                "Three Outside Down", "Rising Three Methods", "Falling Three Methods"]


# ───────────────────────────── indicators ─────────────────────────────
def _ema(x, n):
    return pd.Series(x).ewm(span=n, adjust=False).mean().values


def _ind(d):
    H, L, C = d["high"].values, d["low"].values, d["close"].values
    n = CFG["atr_n"]
    pc = np.r_[C[0], C[:-1]]
    tr = np.maximum(H - L, np.maximum(abs(H - pc), abs(L - pc)))
    up_ = np.r_[0, np.diff(H)]
    dn_ = np.r_[0, -np.diff(L)]
    pdm = np.where((up_ > dn_) & (up_ > 0), up_, 0.0)
    ndm = np.where((dn_ > up_) & (dn_ > 0), dn_, 0.0)
    atr = pd.Series(tr).ewm(alpha=1 / n, adjust=False).mean().values
    pdi = 100 * pd.Series(pdm).ewm(alpha=1 / n, adjust=False).mean().values / np.maximum(atr, 1e-9)
    ndi = 100 * pd.Series(ndm).ewm(alpha=1 / n, adjust=False).mean().values / np.maximum(atr, 1e-9)
    dx = 100 * abs(pdi - ndi) / np.maximum(pdi + ndi, 1e-9)
    adx = pd.Series(dx).ewm(alpha=1 / n, adjust=False).mean().values
    ma = pd.Series(C).rolling(20).mean()
    sd = pd.Series(C).rolling(20).std()
    bbw = ((4 * sd) / ma).values
    vol = d["volume"].values if "volume" in d.columns else np.zeros(len(C))
    vavg = pd.Series(vol).rolling(20).mean().shift(1).values
    rvol = np.where(vavg > 0, vol / np.maximum(vavg, 1e-9), np.nan)
    day = d.index.normalize()
    tp = (H + L + C) / 3
    vv = np.where(vol > 0, vol, 1.0)
    g = pd.DataFrame({"pv": tp * vv, "v": vv, "d": day})
    vwap = (g.groupby("d")["pv"].cumsum() / g.groupby("d")["v"].cumsum()).values
    return {"atr": atr, "adx": adx, "pdi": pdi, "ndi": ndi, "ema20": _ema(C, 20), "ema50": _ema(C, 50), "bbw": bbw, "rvol": rvol, "vwap": vwap,
            "has_vol": bool(np.nansum(vol) > 0)}


def _swings(H, L, i, w=3, back=60):
    hs, ls = [], []
    for k in range(max(w, i - back), i - w + 1):
        if H[k] == H[k - w:k + w + 1].max():
            hs.append((k, H[k]))
        if L[k] == L[k - w:k + w + 1].min():
            ls.append((k, L[k]))
    return hs, ls


def _levels(d, i):
    idx = d.index
    today = idx[i].normalize()
    tmask = (idx.normalize() == today)
    tpos = np.where(tmask)[0]
    prev = np.where(idx.normalize() < today)[0]
    lv = {}
    if len(prev):
        pday = idx[prev[-1]].normalize()
        pm = np.where(idx.normalize() == pday)[0]
        lv.update(PDH=float(d["high"].values[pm].max()), PDL=float(d["low"].values[pm].min()), PDC=float(d["close"].values[pm[-1]]))
    if len(tpos):
        t0 = tpos[0]
        orr = [k for k in tpos if k <= min(i, t0 + 2)]
        lv.update(ORH=float(d["high"].values[orr].max()), ORL=float(d["low"].values[orr].min()), OPEN=float(d["open"].values[t0]), t0=int(t0))
    return lv


def regime(d, I, i):
    adx, pdi, ndi, atr, bbw = I["adx"][i], I["pdi"][i], I["ndi"][i], I["atr"], I["bbw"]
    a_pct = float(np.mean(atr[max(0, i - 300):i + 1] <= atr[i])) if i > 30 else 0.5
    b_hist = bbw[max(0, i - 300):i + 1]
    b_hist = b_hist[~np.isnan(b_hist)]
    b_pct = float(np.mean(b_hist <= bbw[i])) if len(b_hist) > 30 and not np.isnan(bbw[i]) else 0.5
    H, L, C = d["high"].values, d["low"].values, d["close"].values
    hs, ls = _swings(H, L, i, 3, 90)
    st = "MIXED"
    if len(hs) >= 2 and len(ls) >= 2:
        if hs[-1][1] > hs[-2][1] and ls[-1][1] > ls[-2][1]:
            st = "UP"
        elif hs[-1][1] < hs[-2][1] and ls[-1][1] < ls[-2][1]:
            st = "DOWN"
    vw = I["vwap"]
    vslope = (vw[i] - vw[max(0, i - 6)]) / max(atr[i], 1e-9)
    flip = len(hs) >= 2 and len(ls) >= 2 and ((st == "MIXED") and ((C[i] > hs[-1][1] and ls[-1][1] < ls[-2][1]) or (C[i] < ls[-1][1] and hs[-1][1] > hs[-2][1])))
    if flip:
        code = "REVERSAL"
    elif a_pct >= 0.85:
        code = "VOL_EXPANSION"
    elif adx >= CFG["adx"] and pdi > ndi and st != "DOWN" and C[i] > vw[i]:
        code = "STRONG_BULL"
    elif adx >= CFG["adx"] and ndi > pdi and st != "UP" and C[i] < vw[i]:
        code = "STRONG_BEAR"
    elif b_pct <= 0.2:
        code = "VOL_COMPRESSION"
    elif adx < 18:
        code = "SIDEWAYS"
    else:
        code = "WEAK_TREND"
    return {"code": code, "txt": REG_TXT[code], "adx": round(float(adx), 1), "pdi": round(float(pdi), 1), "ndi": round(float(ndi), 1),
            "atr_pct": round(a_pct, 2), "bbw_pct": round(b_pct, 2), "structure": st, "vwap_slope_atr": round(float(vslope), 2)}


# ───────────────────────────── the 6 entry models ─────────────────────────────
def _models(d, I, i, lv, rg):
    O, H, L, C = (d[k].values for k in ("open", "high", "low", "close"))
    atr = I["atr"][i]
    e20, vw, rv = I["ema20"], I["vwap"], I["rvol"]
    hs, ls = _swings(H, L, i, 3, 60)
    out = []
    t0 = lv.get("t0")
    after_or = t0 is not None and i >= t0 + 3
    gap = ((lv["OPEN"] / lv["PDC"] - 1) * 100) if lv.get("OPEN") and lv.get("PDC") else 0
    # A trend pullback: trend side, a pullback that touched EMA20 / VWAP, resumed with a close beyond the previous bar
    for side, sg in (("CE", 1), ("PE", -1)):
        touched = any((L[k] <= max(e20[k], vw[k]) + 0.2 * atr) if sg > 0 else (H[k] >= min(e20[k], vw[k]) - 0.2 * atr) for k in range(i - 3, i))
        if touched and ((sg > 0 and C[i] > H[i - 1] and C[i] > e20[i] and e20[i] > I["ema50"][i]) or (sg < 0 and C[i] < L[i - 1] and C[i] < e20[i] and e20[i] < I["ema50"][i])):
            sl = (min(L[i - 3:i + 1]) - CFG["sl_atr"] * atr) if sg > 0 else (max(H[i - 3:i + 1]) + CFG["sl_atr"] * atr)
            pv = np.nanmean(rv[i - 3:i]) if I["has_vol"] else None
            out.append({"m": "A", "side": side, "level": float(e20[i]), "sl": sl, "why": "pullback to EMA20 / VWAP and resumed" +
                        (f" · pullback RVOL {pv:.1f} (contracting)" if pv is not None and pv < 1 else "")})
    # B breakout retest: a key level broken by a close, then retested and held (last 3 bars)
    keys = [(k, v) for k, v in lv.items() if k in ("PDH", "ORH", "PDL", "ORL")]
    if hs:
        keys.append(("swing high", hs[-1][1]))
    if ls:
        keys.append(("swing low", ls[-1][1]))
    for name, v in keys:
        for side, sg in (("CE", 1), ("PE", -1)):
            if (sg > 0 and name in ("PDL", "ORL", "swing low")) or (sg < 0 and name in ("PDH", "ORH", "swing high")):
                continue
            brk = [k for k in range(i - 8, i - 1) if (C[k] > v >= C[k - 1]) if sg > 0] if sg > 0 else [k for k in range(i - 8, i - 1) if C[k] < v <= C[k - 1]]
            if not brk:
                continue
            ret = (sg > 0 and min(L[brk[-1] + 1:i + 1]) <= v + 0.3 * atr and C[i] > v and C[i] > O[i]) or \
                  (sg < 0 and max(H[brk[-1] + 1:i + 1]) >= v - 0.3 * atr and C[i] < v and C[i] < O[i])
            if ret:
                sl = (min(L[brk[-1]:i + 1]) - CFG["sl_atr"] * atr) if sg > 0 else (max(H[brk[-1]:i + 1]) + CFG["sl_atr"] * atr)
                out.append({"m": "B", "side": side, "level": float(v), "sl": sl, "why": f"{name} {v:.2f} broken by a close, retest held"})
    # C gap continuation / D gap fill reversal (after the first 15 minutes)
    if after_or and abs(gap) >= CFG["gap"]:
        if gap > 0 and C[i] > lv["ORH"] >= C[i - 1] and L[t0:i + 1].min() > lv["ORL"] - 0.1 * atr:
            out.append({"m": "C", "side": "CE", "level": lv["ORH"], "sl": lv["ORL"] - CFG["sl_atr"] * atr, "why": f"gap up {gap:+.1f}% held, opening-range high broken"})
        if gap < 0 and C[i] < lv["ORL"] <= C[i - 1] and H[t0:i + 1].max() < lv["ORH"] + 0.1 * atr:
            out.append({"m": "C", "side": "PE", "level": lv["ORL"], "sl": lv["ORH"] + CFG["sl_atr"] * atr, "why": f"gap down {gap:+.1f}% held, opening-range low broken"})
        if gap >= 0.6 and C[i] < lv["ORL"] <= C[i - 1] and C[i] < vw[i]:
            out.append({"m": "D", "side": "PE", "level": lv["ORL"], "sl": lv["ORH"] + CFG["sl_atr"] * atr, "tgt_hint": lv.get("PDC"),
                        "why": f"gap up {gap:+.1f}% failing — below the opening range and VWAP, gap-fill toward {lv.get('PDC'):.2f}"})
        if gap <= -0.6 and C[i] > lv["ORH"] >= C[i - 1] and C[i] > vw[i]:
            out.append({"m": "D", "side": "CE", "level": lv["ORH"], "sl": lv["ORL"] - CFG["sl_atr"] * atr, "tgt_hint": lv.get("PDC"),
                        "why": f"gap down {gap:+.1f}% failing — above the opening range and VWAP, gap-fill toward {lv.get('PDC'):.2f}"})
    # E liquidity sweep reversal: wick through PDL / swing low (PDH / swing high), close back inside, with a reversal candle
    cs = {c["name"] for c in candles(d, i)}
    for name, v, side in (("PDL", lv.get("PDL"), "CE"), ("swing low", ls[-1][1] if ls else None, "CE"),
                          ("PDH", lv.get("PDH"), "PE"), ("swing high", hs[-1][1] if hs else None, "PE")):
        if v is None:
            continue
        if side == "CE" and L[i] < v <= C[i] and cs & {"Hammer", "Bullish Engulfing", "Bullish Pin Bar", "Dragonfly Doji", "Tweezer Bottom", "Morning Star", "Piercing Line"}:
            out.append({"m": "E", "side": "CE", "level": float(v), "sl": L[i] - CFG["sl_atr"] * atr, "why": f"stops below {name} {v:.2f} swept, closed back above"})
        if side == "PE" and H[i] > v >= C[i] and cs & {"Shooting Star", "Bearish Engulfing", "Bearish Pin Bar", "Gravestone Doji", "Tweezer Top", "Evening Star", "Dark Cloud Cover"}:
            out.append({"m": "E", "side": "PE", "level": float(v), "sl": H[i] + CFG["sl_atr"] * atr, "why": f"stops above {name} {v:.2f} swept, closed back below"})
    # F momentum expansion out of compression
    rng = H[i] - L[i]
    bw = I["bbw"]
    comp = not np.isnan(bw[i - 1]) and np.nanmean(bw[max(0, i - 40):i] <= bw[i - 1]) <= 0.3
    rvok = (not I["has_vol"]) or (not np.isnan(rv[i]) and rv[i] >= CFG["rvol"])
    if rng >= CFG["expand"] * atr and comp and rvok:
        if C[i] >= H[i] - 0.25 * rng:
            out.append({"m": "F", "side": "CE", "level": float(H[i - 1]), "sl": L[i] - CFG["sl_atr"] * atr, "why": f"range expansion {rng / atr:.1f}× ATR from compression"})
        elif C[i] <= L[i] + 0.25 * rng:
            out.append({"m": "F", "side": "PE", "level": float(L[i - 1]), "sl": H[i] + CFG["sl_atr"] * atr, "why": f"range expansion {rng / atr:.1f}× ATR from compression"})
    for o in out:
        o["fit"] = rg["code"] in FIT[o["m"]]
    return out, cs


def _targets(side, e, sl, lv, hs, ls, hint=None):
    R = abs(e - sl)
    sg = 1 if side == "CE" else -1
    lvls = sorted({v for k, v in lv.items() if k in ("PDH", "PDL", "PDC", "ORH", "ORL")} | {v for _, v in hs[-4:]} | {v for _, v in ls[-4:]})
    nxt = [v for v in lvls if (v - e) * sg > 0.5 * R]
    nxt.sort(key=lambda v: (v - e) * sg)
    t1 = e + sg * R
    t2 = e + sg * max(2 * R, abs((hint if hint else (nxt[0] if nxt else e + sg * 2 * R)) - e))
    t3 = e + sg * max(3 * R, abs((nxt[1] if len(nxt) > 1 else t2 + sg * R) - e))
    return [round(t1, 2), round(t2, 2), round(t3, 2)]


def score(c, I, i, rg, ctx):
    """9-part 100-point score. Only measured parts count."""
    P = []
    sg = 1 if c["side"] == "CE" else -1
    st = rg["structure"]
    P.append(("Market structure", 20, 20 if st == ("UP" if sg > 0 else "DOWN") else 12 if st == "MIXED" and c["m"] in "DE" else 6 if st == "MIXED" else 0, f"15/5-min structure {st}"))
    P.append(("Support / resistance", 15, 15 if c["m"] in "BCDE" else 10, f"key level {c['level']:.2f}"))
    rv = I["rvol"][i]
    if I["has_vol"] and not np.isnan(rv):
        P.append(("Volume & momentum", 15, 15 if rv >= CFG["rvol"] else 8 if rv >= 1.0 else 2, f"RVOL {rv:.1f}"))
    else:
        P.append(("Volume & momentum", 15, None, "no volume (index spot)"))
    htf = ctx.get("htf")
    P.append(("Multi-timeframe", 10, None if htf is None else 10 if htf == ("UP" if sg > 0 else "DOWN") else 4 if htf == "MIXED" else 0, f"1H {htf}"))
    vw = I["vwap"][i]
    px = c["entry"]
    P.append(("VWAP", 10, 10 if (px - vw) * sg > 0 else 5 if c["m"] in "DE" else 0, ("above" if px > vw else "below") + f" VWAP {vw:.2f}"))
    oi = ctx.get("oi")
    P.append(("Liquidity / OI", 10, None if oi is None else 10 if oi == c["side"] else 0, f"OI says {oi}" if oi else "not measured"))
    cb = [x for x in c.get("candles") or [] if x["bias"] == ("BULL" if sg > 0 else "BEAR")]
    P.append(("Candlestick", 10, 10 if cb else 3, ", ".join(x["name"] for x in cb) or "no confirming candle"))
    rs = ctx.get("rs")
    P.append(("Sector / index strength", 5, None if rs is None else 5 if rs * sg > 0 else 0, f"vs NIFTY {rs:+.2f}%" if rs is not None else "n/a"))
    P.append(("ADX trend strength", 5, 5 if rg["adx"] >= CFG["adx"] and ((rg["pdi"] > rg["ndi"]) == (sg > 0)) else 2 if c["m"] in "DEF" else 0,
              f"ADX {rg['adx']} · DI+ {rg['pdi']} / DI− {rg['ndi']}"))
    got = sum(p[2] for p in P if p[2] is not None)
    mx = sum(p[1] for p in P if p[2] is not None)
    s = round(got / mx * 100) if mx else 0
    band = "PREMIUM CANDIDATE" if s >= 90 else "STRONG CANDIDATE" if s >= 80 else "WATCHLIST" if s >= 70 else "NO TRADE"
    return s, band, [{"k": p[0], "max": p[1], "got": p[2], "why": p[3]} for p in P]


def analyze(d5, sym="", ctx=None, i=None):
    """→ {regime, levels, candles, setups:[...], status}. d5 = 5-min OHLC(V), closed bars only."""
    ctx = ctx or {}
    d = d5[~d5.index.duplicated()].sort_index()
    if len(d) < 60:
        return None
    i = len(d) - 1 if i is None else i
    I = _ind(d)
    rg = regime(d, I, i)
    lv = _levels(d, i)
    H, L, C = d["high"].values, d["low"].values, d["close"].values
    hs, ls = _swings(H, L, i, 3, 60)
    raw, cs = _models(d, I, i, lv, rg)
    atr = I["atr"][i]
    px = float(C[i])
    setups = []
    for c in raw:
        sg = 1 if c["side"] == "CE" else -1
        R = (px - c["sl"]) * sg
        reasons = []
        if not c["fit"]:
            reasons.append(f"model {c['m']} is not used in a {rg['txt'].lower()} market")
        if R <= 0:
            continue
        if R > CFG["max_sl_atr"] * atr:
            reasons.append(f"structural SL {R / atr:.1f}× ATR away — too far")
        dist = abs(px - c["level"]) / max(atr, 1e-9)
        if dist > CFG["dist_atr"]:
            reasons.append(f"entry {dist:.1f}× ATR from the level — don't chase, wait for a pullback / retest")
        T = _targets(c["side"], px, c["sl"], lv, hs, ls, c.get("tgt_hint"))
        rr2 = abs(T[1] - px) / R
        if rr2 < CFG["min_rr"]:
            reasons.append(f"R:R {rr2:.1f} < 1:2")
        x = {"m": c["m"], "model": MODELS[c["m"]], "side": c["side"], "entry": round(px, 2), "sl": round(c["sl"], 2), "targets": T, "rr2": round(rr2, 2),
             "level": round(c["level"], 2), "why": c["why"], "candles": candles(d, i), "atr": round(float(atr), 2), "dist_atr": round(dist, 2)}
        s, band, parts = score(x, I, i, rg, ctx)
        x.update(score=s, band=band, parts=parts)
        if s < 70:
            reasons.append(f"score {s} < 70")
        x["reasons"] = reasons
        x["ok"] = not reasons
        setups.append(x)
    sides = {x["side"] for x in setups if x["ok"]}
    if len(sides) > 1:
        for x in setups:
            x["ok"] = False
            x["reasons"].append("conflicting CE and PE setups on the same bar — no trade")
    if ctx.get("event"):
        for x in setups:
            x["ok"] = False
            x["reasons"].append(f"event risk: {ctx['event']}")
    setups.sort(key=lambda x: (not x["ok"], -x["score"]))
    return {"sym": sym, "time": str(d.index[i])[:16], "px": px, "regime": rg, "levels": {k: round(v, 2) for k, v in lv.items() if k != "t0"},
            "candles": [c for c in candles(d, i)], "setups": setups, "atr": round(float(atr), 2),
            "status": "Entry Zone Active" if any(x["ok"] for x in setups) else "Waiting for Confirmation" if setups else "No Trade"}


def monitor(call, d5):
    """status of a logged sniper call on the latest closed bar (underlying based)."""
    d = d5.sort_index()
    px = float(d["close"].iloc[-1])
    H, L = float(d["high"].iloc[-1]), float(d["low"].iloc[-1])
    sg = 1 if call["side"] == "CE" else -1
    e, sl, T = call["entry"], call["sl"], call["targets"]
    if (L <= sl) if sg > 0 else (H >= sl):
        return "Stoploss Triggered"
    if (H >= T[1]) if sg > 0 else (L <= T[1]):
        return "Target Achieved"
    if (px < call["level"]) if sg > 0 else (px > call["level"]):
        return "False Breakout Warning"
    if (H >= T[0]) if sg > 0 else (L <= T[0]):
        return "Target 1 — trail SL to entry"
    I = _ind(d)
    rv = I["rvol"][-1]
    mom = (px - e) * sg
    if mom > 0 and (not I["has_vol"] or (not np.isnan(rv) and rv >= 1.2)):
        return "Momentum Increasing"
    if mom < 0:
        return "Momentum Weakening"
    return "Entry Zone Active"


def backtest(frames, cost_r=None):
    """each entry model separately, walk-forward on the underlying: from closed bars only; T2 (≥ 2R) vs SL, exit 15:15 if neither."""
    cost_r = CFG["cost_r"] if cost_r is None else cost_r
    res = {k: [] for k in MODELS}
    for sym, d5 in frames.items():
        try:
            d = d5[~d5.index.duplicated()].sort_index()
            if len(d) < 120:
                continue
            H, L, C = d["high"].values, d["low"].values, d["close"].values
            busy = -1
            for i in range(80, len(d) - 2):
                hm = d.index[i].strftime("%H:%M")
                if i <= busy or not ("09:30" <= hm <= "14:45"):
                    continue
                a = analyze(d.iloc[:i + 1], sym, {}, None)
                if not a:
                    continue
                s = next((x for x in a["setups"] if x["ok"]), None)
                if not s:
                    continue
                sg = 1 if s["side"] == "CE" else -1
                e, sl, t2 = s["entry"], s["sl"], s["targets"][1]
                R = abs(e - sl)
                out, r, j = "OPEN", None, i
                for j in range(i + 1, len(d)):
                    if d.index[j].date() != d.index[i].date() or d.index[j].strftime("%H:%M") > "15:15":
                        break
                    if (L[j] <= sl) if sg > 0 else (H[j] >= sl):
                        out, r = "SL", -1.0
                        break
                    if (H[j] >= t2) if sg > 0 else (L[j] <= t2):
                        out, r = "T2", abs(t2 - e) / R
                        break
                if r is None:
                    r = (C[min(j, len(C) - 1)] - e) * sg / R
                res[s["m"]].append({"sym": sym, "t": str(d.index[i])[:16], "out": out, "r": round(float(r) - cost_r, 3), "regime": a["regime"]["code"]})
                busy = j
        except Exception:
            continue
    S = {}
    for k, v in res.items():
        rs = [x["r"] for x in v]
        gw = sum(x for x in rs if x > 0)
        gl = -sum(x for x in rs if x <= 0)
        eq = np.cumsum(rs) if rs else np.array([0.0])
        dd = float(np.min(eq - np.maximum.accumulate(eq))) if rs else 0.0
        byr = {}
        for x in v:
            byr.setdefault(x["regime"], []).append(x["r"])
        S[k] = {"model": MODELS[k], "n": len(v), "win": round(sum(1 for x in rs if x > 0) / len(rs) * 100) if rs else None,
                "exp_r": round(float(np.mean(rs)), 3) if rs else None, "pf": round(gw / gl, 2) if gl else None, "max_dd_r": round(dd, 2),
                "by_regime": {g: {"n": len(x), "exp_r": round(float(np.mean(x)), 2)} for g, x in byr.items()}}
    return S
