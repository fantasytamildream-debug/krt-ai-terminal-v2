"""🧠 v196 CONFLUENCE ENGINE — how an experienced chart reader takes an entry: LOCATION first, then a TRIGGER candle, then CONFIRMATION.

Inputs: one chart (OHLCV, closed candles, any timeframe) · optional higher-timeframe trend · optional pair chart (for SMT).
Building blocks (all from the candles, no future bars):
  smc.analyse()      liquidity sweeps · BOS / CHoCH / MSS · FVG · order blocks · displacement · VWAP reclaim / rejection · premium / discount
  candles.scan()     60 candlestick patterns (krt/candles.py)
  histintel.zones()  support / resistance clusters from swing points (≥ 2 touches)
  Fibonacci          last swing → golden pocket 50–65 %
  SMT                this chart made a higher low (lower high) while the pair made a lower low (higher high) on the last two swings
The 20 confirmation combinations (10 bullish, 10 bearish) are listed in COMBOS. A combination fires only on the last 3 candles.
Trade plan: entry = last close (the confirmation candle) · SL = beyond the pattern / zone / sweep extreme + 0.2 ATR ·
  targets = the nearest OPPOSING liquidity (swing highs / lows, S/R zones, equal highs / lows) ≥ 1 R away; R-multiples only when
  nothing is left (marked "R") · T1 < 1.5 R → REJECTED (no room). Score 0–100 = checklist, NOT a win %.
Strategy coverage (50 names): computed where candles can answer it; order flow / footprint / CVD / OI need tick or option data
  → marked "na" here (Option-chain and OI live in their own tabs).
"""
import numpy as np
import pandas as pd

from . import candles as CD
from . import histintel as HI
from . import smc as SMC

COMBOS = {
    "CE": ["Liquidity Sweep + Bullish Engulfing", "Support + Hammer + Green Confirmation", "Bullish Order Block + Morning Star",
           "Fibonacci Golden Pocket + Bullish Pin Bar", "Bullish FVG Retest + Bullish Engulfing", "Bullish CHoCH + Retest + Green Candle",
           "Resistance Breakout + Retest + Marubozu", "VWAP Reclaim + Bullish Engulfing", "Bullish SMT Divergence + Displacement",
           "Demand Zone + Tweezer Bottom"],
    "PE": ["Liquidity Sweep + Bearish Engulfing", "Resistance + Shooting Star + Red Confirmation", "Bearish Order Block + Evening Star",
           "Fibonacci Golden Pocket + Bearish Pin Bar", "Bearish FVG Retest + Bearish Engulfing", "Bearish CHoCH + Retest + Red Candle",
           "Support Breakdown + Retest + Marubozu", "VWAP Rejection + Bearish Engulfing", "Bearish SMT Divergence + Displacement",
           "Supply Zone + Tweezer Top"],
}
REVERSAL_UP = ("Hammer", "Bullish Pin Bar", "Dragonfly Doji", "Inverted Hammer", "Bullish Engulfing", "Morning Star", "Morning Doji Star",
               "Piercing Line", "Tweezer Bottom", "Three Outside Up", "Three Inside Up", "Bullish Harami")
REVERSAL_DN = ("Shooting Star", "Bearish Pin Bar", "Gravestone Doji", "Hanging Man", "Bearish Engulfing", "Evening Star", "Evening Doji Star",
               "Dark Cloud Cover", "Tweezer Top", "Three Outside Down", "Three Inside Down", "Bearish Harami")
NA = {"Elliott Wave Theory": "wave count subjective — auto count not reliable", "Gann Theory": "angles / time cycles not automated",
      "Order Flow Analysis": "tick-by-tick data தேவை (Angel candles-ல இல்லை)", "Footprint Chart Analysis": "bid/ask volume per price தேவை",
      "Statistical Arbitrage": "pair trading engine இல்லை", "Intermarket Analysis": "global markets tab பாருங்க",
      "Open Interest Analysis": "OI → Option chain / Gamma tab", "Option Chain Analysis": "Option chain tab", "Market Sentiment Analysis": "News tab"}
STRATS = ["ICT – Inner Circle Trader", "SMC – Smart Money Concepts", "SMT – Smart Money Technique Divergence", "Price Action Trading",
          "Fibonacci Analysis", "Elliott Wave Theory", "Gann Theory", "Wyckoff Method", "Dow Theory", "Harmonic Pattern Analysis",
          "Supply & Demand Analysis", "Support & Resistance Analysis", "Market Structure Analysis", "Liquidity Analysis", "Order Block Analysis",
          "Fair Value Gap (FVG)", "Volume Profile Analysis", "Market Profile Analysis", "Order Flow Analysis", "Footprint Chart Analysis",
          "Volume Spread Analysis (VSA)", "Cumulative Volume Delta (CVD)", "VWAP Analysis", "Anchored VWAP Analysis", "Open Interest Analysis",
          "Option Chain Analysis", "Candlestick Pattern Analysis", "Classical Chart Pattern Analysis", "Trendline & Channel Analysis",
          "Multi-Timeframe Analysis (MTF)", "Breakout & Retest Strategy", "Opening Range Breakout (ORB)", "Central Pivot Range (CPR)",
          "Pivot Point Analysis", "Momentum Trading", "Mean Reversion Strategy", "Trend Following Strategy", "Statistical Arbitrage",
          "Quantitative Analysis", "Relative Strength Analysis", "Intermarket Analysis", "Divergence Analysis", "Volatility Analysis",
          "Auction Market Theory (AMT)", "Historical Price Reaction Analysis", "Institutional Activity Analysis", "Market Sentiment Analysis",
          "Seasonality Analysis", "Fractal Market Analysis", "Multi-Strategy Confluence Analysis"]


