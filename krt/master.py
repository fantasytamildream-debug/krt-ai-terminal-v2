"""🕸 KRT SPIDER — MASTER DECISION ENGINE · DARVAS × SIMONS-STYLE QUANT (v191)

ONE decision per symbol and trading mode, shared by every chart / card / alert (changing the chart timeframe does not change it):
  Weekly + Daily  → major / primary direction           1 h (from 5-min)  → intermediate trend
  15 min          → setup confirmation                   5 min             → entry timing
Engines (all on real candles, completed bars only — nothing invented):
  • Darvas box (any timeframe): latest tight consolidation, tests, volume contraction, status FORMING … CONFIRMED BREAKOUT / FALSE BREAKOUT
  • Compression (pre-breakout watch): NR4 / NR7, inside bar, Bollinger squeeze, ATR contraction, volume dry-up — NOT a direction
  • RVOL class · relative strength vs NIFTY · regime (trend / sideways / compression / high-vol)
  • Similar-setups engine (publicly known quant idea, not anyone's proprietary model): k-nearest historical days of THIS symbol by
    standardised features (5/20-day return, RSI, distance from EMA-20 in ATR, ATR %, RVOL, BB width); non-overlapping, only days whose
    5-day outcome is fully known → win rate, avg win / loss, expected value after costs. < 15 samples = INSUFFICIENT HISTORICAL DATA.
  • Z-score (mean-reversion flag, never an entry by itself) · momentum state
Setup quality (100) uses the spec's weights; it is a ranking, NOT a win %. Hard filters (stale data, risk, liquidity, negative EV,
conflict) always override the score.
"""
import numpy as np
import pandas as pd

COST_PCT = 0.10          # round-trip cost + slippage estimate on the underlying move (%)
RVOL_CLASS = ((0.8, "Low Activity"), (1.5, "Normal Activity"), (2.0, "Elevated Activity"), (3.0, "High Activity"), (1e9, "Exceptional Activity"))
DECISIONS = ("BUY CE", "BUY PE", "WAIT FOR BREAKOUT", "WAIT FOR BREAKDOWN", "WAIT FOR RETEST", "REVERSAL WATCH", "PULLBACK WATCH",
             "WAIT — DIRECTIONAL CONFLICT", "NO TRADE", "DATA INSUFFICIENT")


def _r(x, k=2):
    try:
        return round(float(x), k)
    except Exception:
        return None


def _ema(s, n):
    return s.ewm(span=n, adjust=False).mean()


def _atr(d, n=14):
    h, l, c = d["high"], d["low"], d["close"]
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    return tr.rolling(n, min_periods=3).mean()


def _rsi(c, n=14):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def rvol_class(x):
    if x is None:
        return "INSUFFICIENT DATA"
    for lim, name in RVOL_CLASS:
        if x < lim:
            return name
    return RVOL_CLASS[-1][1]


