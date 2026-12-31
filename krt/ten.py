"""🔱 KRT TRIDENT AI V2 — TOP 10 STRATEGIES (owner's spec, v203).

Every detector reads CLOSED 5-min candles only (d5: DatetimeIndex, open/high/low/close[/volume]) and returns either None or
{"sid", "side", "entry", "stop", "targets"(underlying), "checks": [[text, ok]], "why"}.
Rules that need data the terminal does not have are never guessed:
  · index candles carry no volume → volume checks are marked "index — volume data இல்லை" and count as neutral
  · S05 needs a fresh option chain (OI change) → blocked without it
  · S09 needs COMEX / WTI / Henry Hub / LME candles + USDINR → the terminal has no such feed → always BLOCKED (said so on screen)
The master score (100) is a setup-quality score — NOT a win probability.
"""
import math

import numpy as np
import pandas as pd

NAMES = {"S01": "Liquidity Sweep + MSS", "S02": "Breakout + Retest", "S03": "VWAP + EMA Trend", "S04": "Volatility Compression",
         "S05": "Option Chain OI", "S06": "Relative Strength", "S07": "Order Block + FVG", "S08": "Multi-Timeframe Trend",
         "S09": "Global Market (MCX)", "S10": "S&R PRO §3.14"}
RR = {"S01": (2, 3, 4), "S02": (2, 3, 5), "S03": (2, 3, 4), "S04": (2, 4, 6), "S05": (2, 3, 4), "S06": (2, 3, 5), "S07": (2, 3, 4),
      "S08": (2, 3, 5), "S09": (2, 3, 4)}
# AI regime selection (spec table). Trident regime labels → active strategies.
REGIME = {"BULLISH TREND": ("S03", "S06", "S08"), "BEARISH TREND": ("S03", "S06", "S08"), "SIDEWAYS": ("S01", "S10"),
          "BREAKOUT": ("S02", "S04", "S05"), "LOW VOLATILITY": ("S04", "S10"), "REVERSAL": ("S01", "S07"),
          "HIGH VOLATILITY": (), "UNKNOWN": ()}
CFG = {"min_score": 75, "strong": 90, "jackpot": 95, "nse_from": "09:30", "nse_last": "14:30", "mcx_last": "22:45"}
IDX = ("NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX", "MIDCPNIFTY")
MCX = ("GOLD", "SILVER", "CRUDEOIL", "NATURALGAS", "COPPER", "ZINC", "ALUMINIUM", "LEAD", "NICKEL", "GOLDM", "SILVERM", "CRUDEOILM")


# ───────────────────────── indicators ─────────────────────────
def ema(s, n):
    return s.ewm(span=n, adjust=False).mean()