def _rsi(C, n=14):
    d = np.diff(C)
    if len(d) < n + 1:
        return np.full(len(C), 50.0)
    up = pd.Series(np.where(d > 0, d, 0.0)).ewm(alpha=1 / n, adjust=False).mean()
    dn = pd.Series(np.where(d < 0, -d, 0.0)).ewm(alpha=1 / n, adjust=False).mean()
    rs = up / dn.replace(0, 1e-9)
    return np.concatenate([[50.0], (100 - 100 / (1 + rs)).values])


def _ema(C, n):
    return pd.Series(C).ewm(span=n, adjust=False).mean().values


def _swings(H, L, k=3, back=80):
    n = len(H) - 1
    hs = [i for i in range(max(k, n - back), n - k + 1) if H[i] == H[i - k:i + k + 1].max()]
    ls = [i for i in range(max(k, n - back), n - k + 1) if L[i] == L[i - k:i + k + 1].min()]
    return hs, ls


def _fib(H, L, look):
    n = len(H)
    s = max(0, n - look)
    ih = s + int(np.argmax(H[s:])); il = s + int(np.argmin(L[s:]))
    hi, lo = float(H[ih]), float(L[il])
    r = hi - lo
    if r <= 0:
        return None
    up = il < ih
    at = (lambda f: hi - r * f) if up else (lambda f: lo + r * f)
    gp = sorted([at(0.5), at(0.65)])
    return {"up": up, "hi": hi, "lo": lo, "gp": gp, "f786": at(0.786), "f618": at(0.618)}


def _vp(H, L, C, V, bins=24, back=120):
    """volume-at-price from candle typical price (approximation — no tick data) → POC + 70 % value area."""
    s = max(0, len(C) - back)
    tp = (H[s:] + L[s:] + C[s:]) / 3
    v = V[s:]
    if v.sum() <= 0:
        return None
    lo, hi = float(L[s:].min()), float(H[s:].max())
    if hi <= lo:
        return None
    edges = np.linspace(lo, hi, bins + 1)
    idx = np.clip(np.digitize(tp, edges) - 1, 0, bins - 1)
    hist = np.bincount(idx, weights=v, minlength=bins)
    p = int(np.argmax(hist))
    tot, acc, a, b = hist.sum(), hist[p], p, p
    while acc < 0.7 * tot and (a > 0 or b < bins - 1):
        if b < bins - 1 and (a == 0 or hist[b + 1] >= hist[a - 1]):
            b += 1; acc += hist[b]
        else:
            a -= 1; acc += hist[a]
    return {"poc": float((edges[p] + edges[p + 1]) / 2), "val": float(edges[a]), "vah": float(edges[b + 1])}


def _avwap(H, L, C, V, i0):
    tp = (H[i0:] + L[i0:] + C[i0:]) / 3
    v = V[i0:]
    return float((tp * v).sum() / v.sum()) if v.sum() > 0 else None