# ─────────────── Darvas box ───────────────
def darvas(d, tf="1D", min_len=6, max_len=40, max_atr=3.2):
    """latest box: the longest window (6–40 completed bars, ending ≤ 3 bars ago or now) whose high–low range ≤ 3.2 × ATR.
    Status uses only bars after the box. Returns None when no box."""
    if d is None or len(d) < max(30, min_len + 15):
        return None
    d = d.dropna()
    a = float(_atr(d).iloc[-1] or 0)
    if not a:
        return None
    H, L, C, V = d["high"].values, d["low"].values, d["close"].values, d["volume"].values
    n = len(d)
    best = None
    for end in range(n - 1, n - 5, -1):                 # box may end at the last bar or a few bars back (then the break is after it)
        for ln in range(max_len, min_len - 1, -1):
            s = end - ln + 1
            if s < 20:
                continue
            hi, lo = H[s:end + 1].max(), L[s:end + 1].min()
            if hi - lo <= max_atr * a:
                if not best or ln > best[2] or (ln == best[2] and end > best[1]):
                    best = (s, end, ln, hi, lo)
                break
        if best and best[1] == end:
            break
    if not best:
        return None
    s, e, ln, hi, lo = best
    after = range(e + 1, n)
    vbox = float(np.mean(V[s:e + 1])) if e >= s else 0
    vpre = float(np.mean(V[max(0, s - 20):s])) if s > 0 else 0
    v20 = float(np.mean(V[max(0, n - 21):n - 1])) or 1
    tests_hi = int(sum(1 for i in range(s, e + 1) if H[i] >= hi - 0.15 * a))
    tests_lo = int(sum(1 for i in range(s, e + 1) if L[i] <= lo + 0.15 * a))
    c, rv = float(C[-1]), float(V[-1] / v20) if v20 else None
    st = "CONSOLIDATION ACTIVE" if ln >= 10 else "BOX FORMING"
    broke_up = [i for i in after if C[i] > hi]
    broke_dn = [i for i in after if C[i] < lo]
    if c > hi:
        st = "CONFIRMED BREAKOUT" if (rv or 0) >= 1.5 else "BREAKOUT ATTEMPT"
        if broke_up and broke_up[0] < n - 1 and L[-1] <= hi + 0.15 * a and c > hi:
            st = "BREAKOUT RETEST"
        if c - hi > 2.0 * a:
            st = "TREND CONTINUATION (extended)"
    elif c < lo:
        st = "CONFIRMED BREAKDOWN" if (rv or 0) >= 1.5 else "BREAKDOWN ATTEMPT"
    elif broke_up:
        st = "FALSE BREAKOUT"
    elif broke_dn:
        st = "FAILED BREAKDOWN"
    elif hi - c <= 0.3 * a:
        st = "BREAKOUT APPROACHING"
    elif c - lo <= 0.3 * a:
        st = "BREAKDOWN APPROACHING"
    return {"tf": tf, "hi": _r(hi), "lo": _r(lo), "range_pct": _r((hi - lo) / c * 100), "bars": int(ln), "tests_hi": tests_hi, "tests_lo": tests_lo,
            "start": str(d.index[s])[:16], "end": str(d.index[e])[:16], "start_i": int(s - n), "end_i": int(e - n),
            "vol_contract": bool(vpre and vbox < 0.8 * vpre), "vol_ratio_box": _r(vbox / vpre) if vpre else None,
            "status": st, "dist_hi_pct": _r((hi - c) / c * 100), "dist_lo_pct": _r((c - lo) / c * 100), "rvol": _r(rv), "atr": _r(a)}


# ─────────────── compression / pre-breakout ───────────────
def compression(d):
    if d is None or len(d) < 60:
        return None
    rg = (d["high"] - d["low"]).values
    c = d["close"]
    bbw = (c.rolling(20).std() * 4 / c.rolling(20).mean())
    a5, a20 = _atr(d, 5).iloc[-1], _atr(d, 20).iloc[-1]
    v = d["volume"]
    flags = {"NR7": bool(rg[-1] <= rg[-7:].min()), "NR4": bool(rg[-1] <= rg[-4:].min()),
             "Inside bar": bool(d["high"].iloc[-1] <= d["high"].iloc[-2] and d["low"].iloc[-1] >= d["low"].iloc[-2]),
             "BB squeeze": bool(bbw.iloc[-1] <= bbw.iloc[-120:].quantile(0.15)) if bbw.notna().sum() > 60 else False,
             "ATR contraction": bool(a20 and a5 / a20 < 0.75),
             "Volume dry-up": bool(v.iloc[-5:].mean() < 0.7 * v.iloc[-25:-5].mean()) if v.iloc[-25:-5].mean() > 0 else False}
    n = sum(flags.values())
    return {"flags": flags, "n": n, "watch": n >= 3, "text": " · ".join(k for k, x in flags.items() if x) or "இல்லை"}


# ─────────────── similar historical setups (kNN) ───────────────
def _features(d):
    c = d["close"]
    a = _atr(d, 14)
    f = pd.DataFrame({"r5": c.pct_change(5) * 100, "r20": c.pct_change(20) * 100, "rsi": _rsi(c),
                      "dema": (c - _ema(c, 20)) / a, "atrp": a / c * 100,
                      "rvol": d["volume"] / d["volume"].rolling(20).mean().shift(),
                      "bbw": c.rolling(20).std() * 4 / c.rolling(20).mean() * 100}, index=d.index)
    return f.replace([np.inf, -np.inf], np.nan)