def rsi(c, n=14):
    d = c.diff()
    up, dn = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean(), (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def atr(d, n=14):
    pc = d["close"].shift()
    tr = pd.concat([d["high"] - d["low"], (d["high"] - pc).abs(), (d["low"] - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


def adx(d, n=14):
    h, l = d["high"], d["low"]
    up, dn = h.diff(), -l.diff()
    pdm = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=d.index)
    mdm = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=d.index)
    a = atr(d, n).replace(0, np.nan)
    pdi = 100 * pdm.ewm(alpha=1 / n, adjust=False).mean() / a
    mdi = 100 * mdm.ewm(alpha=1 / n, adjust=False).mean() / a
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    return dx.ewm(alpha=1 / n, adjust=False).mean()


def vwap_today(d):
    day = d[d.index.date == d.index[-1].date()]
    tp = (day["high"] + day["low"] + day["close"]) / 3
    v = day["volume"] if "volume" in day and float(day["volume"].sum() or 0) > 0 else pd.Series(1.0, index=day.index)
    return float((tp * v).cumsum().iloc[-1] / v.cumsum().iloc[-1])


def resample(d, rule):
    agg = {"open": "first", "high": "max", "low": "min", "close": "last"}
    if "volume" in d:
        agg["volume"] = "sum"
    r = d.resample(rule, label="left", closed="left", origin="start_day", offset="15min").agg(agg).dropna(subset=["close"])
    return r[r.index + pd.Timedelta(rule) <= d.index[-1] + pd.Timedelta(minutes=5)]


def has_vol(d):
    return "volume" in d and float(d["volume"].tail(40).sum() or 0) > 0


def rvol(d, i=-1, n=20):
    if not has_vol(d):
        return None
    v = d["volume"]
    base = v.iloc[i - n:i].mean() if i < 0 else v.iloc[max(0, i - n):i].mean()
    return round(float(v.iloc[i] / base), 2) if base and base > 0 else None


def swings(d, k=2):
    """confirmed fractal swing highs / lows (k candles each side)."""
    H, L = d["high"].values, d["low"].values
    sh, sl = [], []
    for i in range(k, len(d) - k):
        if H[i] == max(H[i - k:i + k + 1]):
            sh.append((i, float(H[i])))
        if L[i] == min(L[i - k:i + k + 1]):
            sl.append((i, float(L[i])))
    return sh, sl


def levels(d):
    """PDH/PDL · previous week H/L · opening range (first 15 min) · VWAP · fib 50/61.8 of yesterday's range."""
    out = {}
    dates = sorted(set(d.index.date))
    today = d[d.index.date == dates[-1]]
    if len(dates) >= 2:
        p = d[d.index.date == dates[-2]]
        out["PDH"], out["PDL"] = float(p["high"].max()), float(p["low"].min())
        rng = out["PDH"] - out["PDL"]
        out["Fib 50%"], out["Fib 61.8%"] = out["PDL"] + 0.5 * rng, out["PDL"] + 0.618 * rng
        wk = pd.Timestamp(dates[-1]).isocalendar()[1]
        pw = d[[pd.Timestamp(x).isocalendar()[1] == wk - 1 for x in d.index.date]]
        if len(pw):
            out["PWH"], out["PWL"] = float(pw["high"].max()), float(pw["low"].min())
    if len(today) >= 3:
        out["ORH"], out["ORL"] = float(today["high"].iloc[:3].max()), float(today["low"].iloc[:3].min())
    out["VWAP"] = vwap_today(d)
    return out


def _plan(sid, side, entry, stop, why, checks, rr=None):
    R = abs(entry - stop)
    if R <= 0:
        return None
    m = rr or RR[sid]
    sg = 1 if side == "CE" else -1
    entry, stop, R = float(entry), float(stop), float(R)
    return {"sid": sid, "name": NAMES[sid], "side": side, "entry": round(entry, 2), "stop": round(stop, 2), "R": round(R, 2),
            "targets": [round(entry + sg * k * R, 2) for k in m], "rr": list(m), "checks": [[t, bool(v)] for t, v in checks], "why": why}


def _ok(ctx, sid, side, checks):
    """all checks pass → True. Exactly one fail → remembered as 👀 'almost' (shown on screen so you can see the engine working)."""
    bad = [t for t, v in checks if not v]
    if len(bad) == 1 and len(checks) >= 4:
        ctx.setdefault("near", []).append({"sid": sid, "side": side, "fail": bad[0], "ok": len(checks) - 1, "n": len(checks)})
    return not bad


def _all(checks):
    return all(v for _, v in checks)


def _vol_chk(d, need, i=-1):
    r = rvol(d, i)
    if r is None:
        return ("volume — index data இல்லை (neutral)", True)
    return (f"volume {r}× ≥ {need}×", r >= need)


# ───────────────────────── S01 · Liquidity Sweep + MSS ─────────────────────────
def s01(d, ctx):
    lv = ctx["lv"]
    if "PDH" not in lv:
        return None
    b, p = d.iloc[-1], d.iloc[-5:-1]
    rng = max(1e-9, b["high"] - b["low"])
    vw = lv["VWAP"]
    for side in ("CE", "PE"):
        if side == "CE":
            sweep = b["low"] < lv["PDL"] and b["close"] > lv["PDL"]
            wick = (min(b["open"], b["close"]) - b["low"]) / rng
            mss = b["close"] > p["high"].max()
            vwok = b["close"] > vw
            ch = [("previous-day low sweep", sweep), ("level மேல close", b["close"] > lv["PDL"]), (f"lower wick {wick:.0%} ≥ 50%", wick >= 0.5),
                  ("bullish MSS (கடைசி 4 candle high மேல close)", mss), _vol_chk(d, 1.8), ("VWAP reclaim", vwok)]
            if sweep and _ok(ctx, "S01", "CE", ch):
                return _plan("S01", "CE", b["close"], b["low"], f"PDL ₹{lv['PDL']:,.2f} sweep → reclaim", ch)
        else:
            sweep = b["high"] > lv["PDH"] and b["close"] < lv["PDH"]
            wick = (b["high"] - max(b["open"], b["close"])) / rng
            mss = b["close"] < p["low"].min()
            ch = [("previous-day high sweep", sweep), ("level கீழ close", b["close"] < lv["PDH"]), (f"upper wick {wick:.0%} ≥ 50%", wick >= 0.5),
                  ("bearish MSS (கடைசி 4 candle low கீழ close)", mss), _vol_chk(d, 1.8), ("VWAP rejection", b["close"] < vw)]
            if sweep and _ok(ctx, "S01", "PE", ch):
                return _plan("S01", "PE", b["close"], b["high"], f"PDH ₹{lv['PDH']:,.2f} sweep → rejection", ch)
    return None


# ───────────────────────── S02 · Breakout + Retest ─────────────────────────
def s02(d, ctx):
    n = len(d)
    r = ctx["rsi"].iloc[-1]
    b = d.iloc[-1]
    a = ctx["atr"].iloc[-1]
    for k in (2, 3, 4):                                # breakout candle 1–3 candles before the current (retest) candle
        i = n - 1 - k
        if i < 21:
            continue
        x = d.iloc[i]
        H, L = d["high"].iloc[i - 20:i].max(), d["low"].iloc[i - 20:i].min()
        body = abs(x["close"] - x["open"]) / max(1e-9, x["high"] - x["low"])
        after = d.iloc[i + 1:]
        rb = abs(b["close"] - b["open"]) / max(1e-9, b["high"] - b["low"])          # v262: retest candle must be a real body, not a wick
        buf = 0.2 * a                                                                # v262: SL buffer beyond the retest extreme (wick stop-outs)
        if x["close"] > H:
            touched = after["low"].min() <= H + 0.25 * a
            ch = [(f"20-candle high ₹{H:,.2f} breakout", True), _vol_chk(d, 2.0, i), (f"body {body:.0%} ≥ 65%", body >= 0.65),
                  ("3 candle-க்குள் retest", touched), ("support hold (retest candle level மேல close)", b["close"] > H and b["close"] > b["open"]), (f"retest body {rb:.0%} ≥ 50%", rb >= 0.5),
                  (f"RSI {r:.0f} 55–75", 55 <= r <= 75)]
            if _ok(ctx, "S02", "CE", ch):
                return _plan("S02", "CE", b["close"], min(b["low"], after["low"].min()) - buf, "breakout → retest hold", ch)
        if x["close"] < L:
            touched = after["high"].max() >= L - 0.25 * a
            ch = [(f"20-candle low ₹{L:,.2f} breakdown", True), _vol_chk(d, 2.0, i), (f"body {body:.0%} ≥ 65%", body >= 0.65),
                  ("3 candle-க்குள் retest", touched), ("retest rejection (level கீழ close)", b["close"] < L and b["close"] < b["open"]), (f"retest body {rb:.0%} ≥ 50%", rb >= 0.5),
                  (f"RSI {r:.0f} 25–45", 25 <= r <= 45)]
            if _ok(ctx, "S02", "PE", ch):
                return _plan("S02", "PE", b["close"], max(b["high"], after["high"].max()) + buf, "breakdown → retest rejection", ch)
    return None


# ───────────────────────── S03 · VWAP + EMA Trend Continuation ─────────────────────────
def s03(d, ctx):
    c = d["close"]
    e9, e21, e50 = ema(c, 9).iloc[-1], ema(c, 21), ema(c, 50).iloc[-1]
    b, p = d.iloc[-1], d.iloc[-2]
    a, ax = ctx["atr"].iloc[-1], ctx["adx"].iloc[-1]
    vw = ctx["lv"]["VWAP"]
    d15 = ctx["d15"]
    if len(d15) < 25:
        return None
    f9, f21 = ema(d15["close"], 9).iloc[-1], ema(d15["close"], 21).iloc[-1]
    e21n = e21.iloc[-1]
    eng_b = b["close"] > b["open"] and p["close"] < p["open"] and b["close"] >= p["open"] and b["open"] <= p["close"]
    eng_s = b["close"] < b["open"] and p["close"] > p["open"] and b["close"] <= p["open"] and b["open"] >= p["close"]
    lo_touch = min(p["low"], b["low"]) <= e21n + 0.2 * a
    hi_touch = max(p["high"], b["high"]) >= e21n - 0.2 * a
    ce = [("price VWAP மேல", b["close"] > vw), ("EMA 9 > 21 > 50", e9 > e21n > e50), ("EMA 21 pullback", lo_touch), ("bullish engulfing", eng_b),
          (f"ADX {ax:.0f} > 25", ax > 25), ("15-min bullish (EMA9 > EMA21, மேல close)", f9 > f21 and d15["close"].iloc[-1] > f21)]
    if _ok(ctx, "S03", "CE", ce):
        return _plan("S03", "CE", b["close"], d["low"].iloc[-6:].min(), "trend pullback to EMA 21 → engulfing", ce)
    pe = [("price VWAP கீழ", b["close"] < vw), ("EMA 9 < 21 < 50", e9 < e21n < e50), ("EMA 21 rejection", hi_touch), ("bearish engulfing", eng_s),
          (f"ADX {ax:.0f} > 25", ax > 25), ("15-min bearish (EMA9 < EMA21, கீழ close)", f9 < f21 and d15["close"].iloc[-1] < f21)]
    if _ok(ctx, "S03", "PE", pe):
        return _plan("S03", "PE", b["close"], d["high"].iloc[-6:].max(), "trend pullback to EMA 21 → engulfing", pe)
    return None


# ───────────────────────── S04 · Volatility Compression + Expansion ─────────────────────────
def s04(d, ctx):
    if len(d) < 110:
        return None
    c = d["close"]
    m, sd = c.rolling(20).mean(), c.rolling(20).std(ddof=0)
    bw = (4 * sd / m).iloc[-101:-1]
    squeeze = bw.iloc[-1] <= bw.quantile(0.2)
    b = d.iloc[-1]
    box = d.iloc[-11:-1]
    a5 = ctx["atr5"]
    rising = a5.iloc[-1] > a5.iloc[-4]
    r = ctx["rsi"].iloc[-1]
    ce = [("BB squeeze (bandwidth கடைசி 100-ல lowest 20%)", squeeze), (f"10-candle range ₹{box['high'].max():,.2f} breakout", b["close"] > box["high"].max()),
          _vol_chk(d, 2.5), ("ATR increasing", rising), (f"RSI {r:.0f} > 60", r > 60)]
    if _ok(ctx, "S04", "CE", ce):
        return _plan("S04", "CE", b["close"], box["low"].min(), "squeeze → expansion breakout (jackpot type)", ce)
    pe = [("BB squeeze (bandwidth கடைசி 100-ல lowest 20%)", squeeze), (f"consolidation ₹{box['low'].min():,.2f} breakdown", b["close"] < box["low"].min()),
          _vol_chk(d, 2.5), ("ATR increasing", rising), (f"RSI {r:.0f} < 40", r < 40)]
    if _ok(ctx, "S04", "PE", pe):
        return _plan("S04", "PE", b["close"], box["high"].max(), "squeeze → expansion breakdown (jackpot type)", pe)
    return None


# ───────────────────────── S05 · Option Chain OI Confirmation ─────────────────────────
def s05(d, ctx):
    ix = ctx.get("ix")
    if not ix or not ix.get("chain"):
        return None                                    # no fresh OI → blocked (spec)
    lv = ctx["lv"]
    b = d.iloc[-1]
    spot = float(ix.get("spot") or b["close"])
    near = [r for r in ix["chain"] if abs(r["strike"] - spot) <= spot * 0.01]
    ce_chg = sum(((r.get("CE") or {}).get("chg") or 0) for r in near)
    pe_chg = sum(((r.get("PE") or {}).get("chg") or 0) for r in near)
    res = [x for x in (ix.get("resistance"), lv.get("PDH")) if x]
    sup = [x for x in (ix.get("support"), lv.get("PDL")) if x]
    brk = bool(res) and b["close"] > min(res) and d["close"].iloc[-2] <= min(res)
    bd = bool(sup) and b["close"] < max(sup) and d["close"].iloc[-2] >= max(sup)
    ce = [(f"resistance ₹{min(res) if res else 0:,.0f} breakout", brk), (f"ATM அருகில் call OI குறைவு ({ce_chg / 1e5:+.1f} L)", ce_chg < 0),
          (f"put OI கூடுது ({pe_chg / 1e5:+.1f} L)", pe_chg > 0), ("futures OI — data இல்லை (neutral)", True), _vol_chk(d, 1.5)]
    if brk and _ok(ctx, "S05", "CE", ce):
        return _plan("S05", "CE", b["close"], min(res) - 0.5 * ctx["atr"].iloc[-1], "resistance break + call writers exit", ce)
    pe = [(f"support ₹{max(sup) if sup else 0:,.0f} breakdown", bd), (f"put OI குறைவு ({pe_chg / 1e5:+.1f} L)", pe_chg < 0),
          (f"call OI கூடுது ({ce_chg / 1e5:+.1f} L)", ce_chg > 0), ("futures OI — data இல்லை (neutral)", True), _vol_chk(d, 1.5)]
    if bd and _ok(ctx, "S05", "PE", pe):
        return _plan("S05", "PE", b["close"], max(sup) + 0.5 * ctx["atr"].iloc[-1], "support break + put writers exit", pe)
    return None


# ───────────────────────── S06 · Relative Strength Momentum (stocks) ─────────────────────────
def s06(d, ctx):
    if ctx["sym"] in IDX or ctx["mcx"] or ctx.get("bench_r30") is None or len(d) < 8:
        return None
    lv = ctx["lv"]
    b = d.iloc[-1]
    r30 = (b["close"] / d["close"].iloc[-7] - 1) * 100
    gap = r30 - ctx["bench_r30"]
    r = ctx["rsi"].iloc[-1]
    rv = rvol(d)
    sec = ctx.get("sector_pct")
    if "PDH" not in lv:
        return None
    ce = [(f"30 நிமிஷம் NIFTY-ஐ விட {gap:+.2f} pp ≥ 0.75", gap >= 0.75), (f"sector bullish ({sec:+.2f}%)" if sec is not None else "sector data இல்லை", sec is not None and sec > 0.2),
          ("VWAP மேல", b["close"] > lv["VWAP"]), (f"PDH ₹{lv['PDH']:,.2f} breakout", b["close"] > lv["PDH"]),
          (f"relative volume {rv}× > 2", (rv or 0) > 2), (f"RSI {r:.0f} 60–75", 60 <= r <= 75)]
    if _ok(ctx, "S06", "CE", ce):
        return _plan("S06", "CE", b["close"], d["low"].iloc[-6:].min(), f"NIFTY-ஐ விட {gap:+.2f} pp strong", ce)
    pe = [(f"30 நிமிஷம் NIFTY-ஐ விட {gap:+.2f} pp ≤ −0.75", gap <= -0.75), (f"sector bearish ({sec:+.2f}%)" if sec is not None else "sector data இல்லை", sec is not None and sec < -0.2),
          ("VWAP கீழ", b["close"] < lv["VWAP"]), (f"PDL ₹{lv['PDL']:,.2f} breakdown", b["close"] < lv["PDL"]),
          (f"relative volume {rv}× > 2", (rv or 0) > 2), (f"RSI {r:.0f} 25–40", 25 <= r <= 40)]
    if _ok(ctx, "S06", "PE", pe):
        return _plan("S06", "PE", b["close"], d["high"].iloc[-6:].max(), f"NIFTY-ஐ விட {gap:+.2f} pp weak", pe)
    return None


# ───────────────────────── S07 · Order Block + FVG (first retest) ─────────────────────────
def s07(d, ctx):
    n = len(d)
    if n < 40:
        return None
    a = float(ctx["atr"].iloc[-1])
    b = d.iloc[-1]
    O, H, L, C = d["open"].values, d["high"].values, d["low"].values, d["close"].values
    for bull in (True, False):
        for s in range(n - 20, n - 4):                 # impulse start s … within the last 20 candles
            ob = s - 1
            if ob < 1 or (C[ob] < O[ob]) != bull:      # bullish setup: OB = last BEARISH candle before the impulse
                continue
            seg = slice(s, min(n - 1, s + 6))
            if bull:
                move = H[seg].max() - L[ob]
                prev_hi = H[max(0, ob - 10):ob].max()
                bos = C[seg].max() > prev_hi
                fvg = any(H[j - 2] < L[j] for j in range(s + 1, min(n - 1, s + 6)))
                after = slice(min(n - 1, s + 6), n - 1)
                fresh = L[after].min() > H[ob] if after.start < after.stop else True
                touch = b["low"] <= H[ob] and b["close"] > H[ob] and b["close"] > b["open"]
                ch = [("bullish BOS (முந்தைய high மேல close)", bos), (f"move {move / a:.1f} ATR ≥ 1.5", move >= 1.5 * a), ("bullish FVG", fvg),
                      ("first retest மட்டும்", fresh), ("OB-ல bullish rejection", touch)]
                if _ok(ctx, "S07", "CE", ch):
                    return _plan("S07", "CE", b["close"], L[ob], f"order block ₹{L[ob]:,.2f}–{H[ob]:,.2f} retest", ch)
            else:
                move = H[ob] - L[seg].min()
                prev_lo = L[max(0, ob - 10):ob].min()
                bos = C[seg].min() < prev_lo
                fvg = any(L[j - 2] > H[j] for j in range(s + 1, min(n - 1, s + 6)))
                after = slice(min(n - 1, s + 6), n - 1)
                fresh = H[after].max() < L[ob] if after.start < after.stop else True
                touch = b["high"] >= L[ob] and b["close"] < L[ob] and b["close"] < b["open"]
                ch = [("bearish BOS (முந்தைய low கீழ close)", bos), (f"move {move / a:.1f} ATR ≥ 1.5", move >= 1.5 * a), ("bearish FVG", fvg),
                      ("first retest மட்டும்", fresh), ("OB-ல bearish rejection", touch)]
                if _ok(ctx, "S07", "PE", ch):
                    return _plan("S07", "PE", b["close"], H[ob], f"order block ₹{L[ob]:,.2f}–{H[ob]:,.2f} retest", ch)
    return None


# ───────────────────────── S08 · Multi-Timeframe Trend Alignment ─────────────────────────
def s08(d, ctx):
    dd, d60, d15 = ctx.get("daily"), ctx["d60"], ctx["d15"]
    if dd is None or len(dd) < 50 or len(d60) < 3 or len(d15) < 10:
        return None
    b = d.iloc[-1]
    e50d = ema(dd["close"], 50).iloc[-1]
    r, ax = ctx["rsi"].iloc[-1], ctx["adx"].iloc[-1]
    vw = ctx["lv"]["VWAP"]
    hh = d60["high"].iloc[-1] > d60["high"].iloc[-2] and d60["low"].iloc[-1] > d60["low"].iloc[-2]
    ll = d60["high"].iloc[-1] < d60["high"].iloc[-2] and d60["low"].iloc[-1] < d60["low"].iloc[-2]
    bos15u = d15["close"].iloc[-2:].max() > d15["high"].iloc[-10:-2].max()
    bos15d = d15["close"].iloc[-2:].min() < d15["low"].iloc[-10:-2].min()
    brk = b["close"] > d["high"].iloc[-13:-1].max()
    bd = b["close"] < d["low"].iloc[-13:-1].min()
    ce = [(f"daily EMA 50 ₹{e50d:,.2f} மேல", b["close"] > e50d), ("1 hour HH + HL", hh), ("15-min bullish BOS", bos15u), ("5-min breakout", brk),
          (f"RSI {r:.0f} 55–75", 55 <= r <= 75), (f"ADX {ax:.0f} > 25", ax > 25), _vol_chk(d, 1.5), ("VWAP மேல", b["close"] > vw)]
    if _ok(ctx, "S08", "CE", ce):
        return _plan("S08", "CE", b["close"], d15["low"].iloc[-4:].min(), "daily · 1h · 15m · 5m எல்லாம் மேல", ce)
    pe = [(f"daily EMA 50 ₹{e50d:,.2f} கீழ", b["close"] < e50d), ("1 hour LH + LL", ll), ("15-min bearish BOS", bos15d), ("5-min breakdown", bd),
          (f"RSI {r:.0f} 25–45", 25 <= r <= 45), (f"ADX {ax:.0f} > 25", ax > 25), _vol_chk(d, 1.5), ("VWAP கீழ", b["close"] < vw)]
    if _ok(ctx, "S08", "PE", pe):
        return _plan("S08", "PE", b["close"], d15["high"].iloc[-4:].max(), "daily · 1h · 15m · 5m எல்லாம் கீழ", pe)
    return None


# ───────────────────────── S09 · Global Market Confirmation (MCX) ─────────────────────────
def s09(d, ctx):
    return None                                        # no COMEX / WTI / Henry Hub / LME / USDINR candle feed in the terminal → blocked


S09_BLOCK = "COMEX / WTI / Henry Hub / LME / USDINR live candles terminal-ல இல்லை — guess பண்ணாம block"


# ───────────────────────── S10 · Support & Resistance PRO §3.14 ─────────────────────────
def s10(d, ctx):
    lv = dict(ctx["lv"])
    ix = ctx.get("ix") or {}
    if ix.get("support"):
        lv["OI support"] = float(ix["support"])
    if ix.get("resistance"):
        lv["OI resistance"] = float(ix["resistance"])
    sh, sl_ = swings(d.iloc[-60:-2])
    for i, (_, v) in enumerate(sh[-3:]):
        lv[f"swing high {i + 1}"] = v
    for i, (_, v) in enumerate(sl_[-3:]):
        lv[f"swing low {i + 1}"] = v
    b = d.iloc[-1]
    a = float(ctx["atr"].iloc[-1])
    rng = max(1e-9, b["high"] - b["low"])
    d15 = ctx["d15"]
    if len(d15) < 22:
        return None
    up15 = ema(d15["close"], 9).iloc[-1] > ema(d15["close"], 21).iloc[-1]
    dn15 = ema(d15["close"], 9).iloc[-1] < ema(d15["close"], 21).iloc[-1]
    tol = 0.3 * a
    lvls = sorted(lv.items(), key=lambda kv: kv[1])
    # CE — bullish rejection at a cluster of ≥ 2 supports
    zone = [k for k, v in lvls if abs(b["low"] - v) <= tol and v < b["close"]]
    lw = (min(b["open"], b["close"]) - b["low"]) / rng
    above = [v for k, v in lvls if v > b["close"] + 0.25 * a]
    if len(zone) >= 2:
        ch = [(f"{len(zone)} support levels ஒன்னா ({', '.join(zone[:3])})", True), (f"bullish rejection (lower wick {lw:.0%})", b["close"] > b["open"] and lw >= 0.4),
              ("5-min close level மேல", True), ("15-min bullish trend", up15), _vol_chk(d, 1.5)]
        if _ok(ctx, "S10", "CE", ch):
            stop = min(lv[k] for k in zone) - 0.2 * a
            return _s10_plan("CE", b["close"], min(stop, b["low"]), above, ch, f"support cluster {', '.join(zone[:3])} bounce")
    zone = [k for k, v in lvls if abs(b["high"] - v) <= tol and v > b["close"]]
    uw = (b["high"] - max(b["open"], b["close"])) / rng
    below = [v for k, v in lvls if v < b["close"] - 0.25 * a]
    if len(zone) >= 2:
        ch = [(f"{len(zone)} resistance levels ஒன்னா ({', '.join(zone[:3])})", True), (f"bearish rejection (upper wick {uw:.0%})", b["close"] < b["open"] and uw >= 0.4),
              ("5-min close level கீழ", True), ("15-min bearish trend", dn15), _vol_chk(d, 1.5)]
        if _ok(ctx, "S10", "PE", ch):
            stop = max(lv[k] for k in zone) + 0.2 * a
            return _s10_plan("PE", b["close"], max(stop, b["high"]), below, ch, f"resistance cluster {', '.join(zone[:3])} rejection")
    return None


def _s10_plan(side, entry, stop, nxt, ch, why):
    """targets = next practical levels; T1 must be ≥ 2R (min R:R 1:2) else filled by R multiples."""
    R = abs(entry - stop)
    sg = 1 if side == "CE" else -1
    lv = sorted({round(v, 2) for v in nxt if sg * (v - entry) >= 2 * R}, key=lambda v: sg * (v - entry))
    T = (lv + [entry + sg * k * R for k in (2, 3, 4)])
    T = sorted(set(round(float(x), 2) for x in T), key=lambda v: sg * (v - entry))[:3]
    p = _plan("S10", side, entry, stop, why, ch, rr=(2, 3, 4))
    if p:
        p["targets"] = T
        p["rr"] = [round(sg * (t - entry) / R, 1) for t in T]
    return p


FN = {"S01": s01, "S02": s02, "S03": s03, "S04": s04, "S05": s05, "S06": s06, "S07": s07, "S08": s08, "S09": s09, "S10": s10}
MARKET_OK = {"S06": ("STOCK",), "S09": ("MCX",)}


# ───────────────────────── master score (100) ─────────────────────────
def master_score(d, ctx, p):
    side = p["side"]
    up = side == "CE"
    b = d.iloc[-1]
    pts, rows = 0, []

    def add(name, got, mx, note=""):
        nonlocal pts
        pts += got
        rows.append([name, got, mx, note])
    sh, sl_ = swings(d.iloc[-40:])
    if len(sh) >= 2 and len(sl_) >= 2:
        st = (sh[-1][1] > sh[-2][1] and sl_[-1][1] > sl_[-2][1]) if up else (sh[-1][1] < sh[-2][1] and sl_[-1][1] < sl_[-2][1])
        half = (sl_[-1][1] > sl_[-2][1]) if up else (sh[-1][1] < sh[-2][1])
        add("Market structure", 15 if st else 8 if half else 0, 15, "HH+HL" if up else "LH+LL")
    else:
        add("Market structure", 5, 15, "swings குறைவு")
    d15, d60 = ctx["d15"], ctx["d60"]
    m15 = len(d15) >= 22 and ((ema(d15["close"], 9).iloc[-1] > ema(d15["close"], 21).iloc[-1]) == up)
    m60 = len(d60) >= 22 and ((d60["close"].iloc[-1] > ema(d60["close"], 21).iloc[-1]) == up)
    add("Multi-timeframe", (8 if m15 else 0) + (7 if m60 else 0), 15, f"15m {'✓' if m15 else '✗'} · 1h {'✓' if m60 else '✗'}")
    opp = [v for v in ctx["lv"].values() if (v > p["entry"] if up else v < p["entry"])]
    room = min((abs(v - p["entry"]) for v in opp), default=None)
    add("Support & resistance", 10 if room is None or room >= p["R"] else 4, 10, "எதிர் level ≥ 1R தூரம்" if room is None or room >= p["R"] else "எதிர் level கிட்ட")
    rv = rvol(d)
    add("Volume", 7 if rv is None else 10 if rv >= 1.5 else 5 if rv >= 1.2 else 0, 10, "index — neutral" if rv is None else f"{rv}×")
    vw = (b["close"] > ctx["lv"]["VWAP"]) == up
    em = (ema(d["close"], 9).iloc[-1] > ema(d["close"], 21).iloc[-1]) == up
    add("VWAP & EMA", (5 if vw else 0) + (5 if em else 0), 10)
    ix = ctx.get("ix")
    if ix and ix.get("chain"):
        spot = float(ix.get("spot") or b["close"])
        near = [r for r in ix["chain"] if abs(r["strike"] - spot) <= spot * 0.01]
        ce_ = sum(((r.get("CE") or {}).get("chg") or 0) for r in near)
        pe_ = sum(((r.get("PE") or {}).get("chg") or 0) for r in near)
        agree = (pe_ > ce_) == up
        add("OI confirmation", 10 if agree else 0, 10, f"puts {pe_ / 1e5:+.1f} L / calls {ce_ / 1e5:+.1f} L")
    else:
        add("OI confirmation", 5, 10, "OI data இல்லை — neutral")
    r = ctx["rsi"].iloc[-1]
    band = (55 <= r <= 75) if up else (25 <= r <= 45)
    add("Momentum", 10 if band else 5 if ((50 <= r < 55) if up else (45 < r <= 50)) else 0, 10, f"RSI {r:.0f}")
    add("Volatility", 5 if ctx["atr5"].iloc[-1] > ctx["atr"].iloc[-1] else 2, 5)
    add("Option liquidity", 0, 5, "option quote-க்கு அப்புறம்")
    rr2 = p["rr"][1] if len(p["rr"]) > 1 else 2
    add("Risk reward", 10 if rr2 >= 3 else 7 if rr2 >= 2 else 0, 10, f"T2 = {rr2}R")
    return pts, rows


def band(score):
    return "🟣 JACKPOT" if score >= CFG["jackpot"] else "🟢 STRONG BUY" if score >= CFG["strong"] else "🟡 WATCHLIST" if score >= CFG["min_score"] else "🔴 NO TRADE"


def context(sym, d, regime, ix=None, daily=None, bench_r30=None, sector_pct=None):
    return {"sym": sym, "mcx": sym in MCX, "lv": levels(d), "rsi": rsi(d["close"]), "atr": atr(d), "atr5": atr(d, 5), "adx": adx(d),
            "d15": resample(d, "15min"), "d60": resample(d, "60min"), "ix": ix, "daily": daily, "bench_r30": bench_r30, "sector_pct": sector_pct,
            "regime": regime}


def scan(sym, d, regime, **kw):
    """→ (setups, notes). Runs only the strategies the regime table activates (S09 always for MCX, blocked without global data)."""
    if d is None or len(d) < 60:
        return [], ["candles குறைவு"]
    ctx = context(sym, d, regime, **kw)
    mk = "MCX" if ctx["mcx"] else "INDEX" if sym in IDX else "STOCK"
    fit = set(REGIME.get(regime, ()))
    act = [k for k in FN if k != "S09"]                 # v265: ALL strategies every scan (user: calls from every strategy); regime = score, not a gate
    if mk == "MCX":
        act.append("S09")
        fit.add("S09")
    out, notes = [], []
    ctx["ran"] = []
    for sid in dict.fromkeys(act):
        if sid in MARKET_OK and mk not in MARKET_OK[sid]:
            continue
        ctx["ran"].append(sid)
        try:
            p = FN[sid](d, ctx)
        except Exception as e:                          # one broken detector never stops the others
            notes.append(f"{sid}: {str(e)[:60]}")
            continue
        if p:
            p = noise_sl(p, ctx)
            sc, rows = master_score(d, ctx, p)
            if sid not in fit:                          # v268: off-regime −10 (was −5: S02 Breakout+Retest 0 % on 30/31-12 came off-regime)
                sc -= 10
                rows = list(rows) + [["Regime fit", -10, 0, f"{regime} regime-க்கு இது முதல் தேர்வு இல்லை"]]
                p["why"] = (p.get("why") or "") + f" · ⚠ {regime} regime-க்கு இது முதல் தேர்வு இல்லை"
            p.update(score=sc, score_rows=rows, regime=regime, market=mk, regime_fit=sid in fit)
            out.append(p)
    SCAN_INFO.update(ran=ctx["ran"], near=ctx.get("near") or [])
    if len({p["side"] for p in out}) > 1:               # v265: CE + PE together → keep only the stronger side (was: drop both)
        best = max(out, key=lambda p: p["score"])
        notes.append(f"{sym}: CE + PE ஒரே நேரத்துல — {best['side']} (score {best['score']}) மட்டும்")
        out = [p for p in out if p["side"] == best["side"]]
    return out, notes


def noise_sl(p, ctx, k_min=0.6, k_buf=0.1):
    """v268: SL never inside 5-min noise — buffer 0.1×ATR beyond the structure, at least 0.6×ATR(14) away; targets keep the strategy's R multiples."""
    try:
        a = float(ctx["atr"].iloc[-1])
        if not a or a != a:
            return p
        R0 = float(p["R"])
        R = max(R0 + k_buf * a, k_min * a)
        sg = 1 if p["side"] == "CE" else -1
        e = float(p["entry"])
        return dict(p, stop=round(e - sg * R, 2), R=round(R, 2), stop0=p["stop"], targets=[round(e + sg * k * R, 2) for k in p["rr"]],
                    why=(p.get("why") or "") + f" · SL {R0:,.2f}→{R:,.2f} (0.6×ATR floor + buffer)")
    except Exception:
        return p


SCAN_INFO = {"ran": [], "near": []}                    # last scan() call: strategies run + one-check-short setups