def analyse(df, sym=None, tf="5m", htf=None, pair=None, daily=False, chart=None):
    """→ {"decision","side","score","signals":[...],"checklist":[...],"markers":[...],"tally":{bull,bear}} or None."""
    if df is None or len(df) < 40:
        return None
    df = df[~df.index.duplicated()].sort_index()
    if "volume" not in df.columns:
        df = df.assign(volume=0.0)
    df = df[["open", "high", "low", "close", "volume"]].astype("float64")
    O, H, L, C, V = (df[k].values for k in ("open", "high", "low", "close", "volume"))
    n = len(C)
    last = n - 1
    a = float(HI._atr(df, 14).iloc[-1]) or float(np.mean(H[-14:] - L[-14:])) or 1e-6
    hasv = float(V[-30:].sum()) > 0
    try:
        an = SMC.analyse(df)
    except Exception:
        an = None
    ev = (an or {}).get("events") or []
    marks = CD.scan(df, last=min(150, n - 12))
    recent = [m for m in marks if m["i"] >= last - 2]
    Z = [z for z in HI.zones(df, a) if z.get("piv", 1) >= 2]
    sup = sorted([z for z in Z if z["hi"] < C[-1] + 0.3 * a], key=lambda z: -z["hi"])
    res = sorted([z for z in Z if z["lo"] > C[-1] - 0.3 * a], key=lambda z: z["lo"])
    fib = _fib(H, L, 60 if daily else 75)
    va = float(V[-21:-1].mean()) if hasv else 0
    vx = float(V[-1] / va) if va > 0 else None

    def E(names, side, w):
        xs = [e for e in ev if e["name"] in names and e["side"] == side and e["i"] >= last - w]
        return xs[-1] if xs else None

    def M(names, w=2):
        xs = [m for m in marks if m["name"] in names and m["i"] >= last - w]
        return xs[-1] if xs else None

    def in_z(px, lo, hi, tol=0.25):
        return lo - tol * a <= px <= hi + tol * a

    sig = []

    def fire(side, k, why, stop, trig):
        sig.append({"side": side, "combo": COMBOS[side][k], "k": k + 1, "why": why, "stop": float(stop), "trigger": trig})

    obs = [o for o in (an or {}).get("obs") or [] if not o.get("broken")]
    fvgs = [f for f in (an or {}).get("fvgs") or [] if not f.get("filled")]
    # 1 sweep + engulfing
    for sd, sw, nm in (("CE", "SSL sweep", ("Bullish Engulfing", "Three Outside Up")), ("PE", "BSL sweep", ("Bearish Engulfing", "Three Outside Down"))):
        e, m = E((sw,), "BULL" if sd == "CE" else "BEAR", 6), M(nm)
        if e and m:
            fire(sd, 0, f"{sw} ₹{e['level']:,.2f} → {m['name']} ({m['t']})", (e.get("ext") or (L[m['i']] if sd == "CE" else H[m['i']])) + (-0.2 if sd == "CE" else 0.2) * a, m)
    # 2 support + hammer + green / resistance + shooting star + red
    for sd, nm, zs in (("CE", ("Hammer", "Bullish Pin Bar", "Dragonfly Doji"), sup[:3]), ("PE", ("Shooting Star", "Bearish Pin Bar", "Gravestone Doji"), res[:3])):
        m = M(nm, 3)
        if m and m["i"] < last:
            j = m["i"]
            z = next((z for z in zs if in_z(L[j] if sd == "CE" else H[j], z["lo"], z["hi"])), None)
            conf = any((C[x] > O[x] and C[x] > H[j]) if sd == "CE" else (C[x] < O[x] and C[x] < L[j]) for x in range(j + 1, n))
            if z and conf:
                fire(sd, 1, f"{'support' if sd == 'CE' else 'resistance'} ₹{z['lo']:,.2f}–{z['hi']:,.2f} ({z['piv']} touches) + {m['name']} + "
                            f"{'பச்சை' if sd == 'CE' else 'சிவப்பு'} confirmation", (L[j] - 0.2 * a) if sd == "CE" else (H[j] + 0.2 * a), m)
    # 3 OB + star
    for sd, nm, ob_side in (("CE", ("Morning Star", "Morning Doji Star", "Bullish Abandoned Baby"), "BULL"), ("PE", ("Evening Star", "Evening Doji Star", "Bearish Abandoned Baby"), "BEAR")):
        m = M(nm)
        if m:
            px = min(L[m["i"] - 2:m["i"] + 1]) if sd == "CE" else max(H[m["i"] - 2:m["i"] + 1])
            o = next((o for o in reversed(obs) if o["side"] == ob_side and in_z(px, o["bot"], o["top"], 0.2)), None)
            if o:
                fire(sd, 2, f"{'Bullish' if sd == 'CE' else 'Bearish'} OB ₹{o['bot']:,.2f}–{o['top']:,.2f} + {m['name']}",
                     (o["bot"] - 0.2 * a) if sd == "CE" else (o["top"] + 0.2 * a), m)
    # 4 fib golden pocket + pin bar
    if fib:
        sd = "CE" if fib["up"] else "PE"
        m = M(("Bullish Pin Bar", "Hammer", "Dragonfly Doji") if sd == "CE" else ("Bearish Pin Bar", "Shooting Star", "Gravestone Doji"))
        if m and in_z(L[m["i"]] if sd == "CE" else H[m["i"]], fib["gp"][0], fib["gp"][1], 0.15):
            fire(sd, 3, f"Fib golden pocket ₹{fib['gp'][0]:,.2f}–{fib['gp'][1]:,.2f} + {m['name']}", fib["f786"] + (-0.1 if sd == "CE" else 0.1) * a, m)
    # 5 FVG retest + engulfing
    for sd, f_side, nm in (("CE", "BULL", ("Bullish Engulfing",)), ("PE", "BEAR", ("Bearish Engulfing",))):
        m = M(nm)
        if m:
            j = m["i"]
            f = next((f for f in reversed(fvgs) if f["side"] == f_side and f.get("made", 0) < j - 1 and
                      (L[j - 1:j + 1].min() <= f["top"] if sd == "CE" else H[j - 1:j + 1].max() >= f["bot"]) and
                      (L[j - 1:j + 1].min() >= f["bot"] - 0.3 * a if sd == "CE" else H[j - 1:j + 1].max() <= f["top"] + 0.3 * a)), None)
            if f:
                fire(sd, 4, f"{'Bullish' if sd == 'CE' else 'Bearish'} FVG ₹{f['bot']:,.2f}–{f['top']:,.2f} retest + {m['name']}",
                     (f["bot"] - 0.2 * a) if sd == "CE" else (f["top"] + 0.2 * a), m)
    # 6 CHoCH + retest + colour candle
    for sd, side in (("CE", "BULL"), ("PE", "BEAR")):
        e = E(("CHOCH", "MSS"), side, 15)
        if e and e["i"] < last:
            lv = e["level"]
            seg = range(e["i"] + 1, n)
            rt = [x for x in seg if L[x] <= lv + 0.25 * a] if sd == "CE" else [x for x in seg if H[x] >= lv - 0.25 * a]
            ok_last = ((C[-1] > O[-1] and C[-1] > lv) if sd == "CE" else (C[-1] < O[-1] and C[-1] < lv)) and abs(C[-1] - O[-1]) >= 0.5 * max(H[-1] - L[-1], 1e-9)
            rt = [x for x in rt if x >= last - 5]
            if rt and ok_last:
                ext = min(L[x] for x in rt) if sd == "CE" else max(H[x] for x in rt)
                fire(sd, 5, f"{e['name']} ₹{lv:,.2f} ({str(df.index[e['i']])[:16]}) → retest → {'பச்சை' if sd == 'CE' else 'சிவப்பு'} candle",
                     ext + (-0.2 if sd == "CE" else 0.2) * a, {"i": last, "name": "confirmation", "t": str(df.index[-1])[:16]})
    # 7 breakout + retest + marubozu
    bm = lambda x, up: (C[x] > O[x] if up else C[x] < O[x]) and abs(C[x] - O[x]) >= 0.75 * max(H[x] - L[x], 1e-9)
    for sd in ("CE", "PE"):
        up = sd == "CE"
        for z in Z:
            edge = z["hi"] if up else z["lo"]
            br = [x for x in range(max(1, n - 12), last) if (C[x] > edge >= C[x - 1] if up else C[x] < edge <= C[x - 1])]
            if not br:
                continue
            seg = range(br[0] + 1, n)
            rt = [x for x in seg if (L[x] <= edge + 0.3 * a and C[x] > edge if up else H[x] >= edge - 0.3 * a and C[x] < edge)]
            if rt and bm(last, up):
                fire(sd, 6, f"{'resistance' if up else 'support'} ₹{z['lo']:,.2f}–{z['hi']:,.2f} break ({str(df.index[br[0]])[:16]}) → retest → "
                            f"{'பச்சை' if up else 'சிவப்பு'} marubozu", (min(L[x] for x in rt) - 0.2 * a) if up else (max(H[x] for x in rt) + 0.2 * a),
                     {"i": last, "name": "Marubozu", "t": str(df.index[-1])[:16]})
                break
    # 8 VWAP reclaim / rejection + engulfing (needs volume)
    if hasv:
        for sd, nm_e, side, nm in (("CE", "VWAP reclaim", "BULL", ("Bullish Engulfing",)), ("PE", "VWAP rejection", "BEAR", ("Bearish Engulfing",))):
            e, m = E((nm_e,), side, 3), M(nm)
            if e and m:
                fire(sd, 7, f"{nm_e} ₹{e['level']:,.2f} + {m['name']}", (L[m['i']] - 0.2 * a) if sd == "CE" else (H[m['i']] + 0.2 * a), m)
    # 9 SMT divergence + displacement (needs the pair chart)
    smt = None
    if pair is not None and len(pair) >= 40:
        try:
            P = pair[~pair.index.duplicated()].sort_index().reindex(df.index).ffill()
            PH, PL = P["high"].values.astype(float), P["low"].values.astype(float)
            hs, ls = _swings(H, L)
            if len(ls) >= 2:
                i1, i2 = ls[-2], ls[-1]
                if L[i2] > L[i1] and PL[i2] < PL[i1]:
                    smt = "CE"
            if len(hs) >= 2:
                i1, i2 = hs[-2], hs[-1]
                if H[i2] < H[i1] and PH[i2] > PH[i1]:
                    smt = smt or "PE"
        except Exception:
            smt = None
    for sd, side in (("CE", "BULL"), ("PE", "BEAR")):
        e = E(("Displacement",), side, 3)
        if smt == sd and e:
            fire(sd, 8, f"SMT divergence vs pair + displacement candle ({str(df.index[e['i']])[:16]})",
                 (min(L[-6:]) - 0.2 * a) if sd == "CE" else (max(H[-6:]) + 0.2 * a), {"i": e["i"], "name": "Displacement", "t": str(df.index[e['i']])[:16]})
    # 10 demand + tweezer bottom / supply + tweezer top
    for sd, nm, ob_side, zs in (("CE", ("Tweezer Bottom",), "BULL", sup[:3]), ("PE", ("Tweezer Top",), "BEAR", res[:3])):
        m = M(nm)
        if m:
            px = min(L[m["i"] - 1:m["i"] + 1]) if sd == "CE" else max(H[m["i"] - 1:m["i"] + 1])
            zz = [(o["bot"], o["top"], "OB") for o in obs if o["side"] == ob_side] + [(z["lo"], z["hi"], "zone") for z in zs]
            hit = next((q for q in zz if in_z(px, q[0], q[1], 0.25)), None)
            if hit:
                fire(sd, 9, f"{'demand' if sd == 'CE' else 'supply'} {hit[2]} ₹{hit[0]:,.2f}–{hit[1]:,.2f} + {m['name']}",
                     (px - 0.2 * a) if sd == "CE" else (px + 0.2 * a), m)

    # ---- targets from opposing liquidity ----
    pools = (an or {}).get("pools") or []
    hs, ls = _swings(H, L, 3, 200)

    def plan(sd, stop):
        e = float(C[-1])
        risk = (e - stop) if sd == "CE" else (stop - e)
        if risk <= 0.15 * a:
            risk = 0.15 * a
            stop = e - risk if sd == "CE" else e + risk
        if sd == "CE":
            lv = [p["price"] for p in pools if p["kind"] == "H" and not p.get("swept")] + [H[i] for i in hs] + [z["mid"] for z in res]
            lv = sorted({round(x, 2) for x in lv if x >= e + 1.0 * risk})
        else:
            lv = [p["price"] for p in pools if p["kind"] == "L" and not p.get("swept")] + [L[i] for i in ls] + [z["mid"] for z in sup]
            lv = sorted({round(x, 2) for x in lv if x <= e - 1.0 * risk}, reverse=True)
        T, src = [], []
        for x in lv:
            if not T or abs(x - T[-1]) >= 0.5 * risk:
                T.append(x); src.append("liq")
            if len(T) == 3:
                break
        k = 2
        while len(T) < 3:
            x = round(e + (k if sd == "CE" else -k) * risk, 2)
            if not T or ((x > T[-1]) if sd == "CE" else (x < T[-1])):
                T.append(x); src.append("R")
            k += 1
        rr = round(abs(T[0] - e) / risk, 2)
        return {"entry": round(e, 2), "sl": round(stop, 2), "targets": T, "tsrc": src, "rr": rr, "risk": round(risk, 2)}

    # ---- checklist of the 50 strategies (computed where candles can answer) ----
    rsi = _rsi(C)
    e20, e50 = _ema(C, 20), _ema(C, 50)
    trend = (an or {}).get("trend")
    ck = []

    def add(name, st, note):
        ck.append({"n": STRATS.index(name) + 1, "name": name, "state": st, "note": note})

    sw_b, sw_s = E(("SSL sweep",), "BULL", 10), E(("BSL sweep",), "BEAR", 10)
    add("ICT – Inner Circle Trader", "bull" if sw_b and not sw_s else "bear" if sw_s and not sw_b else "neutral",
        "SSL sweep" if sw_b else "BSL sweep" if sw_s else "சமீபத்திய sweep இல்லை")
    lastbos = [e for e in ev if e["name"] in ("BOS", "CHOCH", "MSS")]
    lb = lastbos[-1] if lastbos else None
    add("SMC – Smart Money Concepts", "bull" if lb and lb["side"] == "BULL" else "bear" if lb else "neutral",
        f"கடைசி {lb['name']} {lb['side']} ₹{lb['level']:,.2f}" if lb else "BOS/CHoCH இல்லை")
    add("SMT – Smart Money Technique Divergence", {"CE": "bull", "PE": "bear"}.get(smt, "neutral" if pair is not None else "na"),
        "bullish SMT" if smt == "CE" else "bearish SMT" if smt == "PE" else ("divergence இல்லை" if pair is not None else "pair chart இல்லை"))
    lc = recent[-1] if recent else None
    add("Price Action Trading", {"CE": "bull", "PE": "bear"}.get((lc or {}).get("side"), "neutral"), lc["name"] if lc else "சமீபத்திய candle signal இல்லை")
    if fib:
        inside = fib["gp"][0] - 0.2 * a <= C[-1] <= fib["gp"][1] + 0.2 * a
        add("Fibonacci Analysis", ("bull" if fib["up"] else "bear") if inside else "neutral",
            f"golden pocket ₹{fib['gp'][0]:,.2f}–{fib['gp'][1]:,.2f} {'— price உள்ள' if inside else ''}")
    else:
        add("Fibonacci Analysis", "neutral", "clear swing இல்லை")
    for nm_, why in NA.items():
        add(nm_, "na", why)
    rng_hi, rng_lo = float(H[-40:].max()), float(L[-40:].min())
    spring = sw_b and sw_b["level"] <= rng_lo + 0.3 * a
    upthr = sw_s and sw_s["level"] >= rng_hi - 0.3 * a
    add("Wyckoff Method", "bull" if spring else "bear" if upthr else "neutral", "Spring (range low sweep)" if spring else "Upthrust (range high sweep)" if upthr else "range-க்குள்")
    hs2, ls2 = _swings(H, L, 3, 120)
    dow = None
    if len(hs2) >= 2 and len(ls2) >= 2:
        dow = "bull" if H[hs2[-1]] > H[hs2[-2]] and L[ls2[-1]] > L[ls2[-2]] else "bear" if H[hs2[-1]] < H[hs2[-2]] and L[ls2[-1]] < L[ls2[-2]] else "neutral"
    add("Dow Theory", dow or "neutral", {"bull": "HH + HL", "bear": "LH + LL"}.get(dow, "கலப்பு swings"))
    hp = None
    if chart:
        hp = next((p for p in chart.get("all") or [] if p.get("kind") == "harm"), None)
    add("Harmonic Pattern Analysis", ("bull" if hp["side"] == "CE" else "bear") if hp else "neutral", hp["name"] if hp else "XABCD இல்லை")
    near_ob = sorted(obs, key=lambda o: abs((o["top"] + o["bot"]) / 2 - C[-1]))[:1]
    if near_ob:
        o = near_ob[0]
        add("Supply & Demand Analysis", "bull" if o["side"] == "BULL" and o["bot"] <= C[-1] else "bear" if o["side"] == "BEAR" and o["top"] >= C[-1] else "neutral",
            f"{'demand' if o['side'] == 'BULL' else 'supply'} ₹{o['bot']:,.2f}–{o['top']:,.2f}")
        add("Order Block Analysis", "bull" if o["side"] == "BULL" else "bear", f"{o['side']} OB ₹{o['bot']:,.2f}–{o['top']:,.2f}")
    else:
        add("Supply & Demand Analysis", "neutral", "fresh zone இல்லை")
        add("Order Block Analysis", "neutral", "unbroken OB இல்லை")
    s0, r0 = (sup[0] if sup else None), (res[0] if res else None)
    add("Support & Resistance Analysis", "bull" if s0 and C[-1] - s0["hi"] <= 0.5 * a else "bear" if r0 and r0["lo"] - C[-1] <= 0.5 * a else "neutral",
        (f"S ₹{s0['mid']:,.2f} ({s0['piv']}×)" if s0 else "S —") + " · " + (f"R ₹{r0['mid']:,.2f} ({r0['piv']}×)" if r0 else "R —"))
    add("Market Structure Analysis", "bull" if trend == "UP" else "bear" if trend == "DOWN" else "neutral", f"trend {trend or '—'}")
    up_pool = min([p["price"] for p in pools if p["kind"] == "H" and not p.get("swept") and p["price"] > C[-1]] or [None], key=lambda x: x or 9e18)
    dn_pool = max([p["price"] for p in pools if p["kind"] == "L" and not p.get("swept") and p["price"] < C[-1]] or [None], key=lambda x: x or -9e18)
    add("Liquidity Analysis", "neutral", (f"மேல ₹{up_pool:,.2f}" if up_pool else "மேல —") + " · " + (f"கீழ ₹{dn_pool:,.2f}" if dn_pool else "கீழ —"))
    nf = sorted(fvgs, key=lambda f: abs((f["top"] + f["bot"]) / 2 - C[-1]))[:1]
    add("Fair Value Gap (FVG)", ("bull" if nf[0]["side"] == "BULL" else "bear") if nf else "neutral",
        f"{nf[0]['side']} FVG ₹{nf[0]['bot']:,.2f}–{nf[0]['top']:,.2f}" if nf else "unfilled FVG இல்லை")
    vp = _vp(H, L, C, V) if hasv else None
    if vp:
        add("Volume Profile Analysis", "bull" if C[-1] > vp["vah"] else "bear" if C[-1] < vp["val"] else "neutral",
            f"POC ₹{vp['poc']:,.2f} · VA ₹{vp['val']:,.2f}–{vp['vah']:,.2f} (candle approx)")
        add("Market Profile Analysis", "bull" if C[-1] > vp["vah"] else "bear" if C[-1] < vp["val"] else "neutral",
            "value area-க்கு மேல" if C[-1] > vp["vah"] else "value area-க்கு கீழ" if C[-1] < vp["val"] else "value area-க்குள் (balance)")
        add("Auction Market Theory (AMT)", "neutral" if vp["val"] <= C[-1] <= vp["vah"] else ("bull" if C[-1] > vp["vah"] else "bear"),
            "balance" if vp["val"] <= C[-1] <= vp["vah"] else "imbalance — trend")
    else:
        for nm_ in ("Volume Profile Analysis", "Market Profile Analysis", "Auction Market Theory (AMT)"):
            add(nm_, "na", "volume இல்லை (index spot)")
    if hasv and va > 0:
        spread = H[-1] - L[-1]
        vsa = "bull" if C[-1] > O[-1] and spread >= 1.2 * a and V[-1] >= 1.5 * va else "bear" if C[-1] < O[-1] and spread >= 1.2 * a and V[-1] >= 1.5 * va else \
              "bear" if C[-1] > O[-1] and spread <= 0.6 * a and V[-1] <= 0.7 * va else "bull" if C[-1] < O[-1] and spread <= 0.6 * a and V[-1] <= 0.7 * va else "neutral"
        add("Volume Spread Analysis (VSA)", vsa, {"bull": "strength / no supply", "bear": "weakness / no demand"}.get(vsa, "சாதாரண bar"))
        clv = ((C - L) - (H - C)) / np.maximum(H - L, 1e-9)
        dl = (clv * V)[-20:].sum()
        add("Cumulative Volume Delta (CVD)", "bull" if dl > 0 else "bear", "candle-CLV approx (tick delta இல்லை)")
        try:
            vw = (an or {}).get("vwap")
        except Exception:
            vw = None
        add("VWAP Analysis", ("bull" if C[-1] > vw else "bear") if vw else "neutral", f"VWAP ₹{vw:,.2f}" if vw else "—")
        anc = ls2[-1] if ls2 and (not hs2 or ls2[-1] > hs2[-1]) else (hs2[-1] if hs2 else None)
        av = _avwap(H, L, C, V, anc) if anc is not None else None
        add("Anchored VWAP Analysis", ("bull" if C[-1] > av else "bear") if av else "neutral",
            f"AVWAP (last swing {str(df.index[anc])[:16]}) ₹{av:,.2f}" if av else "—")
        big = int(((V[-20:] >= 2 * va)).sum())
        add("Institutional Activity Analysis", ("bull" if C[-1] > C[-20] else "bear") if big >= 2 else "neutral", f"{big} big-volume prints (≥ 2× avg)")
    else:
        for nm_ in ("Volume Spread Analysis (VSA)", "Cumulative Volume Delta (CVD)", "VWAP Analysis", "Anchored VWAP Analysis", "Institutional Activity Analysis"):
            add(nm_, "na", "volume இல்லை (index spot)")
    add("Candlestick Pattern Analysis", {"CE": "bull", "PE": "bear"}.get((lc or {}).get("side"), "neutral"),
        ", ".join(f"{m['name']} {'★' * m['stars']}" for m in recent[-3:]) or "—")
    bp = (chart or {}).get("best")
    add("Classical Chart Pattern Analysis", ("bull" if bp["side"] == "CE" else "bear") if bp and bp.get("status") in ("FORMING", "BREAKOUT") else "neutral",
        f"{bp['name']} · {bp['status']}" if bp else "pattern இல்லை")
    tl = next((p for p in (chart or {}).get("all") or [] if p.get("kind") in ("wedge", "chan", "tri", "broad")), None)
    add("Trendline & Channel Analysis", ("bull" if tl["side"] == "CE" else "bear") if tl else "neutral", tl["name"] if tl else "—")
    add("Multi-Timeframe Analysis (MTF)", {"UP": "bull", "DOWN": "bear"}.get(htf, "neutral" if htf else "na"), f"higher TF {htf}" if htf else "higher TF data இல்லை")
    s7 = [s for s in sig if s["k"] == 7]
    add("Breakout & Retest Strategy", ("bull" if s7[0]["side"] == "CE" else "bear") if s7 else "neutral", s7[0]["why"] if s7 else "—")
    orb = (an or {}).get("orb")
    if orb and not daily:
        add("Opening Range Breakout (ORB)", "bull" if C[-1] > orb["high"] else "bear" if C[-1] < orb["low"] else "neutral",
            f"ORB ₹{orb['low']:,.2f}–{orb['high']:,.2f}")
    else:
        add("Opening Range Breakout (ORB)", "na", "intraday chart-ல மட்டும்")
    try:
        dd = df.resample("1D").agg({"high": "max", "low": "min", "close": "last"}).dropna()
        ph, pl, pc = (float(dd[k].iloc[-2]) for k in ("high", "low", "close")) if len(dd) >= 2 else (None, None, None)
    except Exception:
        ph = pl = pc = None
    if ph and not daily:
        P_ = (ph + pl + pc) / 3
        bc = (ph + pl) / 2
        tc = 2 * P_ - bc
        tc, bc = max(tc, bc), min(tc, bc)
        add("Central Pivot Range (CPR)", "bull" if C[-1] > tc else "bear" if C[-1] < bc else "neutral", f"CPR ₹{bc:,.2f}–{tc:,.2f}")
        r1, s1 = 2 * P_ - pl, 2 * P_ - ph
        add("Pivot Point Analysis", "bull" if C[-1] > P_ else "bear", f"P ₹{P_:,.2f} · R1 ₹{r1:,.2f} · S1 ₹{s1:,.2f}")
    else:
        add("Central Pivot Range (CPR)", "na", "intraday chart-ல மட்டும்")
        add("Pivot Point Analysis", "na", "intraday chart-ல மட்டும்")
    roc = (C[-1] / C[-11] - 1) * 100 if n > 11 else 0
    add("Momentum Trading", "bull" if rsi[-1] > 55 and roc > 0 else "bear" if rsi[-1] < 45 and roc < 0 else "neutral", f"RSI {rsi[-1]:.0f} · ROC10 {roc:+.2f}%")
    sd20 = float(np.std(C[-20:])) or 1e-9
    z = (C[-1] - float(np.mean(C[-20:]))) / sd20
    add("Mean Reversion Strategy", "bear" if z > 2 else "bull" if z < -2 else "neutral", f"z-score {z:+.2f} (±2 = stretched)")
    add("Trend Following Strategy", "bull" if e20[-1] > e50[-1] and C[-1] > e20[-1] else "bear" if e20[-1] < e50[-1] and C[-1] < e20[-1] else "neutral",
        "EMA20 > EMA50" if e20[-1] > e50[-1] else "EMA20 < EMA50")
    if pair is not None and len(pair) >= 25:
        try:
            pc_ = pair["close"].astype(float).values
            rs_ = (C[-1] / C[-21]) / (pc_[-1] / pc_[-21])
            add("Relative Strength Analysis", "bull" if rs_ > 1.01 else "bear" if rs_ < 0.99 else "neutral", f"20-candle RS vs pair {rs_:.3f}")
        except Exception:
            add("Relative Strength Analysis", "na", "—")
    else:
        add("Relative Strength Analysis", "na", "pair chart இல்லை")
    dv = "neutral"
    if len(hs2) >= 2 and H[hs2[-1]] > H[hs2[-2]] and rsi[hs2[-1]] < rsi[hs2[-2]] - 2:
        dv = "bear"
    if len(ls2) >= 2 and L[ls2[-1]] < L[ls2[-2]] and rsi[ls2[-1]] > rsi[ls2[-2]] + 2:
        dv = "bull" if dv == "neutral" else "neutral"
    add("Divergence Analysis", dv, {"bull": "bullish RSI divergence", "bear": "bearish RSI divergence"}.get(dv, "divergence இல்லை"))
    bbw = pd.Series(C).rolling(20).std().values * 4 / np.maximum(pd.Series(C).rolling(20).mean().values, 1e-9)
    pct = float((bbw[-120:] < bbw[-1]).mean() * 100) if n > 40 else 50
    add("Volatility Analysis", "neutral", f"BB width {pct:.0f}th percentile" + (" — squeeze (பெரிய move வரலாம்)" if pct <= 15 else ""))
    hz = next((z for z in Z if in_z(C[-1], z["lo"], z["hi"], 0.3)), None)
    add("Historical Price Reaction Analysis", "neutral", f"price ₹{hz['lo']:,.2f}–{hz['hi']:,.2f} zone-ல — {hz['piv']} முறை react ஆன இடம்" if hz else "major zone-ல இல்லை")
    if daily and n >= 500:
        mo = df.index[-1].month
        rets = df["close"].resample("ME").last().pct_change().dropna()
        rm = rets[rets.index.month == mo]
        add("Seasonality Analysis", "bull" if len(rm) >= 3 and rm.mean() > 0.01 else "bear" if len(rm) >= 3 and rm.mean() < -0.01 else "neutral",
            f"இந்த மாதம் சராசரி {rm.mean() * 100:+.1f}% ({len(rm)} வருடம்)" if len(rm) else "—")
    else:
        add("Seasonality Analysis", "na", "daily 2 வருட data-ல மட்டும்")
    add("Fractal Market Analysis", dow or "neutral", f"{len(hs2)} swing highs / {len(ls2)} swing lows (fractal k=3)")

    # ---- decide ----
    tally = {"bull": sum(1 for c in ck if c["state"] == "bull"), "bear": sum(1 for c in ck if c["state"] == "bear"),
             "na": sum(1 for c in ck if c["state"] == "na")}
    out_sig = []
    for sd in ("CE", "PE"):
        S = [s for s in sig if s["side"] == sd]
        if not S:
            continue
        stop = min(s["stop"] for s in S) if sd == "CE" else max(s["stop"] for s in S)
        pl_ = plan(sd, stop)
        stars = max([s["trigger"].get("stars", 3) for s in S if isinstance(s.get("trigger"), dict)] or [3])
        tr_ok = (htf or trend) == ("UP" if sd == "CE" else "DOWN")
        tr_bad = (htf or trend) == ("DOWN" if sd == "CE" else "UP")
        pdz = ((an or {}).get("pdz") or {}).get("where")
        sc = 40 + min(16, 8 * (len(S) - 1)) + 3 * stars + (12 if tr_ok else -15 if tr_bad else 0) \
            + (6 if (pdz == "DISCOUNT" and sd == "CE") or (pdz == "PREMIUM" and sd == "PE") else -6 if pdz else 0) \
            + (6 if vx and vx >= 1.3 else 0) + (12 if pl_["rr"] >= 3 else 8 if pl_["rr"] >= 2 else 0) \
            + max(-10, min(10, (tally["bull"] - tally["bear"]) * (1 if sd == "CE" else -1)))
        if any(s["side"] != sd for s in sig):
            sc -= 20
        sc = int(max(0, min(100, sc)))
        st = ("REJECTED — T1 < 1.5R (room இல்லை)" if pl_["rr"] < 1.5 else "BUY " + sd if sc >= 75 and pl_["rr"] >= 2 else
              "WAIT FOR CONFIRMATION" if sc >= 60 else "NO TRADE — weak confluence")
        out_sig.append({"side": sd, "combos": S, "n": len(S), "score": sc, "status": st, **pl_,
                        "trend_ok": bool(tr_ok), "against_trend": bool(tr_bad), "vol_x": round(vx, 2) if vx else None, "stars": stars})
    out_sig.sort(key=lambda s: -s["score"])
    best = out_sig[0] if out_sig else None
    conflict = len(out_sig) == 2
    if conflict:
        dec = "WAIT FOR CONFIRMATION"
    elif best:
        dec = best["status"]
    else:
        dec = "NO TRADE"
    why = ("CE / PE இரண்டு பக்கமும் combination — முரண், காத்திருங்க" if conflict else
           f"{best['n']} confirmation combo · score {best['score']} · R:R {best['rr']}" if best else
           "20 combination-ல எதுவும் கடைசி 3 candle-ல நடக்கல — location + trigger + confirmation மூணும் வேணும்")
    add("Quantitative Analysis", ("bull" if best["side"] == "CE" else "bear") if best else "neutral",
        f"confluence score {best['score']}/100 · R:R {best['rr']}" if best else "score — (combo இல்லை)")
    add("Multi-Strategy Confluence Analysis", ("bull" if dec == "BUY CE" else "bear" if dec == "BUY PE" else "neutral"), f"{dec} — {why}")
    return {"sym": sym, "tf": tf, "decision": dec, "why": why, "best": best, "signals": out_sig, "conflict": conflict,
            "checklist": sorted(ck, key=lambda c: c["n"]), "tally": tally, "recent": recent,
            "markers": [m for m in marks if m["stars"] >= 3 or m["i"] >= last - 2][-40:], "atr": round(a, 2), "px": round(float(C[-1]), 2),
            "asof": str(df.index[-1])[:16], "trend": trend, "htf": htf,
            "fib": ({k: (round(v, 2) if isinstance(v, float) else v) for k, v in fib.items() if k != "gp"} | {"gp": [round(x, 2) for x in fib["gp"]]}) if fib else None}