def similar(d, side, k=40, horizon=5):
    """k nearest historical days (features standardised on the past only), spaced ≥ 5 days apart, outcome = next `horizon`-day move."""
    if d is None or len(d) < 260:
        return {"ok": False, "why": "INSUFFICIENT HISTORICAL DATA (< 1 வருடம்)"}
    f = _features(d)
    fwd = (d["close"].shift(-horizon) / d["close"] - 1) * 100
    if float(d["volume"].iloc[-60:].sum()) <= 0:             # v193: indices have no volume → drop the RVOL feature instead of failing
        f = f.drop(columns=["rvol"])
    cur = f.iloc[-1]
    if cur.isna().any():
        return {"ok": False, "why": "INSUFFICIENT HISTORICAL DATA (feature NaN)"}
    hist = f.iloc[:-(horizon + 1)].dropna()
    hist = hist[fwd.reindex(hist.index).notna()]
    if len(hist) < 120:
        return {"ok": False, "why": "INSUFFICIENT HISTORICAL DATA"}
    mu, sd = hist.mean(), hist.std().replace(0, 1)
    z = (hist - mu) / sd
    zc = (cur - mu) / sd
    dist = np.sqrt(((z - zc) ** 2).sum(axis=1)).sort_values()
    pick, last = [], []
    for ix in dist.index:
        if all(abs((ix - p).days) > 7 for p in last):
            pick.append(ix)
            last.append(ix)
        if len(pick) >= k:
            break
    if len(pick) < 15:
        return {"ok": False, "why": f"INSUFFICIENT HISTORICAL DATA ({len(pick)} samples)"}
    out = fwd.reindex(pick).astype(float)
    sg = 1 if side == "CE" else -1
    res = out * sg
    wins, losses = res[res > 0], res[res <= 0]
    p = len(wins) / len(res)
    aw = float(wins.mean()) if len(wins) else 0.0
    al = float(-losses.mean()) if len(losses) else 0.0
    ev = p * aw - (1 - p) * al - COST_PCT
    md = float(dist.reindex(pick).mean())
    sim = max(0, min(100, round(100 * np.exp(-md / 3))))
    # out-of-sample check: same neighbours restricted to the most recent 30 % of history
    cut = d.index[int(len(d) * 0.7)]
    oos = res[[ix >= cut for ix in res.index]]
    return {"ok": True, "side": side, "n": int(len(res)), "win": round(p * 100), "avg_win": _r(aw), "avg_loss": _r(al), "ev": _r(ev),
            "median": _r(float(res.median())), "best": _r(float(res.max())), "worst": _r(float(res.min())), "similarity": sim, "horizon": horizon,
            "period": f"{str(d.index[0].date())} → {str(d.index[-horizon - 1].date())}",
            "oos_n": int(len(oos)), "oos_win": round(float((oos > 0).mean()) * 100) if len(oos) else None,
            "dates": [str(ix.date()) for ix in pick[:8]], "valid": bool(len(res) >= 25),
            "label": "UNVALIDATED SETUP" if len(res) < 25 else ("NEGATIVE EV" if ev < 0 else "POSITIVE EV")}


def zscore(d, n=20):
    c = d["close"]
    m, s = c.rolling(n).mean(), c.rolling(n).std()
    z = float(((c - m) / s).iloc[-1]) if s.iloc[-1] else 0.0
    return {"z": _r(z), "state": "Potential Overextension" if z > 2 else "Potential Oversold Deviation" if z < -2 else "Normal"}


def regime(d):
    c = d["close"]
    a = _atr(d, 14)
    up, dn = d["high"].diff(), -d["low"].diff()
    pdm = up.where((up > dn) & (up > 0), 0.0)
    ndm = dn.where((dn > up) & (dn > 0), 0.0)
    tr = a * 14
    pdi = 100 * pdm.rolling(14).sum() / tr.replace(0, np.nan)
    ndi = 100 * ndm.rolling(14).sum() / tr.replace(0, np.nan)
    adx = float(((pdi - ndi).abs() / (pdi + ndi).replace(0, np.nan) * 100).rolling(14).mean().iloc[-1] or 0)
    e20, e50 = _ema(c, 20).iloc[-1], _ema(c, 50).iloc[-1]
    atrp = float(a.iloc[-1] / c.iloc[-1] * 100)
    atrp_med = float((a / c * 100).iloc[-250:].median())
    bbw = c.rolling(20).std() * 4 / c.rolling(20).mean()
    if atrp > 1.6 * atrp_med:
        name = "High Volatility Expansion"
    elif bbw.notna().sum() > 60 and bbw.iloc[-1] <= bbw.iloc[-120:].quantile(0.15):
        name = "Low Volatility Compression"
    elif adx >= 25 and c.iloc[-1] > e20 > e50:
        name = "Strong Bullish Trend"
    elif adx >= 25 and c.iloc[-1] < e20 < e50:
        name = "Strong Bearish Trend"
    elif c.iloc[-1] > e50 and e20 > e50:
        name = "Normal Uptrend"
    elif c.iloc[-1] < e50 and e20 < e50:
        name = "Normal Downtrend"
    elif adx < 20:
        name = "Sideways Market"
    else:
        name = "Uncertain Market"
    strat = ("Darvas breakout · momentum · relative strength" if "Trend" in name or "trend" in name else
             "Mean reversion · range reversal · liquidity sweep" if name == "Sideways Market" else
             "Pre-breakout watch — direction தெரியாது" if "Compression" in name else
             "Risk குறை · volatility stops · skip if risk > limit" if "High Volatility" in name else "WAIT / NO TRADE")
    return {"name": name, "adx": _r(adx, 1), "atr_pct": _r(atrp), "strategy": strat}


def rel_strength(d, nd):
    if nd is None or len(nd) < 25:
        return None
    j = d["close"].pct_change(20).iloc[-1] * 100
    k = nd["close"].reindex(d.index).ffill().pct_change(20).iloc[-1] * 100
    j5 = d["close"].pct_change(5).iloc[-1] * 100
    k5 = nd["close"].reindex(d.index).ffill().pct_change(5).iloc[-1] * 100
    rs20, rs5 = float(j - k), float(j5 - k5)
    lab = ("Relative Strength Leader" if rs20 > 3 and rs5 > 0 else "Relative Weakness Leader" if rs20 < -3 and rs5 < 0 else
           "Momentum Acceleration" if rs5 > 2 and rs20 <= 3 else "Momentum Deceleration" if rs5 < -2 and rs20 >= -3 else "In line with NIFTY")
    return {"rs20": _r(rs20), "rs5": _r(rs5), "label": lab}


def _intra_side(m, now_px):
    """5-min / 15-min / 1-h state from a frame: (side, strength) using close vs EMA 21, EMA 9 vs 21, 12-bar break."""
    if m is None or len(m) < 25:
        return None
    c = m["close"]
    e9, e21 = _ema(c, 9).iloc[-1], _ema(c, 21).iloc[-1]
    l = float(now_px or c.iloc[-1])
    hh, ll = float(m["high"].iloc[-13:-1].max()), float(m["low"].iloc[-13:-1].min())
    if l > e21 and e9 > e21:
        return ("CE", 2 if l > hh else 1, hh, ll)
    if l < e21 and e9 < e21:
        return ("PE", 2 if l < ll else 1, hh, ll)
    return (None, 0, hh, ll)


def decide(card, df5=None, nd=None, live=False, data_age_s=None):
    """ONE master decision for INTRADAY and one for HOLDING / SWING from the same snapshot. Returns every reason shown to the trader."""
    D = card.get("_daily")
    vf = lambda x: x if x is None or "volume" in x.columns else x.assign(volume=0.0)   # v197: index spot candles can come without a volume column
    D, df5, nd = vf(D), vf(df5), vf(nd)
    if D is None or len(D) < 120:
        return {"intraday": {"decision": "DATA INSUFFICIENT"}, "swing": {"decision": "DATA INSUFFICIENT"}, "data": "DATA ERROR"}
    px = float(card.get("px") or D["close"].iloc[-1])
    w = D["close"].resample("W-FRI").last().dropna()
    wk = "CE" if len(w) > 21 and w.iloc[-1] > _ema(w, 10).iloc[-1] > _ema(w, 21).iloc[-1] else "PE" if len(w) > 21 and w.iloc[-1] < _ema(w, 10).iloc[-1] < _ema(w, 21).iloc[-1] else None
    dl = "CE" if D["close"].iloc[-1] > _ema(D["close"], 20).iloc[-1] > _ema(D["close"], 50).iloc[-1] else "PE" if D["close"].iloc[-1] < _ema(D["close"], 20).iloc[-1] < _ema(D["close"], 50).iloc[-1] else None
    m5 = df5
    m15 = h1 = None
    if m5 is not None and len(m5) >= 60:
        agg = {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}
        m15 = m5.resample("15min", offset="15min").agg(agg).dropna()
        h1 = m5.resample("60min", offset="15min").agg(agg).dropna()
    s5, s15, s1h = _intra_side(m5, px), _intra_side(m15, px), _intra_side(h1, px)
    tfmap = {"Weekly": wk, "Daily": dl, "1 Hour": s1h[0] if s1h else None, "15 Min": s15[0] if s15 else None, "5 Min": s5[0] if s5 else None}
    reg = regime(D)
    box_d = darvas(D, "1D")
    box_15 = darvas(m15, "15m") if m15 is not None else None
    comp = compression(D)
    rs = rel_strength(D, nd)
    zs = zscore(D)
    intra = card.get("intra") or {}
    data = "LIVE" if live and (data_age_s is None or data_age_s < 120) else ("STALE" if live else "MARKET CLOSED")
    bullN = sum(1 for v in tfmap.values() if v == "CE")
    bearN = sum(1 for v in tfmap.values() if v == "PE")
    # ── INTRADAY ──
    reasons, conflict, need = [], [], []
    side = intra.get("side") if intra else (s15[0] if s15 else None)
    if not s15 or not s5:
        di = "DATA INSUFFICIENT" if m5 is None else "NO TRADE"
        reasons.append("5-min / 15-min candles இல்லை")
    else:
        st15, st5 = s15[1] if s15[0] == side else 0, s5[1] if s5[0] == side else 0
        hi_opp = (wk and dl and wk == dl and side and wk != side)
        strong_day = abs(intra.get("pct") or 0) >= (0.6 if card.get("symbol") in ("NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX") else 1.2)
        ext = intra.get("atr15") and intra.get("entry") and abs(px - (intra.get("hh") if side == "CE" else intra.get("ll") or px)) > 1.5 * intra["atr15"]
        if side and intra.get("now") and s15[0] == side and s5[0] == side:
            if hi_opp and not strong_day:
                di = "WAIT — DIRECTIONAL CONFLICT"
                conflict.append(f"Weekly + Daily = {wk}, இன்று 15m / 5m = {side}")
            elif ext:
                di = "WAIT FOR RETEST"
                reasons.append("Price entry zone-ஐ தாண்டி ஓடிடுச்சு (> 1.5 ATR) — chase வேண்டாம், retest வரட்டும்")
            else:
                di = f"BUY {side}"
                reasons.append(f"15m + 5m = {side}" + (f" · இன்று {intra.get('pct'):+.2f}%" if intra.get("pct") is not None else ""))
                if hi_opp:
                    reasons.append(f"⚠ counter-trend: Weekly + Daily {wk} — half confidence, சீக்கிரம் book")
        elif side and s15[0] == side:
            di = "WAIT FOR BREAKOUT" if side == "CE" else "WAIT FOR BREAKDOWN"
            need.append(f"5-min candle close {'மேல' if side == 'CE' else 'கீழ'} ₹{(s5[2] if side == 'CE' else s5[3]):,.2f}" if s5 else "5-min confirm")
        elif s15[0] and s5[0] and s15[0] != s5[0]:
            di = "PULLBACK WATCH"
            reasons.append(f"15m {s15[0]} · 5m {s5[0]} — pullback; 5m மறுபடி {s15[0]} ஆனா entry")
        else:
            di = "NO TRADE"
            reasons.append("15m-ல தெளிவான trend இல்லை (range)")
    # ── SWING / HOLDING ──
    plan = card.get("plan") or {}
    sw_reasons, sw_need = [], []
    if card.get("decision") in ("CE", "PE") and (wk in (None, card["decision"])) and (dl in (None, card["decision"])):
        ds = f"BUY {card['decision']}"
        sw_reasons += card.get("why") or []
    elif wk and dl and wk != dl:
        ds = "WAIT — DIRECTIONAL CONFLICT"
        sw_reasons.append(f"Weekly {wk} · Daily {dl}")
    elif plan.get("side"):
        ds = "WAIT FOR BREAKOUT" if plan["side"] == "CE" else "WAIT FOR BREAKDOWN"
        sw_need.append(plan.get("trigger") or "daily close confirm")
    else:
        ds = "NO TRADE"
    if box_d and box_d["status"] in ("BREAKOUT APPROACHING", "BREAKDOWN APPROACHING") and ds.startswith("WAIT"):
        sw_need.append(f"Darvas box ₹{box_d['lo']:,.2f}–{box_d['hi']:,.2f} ({box_d['bars']} நாள்) {box_d['status'].lower()}")
    # ── evidence ──
    sim_side = (di[4:6] if di.startswith("BUY") else side) or plan.get("side") or "CE"
    sim = similar(D, sim_side)
    # ── quality score (spec weights) ──
    qs = {}
    qs["Multi-timeframe alignment"] = (15 * max(bullN, bearN) // 5, 15)
    stc = (card.get("structure") or {}).get("trend")
    qs["Market structure"] = (15 if (stc == "UPTREND" and sim_side == "CE") or (stc == "DOWNTREND" and sim_side == "PE") else 7 if stc == "SIDEWAYS" else 0, 15)
    pa = (10 if di.startswith("BUY") else 5 if di.startswith("WAIT FOR") else 0)
    qs["Price action confirmation"] = (pa, 10)
    sme = (card.get("structure") or {}).get("events") or []
    qs["Liquidity + SMC"] = (min(10, 4 * sum(1 for e in sme if ("↑" in e) == (sim_side == "CE"))), 10)
    rv = (box_15 or {}).get("rvol") or (card.get("indicators") or {}).get("rel_vol") or 0
    qs["Volume confirmation"] = (15 if rv >= 2 else 10 if rv >= 1.5 else 5 if rv >= 1 else 0, 15)
    qs["Historical setup quality"] = ((10 if sim.get("ev", -1) > 0.3 and sim.get("valid") else 5 if sim.get("ev", -1) > 0 else 0) if sim.get("ok") else 0, 10)
    o = ((intra.get("options") or {}).get(sim_side) or {}).get("sel") or {}
    qs["Option chain / liquidity"] = (10 if o.get("ltp") and (o.get("spread") or 0) <= 3 else 5 if o.get("ltp") else 0, 10)
    rr = (plan or {}).get("rr_t2") or 0
    qs["Risk–reward"] = (10 if rr >= 2.5 else 7 if rr >= 2 else 3 if rr >= 1.5 else 0, 10)
    qs["Regime + news risk"] = (5 if ("Trend" in reg["name"] and di.startswith("BUY")) else 3 if reg["name"] != "Uncertain Market" else 0, 5)
    score = int(sum(v[0] for v in qs.values()))
    cls = "EXCELLENT" if score >= 88 else "STRONG" if score >= 76 else "MODERATE" if score >= 64 else "WEAK" if score >= 50 else "REJECTED"   # v194 simple classes
    hard = []
    if data in ("STALE", "DATA ERROR"):
        hard.append(f"data {data}")
    if sim.get("ok") and sim.get("valid") and sim.get("ev", 0) < 0:
        hard.append(f"historical EV {sim['ev']}% (negative)")
    if o and (o.get("risk") or 0) > 2500:
        hard.append(f"1-lot risk ₹{o.get('risk'):,} > ₹2,500")
    if conflict:
        hard.append("directional conflict")
    if di.startswith("BUY") and hard:
        reasons.append("⛔ hard filter: " + " · ".join(hard))
        di = ("NO TRADE" if "negative" in " ".join(hard) or "risk" in " ".join(hard) else
              "WAIT FOR CONFIRMATION" if "data" in " ".join(hard) or "conflict" in " ".join(hard) else di)   # v194: DATA STALE / conflict never shows BUY
    if hard and cls != "REJECTED" and ("negative" in " ".join(hard) or "data" in " ".join(hard)):
        cls = "REJECTED"
    best = max(qs.items(), key=lambda kv: kv[1][0] / max(kv[1][1], 1))[0]
    worst = min(qs.items(), key=lambda kv: kv[1][0] / max(kv[1][1], 1))[0]
    simple = (f"{cls.title()} — பலம்: {best}; பலவீனம்: {worst}" + (f"; ⛔ {hard[0]}" if hard else ""))
    why_not = ("PE பக்கம் reject: " if sim_side == "CE" else "CE பக்கம் reject: ") + ", ".join(
        f"{k} {v}" for k, v in tfmap.items() if v == sim_side) + " ஒரே பக்கம்" if max(bullN, bearN) else "எந்த பக்கமும் தெளிவு இல்லை"
    inv = intra.get("stop") if di.startswith("BUY") else (plan.get("invalid"))
    tam = master_tamil(card.get("symbol"), di, ds, reasons, need, conflict, sim, box_d, comp, rs, intra, plan)
    return {"intraday": {"decision": di, "side": sim_side if di.startswith(("BUY", "WAIT FOR")) else None, "reasons": reasons, "need": need,
                         "conflict": conflict, "invalid": inv, "entry": intra.get("entry"), "stop": intra.get("stop"), "targets": intra.get("targets")},
            "swing": {"decision": ds, "reasons": sw_reasons, "need": sw_need, "invalid": plan.get("invalid"), "entry": plan.get("entry"),
                      "stop": plan.get("stop"), "targets": plan.get("t5") or plan.get("targets")},
            "tf": tfmap, "regime": reg, "darvas": {"daily": box_d, "m15": box_15}, "compression": comp, "rs": rs, "z": zs, "similar": sim,
            "quality": {"score": score, "class": cls, "parts": {k: list(v) for k, v in qs.items()}, "hard": hard, "simple": simple,
                        "note": "Setup quality = ranking, win % இல்லை. Hard filters score-ஐ override பண்ணும்."},
            "rvol": {"x": _r(rv), "class": rvol_class(rv if rv else None)}, "why_not": why_not, "data": data, "tamil": tam}


def master_tamil(sym, di, ds, reasons, need, conflict, sim, box, comp, rs, intra, plan):
    L = []
    if di.startswith("BUY"):
        L.append(f"Manan, {sym} — {di} (intraday). " + " · ".join(reasons))
    elif "CONFLICT" in di:
        L.append(f"Manan, {sym} — WAIT: பெரிய timeframe ஒரு பக்கம், இன்னைக்கு வேற பக்கம் ({'; '.join(conflict)}). Confirm ஆகும் வரை entry வேண்டாம்.")
    elif di.startswith("WAIT FOR RETEST"):
        L.append(f"Manan, {sym} — price ஏற்கனவே ஓடிடுச்சு. Chase பண்ண வேண்டாம், retest வரட்டும்.")
    elif di.startswith("WAIT FOR"):
        L.append(f"Manan, {sym} — {di}: {'; '.join(need)} ஆனதும் தான் entry.")
    elif di == "PULLBACK WATCH":
        L.append(f"Manan, {sym} — pullback நடக்குது. {' '.join(reasons)}")
    elif di == "DATA INSUFFICIENT":
        L.append(f"Manan, {sym} — 5-min / 15-min data இப்போ இல்லை (market மூடியிருக்கு / data வரல) — intraday முடிவு இல்லை.")
    elif any("hard filter" in x for x in reasons):
        L.append(f"Manan, {sym} — NO TRADE: " + " · ".join(reasons) + ". Setup மாதிரி தெரிஞ்சாலும் இந்த காரணத்தால skip.")
    else:
        L.append(f"Manan, {sym} — இப்போ நல்ல setup இல்லை. Capital protect பண்ணுங்க, wait பண்ணலாம்.")
    if sim.get("ok"):
        L.append(f"📊 இதே மாதிரி {sim['n']} historical நாட்கள் ({sim['horizon']} நாள் கழிச்சு): {sim['win']}% சாதகம், சராசரி +{sim['avg_win']}% / −{sim['avg_loss']}%, "
                 f"EV {sim['ev']:+}% (cost சேர்த்து) — {sim['label']}.")
    else:
        L.append(f"📊 {sim.get('why')}")
    if box:
        L.append(f"🟣 JARVIS box (daily) ₹{box['lo']:,.2f}–{box['hi']:,.2f}, {box['bars']} நாள், மேல {box['tests_hi']} test — {box['status']}.")
    if comp and comp["watch"]:
        L.append(f"🧲 Pre-breakout watch: {comp['text']} — பெரிய move வரலாம், ஆனா direction இன்னும் தெரியாது.")
    if rs:
        L.append(f"💪 NIFTY-ஐ விட 20 நாள் {rs['rs20']:+}% — {rs['label']}.")
    L.append(f"🧭 Swing / holding: {ds}.")
    return L
