"""📦 v169 — HOLDING ENGINE (1–4 weeks, NSE F&O stock options, CE & PE)

Built from the user's two specs:
  • KRT MASTER HOLDING STRATEGY V1.0 (bullish CE): weekly trend · daily EMA alignment · momentum · early-entry setups
    A (breakout + retest) / B (EMA pullback) / C (smart-money reversal) · over-extension protection · 100-pt score.
  • KRT WORLD-CLASS F&O HOLDING ENGINE V3.0: Minervini + VCP · EMA pullback + RS (CE/PE) · Darvas box (CE/PE) ·
    Bollinger squeeze (CE/PE) · Weinstein stage 2 / 4 · Donchian 20 + ATR (CE/PE) · momentum ignition (CE/PE).

Honest limits (shown on the page):
  • only DAILY candles (~1.5 years) are used — no historical option premiums, IV, Greeks, futures OI or earnings data;
  • backtest = underlying price in R multiples (entry next day's open · SL structure/ATR · T1 1R → SL to cost · exit T2 2R /
    SL / 20 trading days) with 0.1R costs, split into two halves (walk-forward). It is NOT an option-premium backtest.
  • the 100-pt score is setup QUALITY, not a win probability. Win % shown only from the backtest / tracked calls.
Everything is vectorised: one pass of indicators per stock gives today's scan AND the whole backtest.
"""
import numpy as np
import pandas as pd

ENGINES = {
    "m1": ("KRT Master Holding V1.0", "CE", "1–4 weeks"),
    "mv": ("Minervini Trend Template + VCP", "CE", "5–20 days"),
    "pb": ("EMA Pullback + Relative Strength", "BOTH", "5–15 days"),
    "dv": ("Darvas Box Breakout", "BOTH", "5–15 days"),
    "sq": ("Bollinger Squeeze Breakout", "BOTH", "3–10 days"),
    "wn": ("Weinstein Stage 2 / Stage 4", "BOTH", "10–20 days"),
    "dc": ("Donchian 20 Breakout + ATR", "BOTH", "5–20 days"),
    "mi": ("Momentum Ignition", "BOTH", "3–10 days"),
}
NOT_POSSIBLE = [
    ("V3 #03 Wyckoff + Smart Money (multi-week)", "partly inside V1.0 setup C (sweep → CHOCH/BOS); full Wyckoff phases need volume-by-price history"),
    ("V3 #07 CAN SLIM", "needs quarterly / annual earnings and institutional holdings — no such data feed"),
    ("V3 #09 Anchored VWAP", "needs a chosen anchor event (results day, major swing) — not automated yet"),
    ("V3 #11 Futures OI intelligence", "only TODAY's futures OI is available, not history — shown as live context, never backtested"),
    ("IV / Greeks / bid-ask filters", "checked live on the chosen option where Angel gives a quote; cannot be backtested"),
]
CFG = {"elite": 90, "high": 85, "watch": 75, "risk": 2500, "max_hold": 20, "cost_r": 0.10, "min_trades": 30, "cap": 3,
       "min_days_exp": 20}


def _ema(s, n):
    return s.ewm(span=n, adjust=False).mean()


def _rsi(c, n=14):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def _atr(d, n=14):
    pc = d["close"].shift()
    tr = pd.concat([d["high"] - d["low"], (d["high"] - pc).abs(), (d["low"] - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


def _adx(d, n=14):
    up, dn = d["high"].diff(), -d["low"].diff()
    pdm = ((up > dn) & (up > 0)) * up
    ndm = ((dn > up) & (dn > 0)) * dn
    a = _atr(d, n).replace(0, np.nan)
    pdi = 100 * pdm.ewm(alpha=1 / n, adjust=False).mean() / a
    ndi = 100 * ndm.ewm(alpha=1 / n, adjust=False).mean() / a
    dx = 100 * (pdi - ndi).abs() / (pdi + ndi).replace(0, np.nan)
    return dx.ewm(alpha=1 / n, adjust=False).mean(), pdi, ndi


def features(d, nifty=None):
    """daily OHLCV (DatetimeIndex) → feature frame. Weekly values use the PREVIOUS completed week only (no look-ahead)."""
    d = d.sort_index()
    d = d[~d.index.duplicated(keep="last")]
    F = pd.DataFrame(index=d.index)
    o, h, l, c, v = (d[k].astype(float) for k in ("open", "high", "low", "close", "volume"))
    F["o"], F["h"], F["l"], F["c"], F["v"] = o, h, l, c, v
    for n in (9, 21, 50, 200):
        F[f"e{n}"] = _ema(c, n)
    for n in (20, 50, 150, 200):
        F[f"s{n}"] = c.rolling(n, min_periods=int(n * 0.8)).mean()
    F["rsi"] = _rsi(c)
    F["atr"] = _atr(d)
    F["atr10"], F["atr50"] = _atr(d, 10), _atr(d, 50)
    F["adx"], F["pdi"], F["ndi"] = _adx(d)
    m = _ema(c, 12) - _ema(c, 26)
    F["hist"] = m - _ema(m, 9)
    F["vs20"] = v.rolling(20).mean()
    F["rvol"] = v / F["vs20"].shift(1)
    F["hh10"], F["ll10"] = h.rolling(10).max().shift(1), l.rolling(10).min().shift(1)
    F["hh20"], F["ll20"] = h.rolling(20).max().shift(1), l.rolling(20).min().shift(1)
    F["hi52"], F["lo52"] = h.rolling(250, min_periods=120).max(), l.rolling(250, min_periods=120).min()
    bbm, bbs = c.rolling(20).mean(), c.rolling(20).std()
    F["bbu"], F["bbl"] = bbm + 2 * bbs, bbm - 2 * bbs
    kcm = _ema(c, 20)
    F["kcu"], F["kcl"] = kcm + 1.5 * F["atr"], kcm - 1.5 * F["atr"]
    F["bw"] = (F["bbu"] - F["bbl"]) / bbm
    F["ret20"] = c.pct_change(20)
    F["ret60"] = c.pct_change(60)
    if nifty is not None and len(nifty):
        nc = nifty["close"].astype(float).reindex(F.index).ffill()
        F["nret20"], F["nret60"] = nc.pct_change(20), nc.pct_change(60)
        F["n_up"] = nc > _ema(nc, 50)
    else:
        F["nret20"], F["nret60"], F["n_up"] = 0.0, 0.0, True
    F["rs"] = F["ret20"] - F["nret20"]
    F["rs60"] = F["ret60"] - F["nret60"]
    # weekly (completed weeks, shifted one week → only what was known at that day)
    wk = d.resample("W-FRI").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()
    W = pd.DataFrame(index=wk.index)
    W["wc"] = wk["close"]
    W["ws20"], W["we20"], W["we50"] = wk["close"].rolling(20, min_periods=15).mean(), _ema(wk["close"], 20), _ema(wk["close"], 50)
    W["ws30"] = wk["close"].rolling(30, min_periods=24).mean()
    W["ws30_up"] = W["ws30"] > W["ws30"].shift(4)
    W["ws30_flat"] = (W["ws30"] / W["ws30"].shift(8) - 1).abs() < 0.04
    W["wrsi"] = _rsi(wk["close"])
    W["wc2"] = wk["close"].shift(2)
    W["wv"], W["wvs20"] = wk["volume"], wk["volume"].rolling(20, min_periods=12).mean()
    W["wgain"] = wk["close"].pct_change()
    # weekly rows sit on Fridays: Mon–Thu take the PREVIOUS Friday (last completed week); a Friday's own row is only used at its close
    F = F.join(W.reindex(F.index, method="ffill"))
    return F


def _plan(F, side):
    """structure / ATR stop: CE → max(close − 2·ATR, 10-day low) but at least 1 ATR away · PE mirror."""
    c, a = F["c"], F["atr"]
    if side == "CE":
        sl = pd.concat([c - 2 * a, F["l"].rolling(10).min()], axis=1).max(axis=1)
        sl = pd.concat([sl, c - 2.5 * a], axis=1).max(axis=1)
        sl = pd.concat([sl, c - a], axis=1).min(axis=1)
    else:
        sl = pd.concat([c + 2 * a, F["h"].rolling(10).max()], axis=1).min(axis=1)
        sl = pd.concat([sl, c + 2.5 * a], axis=1).min(axis=1)
        sl = pd.concat([sl, c + a], axis=1).max(axis=1)
    return sl


def signals(F):
    """→ {(engine, side): (bool Series, score Series 0–100, setup-label Series)}."""
    out = {}
    c, o, h, l = F["c"], F["o"], F["h"], F["l"]
    rng = (h - l).replace(0, np.nan)
    bull_candle = (c > o) & ((c - l) / rng >= 0.7) & ((c - o) / rng >= 0.5)
    bear_candle = (c < o) & ((h - c) / rng >= 0.7) & ((o - c) / rng >= 0.5)
    lw = pd.concat([o, c], axis=1).min(axis=1) - l
    uw = h - pd.concat([o, c], axis=1).max(axis=1)
    body = (c - o).abs()

    # ── V1.0 KRT Master Holding (CE) ──
    w = [(F["wc"] > F["ws20"]), (F["wc"] > F["we20"]), (F["we20"] > F["we50"]), (F["wrsi"] > 55) & (F["wrsi"] < 70),
         (F["wc"] > F["wc2"]), (F["wv"] > 1.2 * F["wvs20"])]
    dly = [(c > F["e200"]), (c > F["e21"]), (F["e9"] > F["e21"]), (F["e21"] > F["e50"]), (F["e50"] > F["e50"].shift(1))]
    mom = [(F["rsi"] > 55) & (F["rsi"] < 68), (F["adx"] > 25), (F["pdi"] > F["ndi"]), (F["hist"] > 0), (F["rvol"] > 1.5)]
    brk = (c > F["hh10"])
    setA = (brk & bull_candle & (F["rvol"] > 1.3)) | ((brk.shift(1).fillna(False) | brk.shift(2).fillna(False)) & (l <= F["hh10"].shift(1) * 1.01) & (c > F["hh10"].shift(1)) & (c > o))
    near = ((l <= F["e9"] * 1.01) | (l <= F["e21"] * 1.01)) & (c > F["e21"])
    setB = near & (c > o) & (lw >= body) & (l > F["l"].rolling(10).min().shift(3)) & (F["rsi"] > F["rsi"].shift(1))
    swept = (l < F["ll20"]).rolling(10).max().fillna(0).astype(bool)
    setC = swept & (c > F["h"].rolling(5).max().shift(1)) & (F["rvol"] > 1.2) & (c > o)
    over = (c > F["e21"] * 1.05) | (F["wgain"] > 0.08) | ((o / c.shift(1) - 1) > 0.03) | (F["rsi"] > 70)
    res_room = (F["hi52"] - c) / F["atr"]
    near_res = (res_room > 0) & (res_room < 1.0) & ~brk
    sw = sum(x.fillna(False).astype(int) for x in w) / 6
    sd = sum(x.fillna(False).astype(int) for x in dly) / 5
    sm = sum(x.fillna(False).astype(int) for x in mom) / 5
    vol = ((F["wv"] > 1.2 * F["wvs20"]).fillna(False).astype(int) + (F["rvol"] > 1.5).fillna(False).astype(int)) / 2
    setup = (setA | setB | setC).fillna(False)
    pa = setup.astype(int) * (0.75 + 0.25 * (bull_candle | setB).fillna(False).astype(int))
    mkt = (F["n_up"].fillna(False).astype(int) + (F["rs"] > 0).fillna(False).astype(int)) / 2
    score1 = (15 * sw + 15 * sd + 10 * sm + 15 * vol + 20 * pa + 10 * mkt + 10 * (~over & ~near_res).astype(int)) / 0.95  # option chain (5) not available
    lab1 = pd.Series(np.where(setA, "A breakout", np.where(setB, "B EMA pullback", np.where(setC, "C smart-money reversal", ""))), index=F.index)
    sig1 = setup & ~over & ~near_res & (sd >= 0.8) & (sw >= 0.5) & (c > F["e200"])
    out[("m1", "CE")] = (sig1, score1.clip(0, 100), lab1)

    # ── V3 engines — each scored on its own checklist (share of conditions met → 100) ──
    def pack(conds, core, label):
        sc = 100 * sum(x.fillna(False).astype(int) for x in conds) / len(conds)
        return (core.fillna(False) & (sc >= 70), sc, pd.Series(label, index=F.index))

    # Minervini + VCP (CE)
    contr = (F["atr10"] < F["atr50"] * 0.85)
    r1 = (h.rolling(20).max() - l.rolling(20).min()) / c
    r2 = (h.shift(20).rolling(20).max() - l.shift(20).rolling(20).min()) / c
    r3 = (h.shift(40).rolling(20).max() - l.shift(40).rolling(20).min()) / c
    vcp = (r1 < r2) & (r2 < r3 * 1.05)
    dry = F["v"].rolling(10).mean().shift(1) < F["v"].rolling(50).mean().shift(1) * 0.85
    pivot = c > h.rolling(15).max().shift(1)
    mv = [(c > F["s50"]) & (F["s50"] > F["s150"]) & (F["s150"] > F["s200"]), F["s200"] > F["s200"].shift(20), c >= F["hi52"] * 0.75,
          c >= F["lo52"] * 1.3, F["rs60"] > 0, vcp, contr, dry, pivot, F["rvol"] > 1.5]
    out[("mv", "CE")] = pack(mv, pivot & (c > F["s50"]) & (F["s50"] > F["s200"]) & (F["rvol"] > 1.3), "pivot breakout from a tightening base")
    # EMA pullback + RS (CE / PE)
    pb_c = [F["we20"] > F["we50"], (F["e9"] > F["e21"]) & (F["e21"] > F["e50"]), c > F["e200"], F["adx"] > 25, (F["rsi"] > 50) & (F["rsi"] < 68),
            (l <= F["e9"] * 1.01) | (l <= F["e21"] * 1.01), F["v"] < F["vs20"], (c > o) & (lw >= body * 0.8), l > l.rolling(10).min().shift(3), F["rs"] > 0]
    out[("pb", "CE")] = pack(pb_c, ((l <= F["e21"] * 1.01) | (l <= F["e9"] * 1.01)) & (c > F["e21"]) & (c > o) & (F["e21"] > F["e50"]), "pullback to 9/21 EMA held")
    pb_p = [F["we20"] < F["we50"], (F["e9"] < F["e21"]) & (F["e21"] < F["e50"]), c < F["e200"], F["adx"] > 25, (F["rsi"] > 32) & (F["rsi"] < 50),
            (h >= F["e9"] * 0.99) | (h >= F["e21"] * 0.99), F["v"] < F["vs20"], (c < o) & (uw >= body * 0.8), h < h.rolling(10).max().shift(3), F["rs"] < 0]
    out[("pb", "PE")] = pack(pb_p, ((h >= F["e21"] * 0.99) | (h >= F["e9"] * 0.99)) & (c < F["e21"]) & (c < o) & (F["e21"] < F["e50"]), "pullback to 9/21 EMA rejected")
    # Darvas box (CE / PE)
    bh, bl = h.rolling(15).max().shift(1), l.rolling(15).min().shift(1)
    tight = (bh - bl) / c < 0.12
    tests_top = (h.rolling(15).apply(lambda x: (x >= x.max() * 0.99).sum(), raw=True).shift(1) >= 2)
    tests_bot = (l.rolling(15).apply(lambda x: (x <= x.min() * 1.01).sum(), raw=True).shift(1) >= 2)
    up_before = c.shift(15) > c.shift(55) * 1.10
    dn_before = c.shift(15) < c.shift(55) * 0.90
    vin = F["v"].rolling(15).mean().shift(1) < F["vs20"].shift(16)
    out[("dv", "CE")] = pack([up_before, tight, tests_top, vin, c > bh, F["rvol"] > 1.5, F["rs"] > 0], (c > bh) & tight & up_before, "closed above the Darvas box")
    out[("dv", "PE")] = pack([dn_before, tight, tests_bot, c < bl, F["rvol"] > 1.5, F["rs"] < 0], (c < bl) & tight & dn_before, "closed below the Darvas box")
    # Bollinger squeeze (CE / PE)
    sq = ((F["bbu"] < F["kcu"]) & (F["bbl"] > F["kcl"])).rolling(5).min().shift(1).fillna(0).astype(bool)
    lowbw = F["bw"] <= F["bw"].rolling(120, min_periods=60).quantile(0.2).shift(1)
    out[("sq", "CE")] = pack([sq, lowbw.shift(1), contr, c > F["bbu"], F["rvol"] > 1.5, F["adx"] > F["adx"].shift(3)], sq & (c > F["bbu"]), "squeeze fired up")
    out[("sq", "PE")] = pack([sq, lowbw.shift(1), contr, c < F["bbl"], F["rvol"] > 1.5, F["adx"] > F["adx"].shift(3)], sq & (c < F["bbl"]), "squeeze fired down")
    # Weinstein (weekly 30-SMA, CE stage 2 / PE stage 4) — fresh cross of the completed weekly close
    cross_up = (F["wc"] > F["ws30"]) & (F["wc"].shift(5) <= F["ws30"].shift(5))
    cross_dn = (F["wc"] < F["ws30"]) & (F["wc"].shift(5) >= F["ws30"].shift(5))
    out[("wn", "CE")] = pack([cross_up, F["ws30_up"] | F["ws30_flat"], F["wv"] > 1.5 * F["wvs20"], F["rs60"] > 0, c > F["hh10"]], cross_up & (c > F["hh10"]), "stage-2 breakout (weekly 30-SMA)")
    out[("wn", "PE")] = pack([cross_dn, ~F["ws30_up"].fillna(True) | F["ws30_flat"], F["wv"] > 1.5 * F["wvs20"], F["rs60"] < 0, c < F["ll10"]], cross_dn & (c < F["ll10"]), "stage-4 breakdown (weekly 30-SMA)")
    # Donchian 20 (CE / PE)
    out[("dc", "CE")] = pack([c > F["hh20"], c > F["e50"], F["rs"] > 0, F["adx"] > 25, F["rvol"] > 1.3], (c > F["hh20"]) & (c > F["e50"]) & (F["adx"] > 20), "20-day high breakout")
    out[("dc", "PE")] = pack([c < F["ll20"], c < F["e50"], F["rs"] < 0, F["adx"] > 25, F["rvol"] > 1.3], (c < F["ll20"]) & (c < F["e50"]) & (F["adx"] > 20), "20-day low breakdown")
    # Momentum ignition (CE / PE)
    comp = ((F["e9"] - F["e21"]).abs() / c < 0.006).rolling(5).sum().shift(1) >= 4
    adx_up = (F["adx"] > F["adx"].shift(3)) & (F["adx"].shift(3) < 22)
    hist_up = F["hist"].abs() > F["hist"].abs().shift(1)
    out[("mi", "CE")] = pack([comp, contr, adx_up, hist_up & (F["hist"] > 0), F["rvol"] > 2, bull_candle], comp & bull_candle & (F["rvol"] > 1.8), "ignition up from a tight coil")
    out[("mi", "PE")] = pack([comp, contr, adx_up, hist_up & (F["hist"] < 0), F["rvol"] > 2, bear_candle], comp & bear_candle & (F["rvol"] > 1.8), "ignition down from a tight coil")
    return out


def backtest_symbol(F, sig):
    """walk every signal day: entry next open, SL structure/ATR, T1 1R → SL to cost, exit T2 2R / SL / 20 days. → list of R."""
    res = {}
    n = len(F)
    hh, ll, op, cl = F["h"].values, F["l"].values, F["o"].values, F["c"].values
    for key, (ok, sc, _) in sig.items():
        side = key[1]
        slS = _plan(F, side).values
        okv = ok.values
        T = []
        i = 210
        while i < n - 2:
            if not okv[i]:
                i += 1
                continue
            e = op[i + 1]
            risk = (e - slS[i]) if side == "CE" else (slS[i] - e)
            if not np.isfinite(risk) or risk <= 0:
                i += 1
                continue
            sl, t1, t2, be = slS[i], (e + risk if side == "CE" else e - risk), (e + 2 * risk if side == "CE" else e - 2 * risk), False
            r, j = None, i + 1
            for j in range(i + 1, min(n, i + 1 + CFG["max_hold"])):
                if side == "CE":
                    if ll[j] <= sl:
                        r = 0.0 if be else -1.0
                        break
                    if hh[j] >= t2:
                        r = 2.0
                        break
                    if hh[j] >= t1:
                        be, sl = True, e
                else:
                    if hh[j] >= sl:
                        r = 0.0 if be else -1.0
                        break
                    if ll[j] <= t2:
                        r = 2.0
                        break
                    if ll[j] <= t1:
                        be, sl = True, e
            if r is None:
                r = ((cl[j] - e) if side == "CE" else (e - cl[j])) / risk
            T.append({"d": str(F.index[i].date()), "r": round(float(r) - CFG["cost_r"], 3), "sc": float(sc.values[i])})
            i = j + 1                          # one open trade per engine per stock
        res[key] = T
    return res


def stats(rs):
    if not rs:
        return {"trades": 0}
    a = np.array(rs, float)
    w, lo = a[a > 0].sum(), -a[a < 0].sum()
    eq = np.cumsum(a)
    dd = float((np.maximum.accumulate(eq) - eq).max()) if len(eq) else 0
    t = float(a.mean() / (a.std(ddof=1) or 1) * np.sqrt(len(a))) if len(a) > 2 else 0
    return {"trades": len(a), "win_pct": round(float((a > 0).mean()) * 100, 1), "exp_r": round(float(a.mean()), 3),
            "pf": round(float(w / lo), 2) if lo else None, "dd_r": round(dd, 1), "t": round(t, 2)}


def classify(all_trades):
    """per engine+side: LIVE / TRIAL / TESTING on the pooled trades, sorted by date, split in two halves (walk-forward)."""
    out = {}
    for key, T in all_trades.items():
        T = sorted(T, key=lambda x: x["d"])
        rs = [t["r"] for t in T]
        a = stats(rs)
        h = len(rs) // 2
        f, rcnt = stats(rs[:h]), stats(rs[h:])
        live = (a["trades"] >= CFG["min_trades"] and a["exp_r"] > 0.10 and (a.get("pf") or 0) >= 1.2 and (f.get("exp_r") or -1) > 0
                and (rcnt.get("exp_r") or -1) > 0 and a["t"] >= 2.0)
        trial = (not live and a["trades"] >= CFG["min_trades"] and a["exp_r"] > 0.03 and (a.get("pf") or 0) >= 1.1 and (rcnt.get("exp_r") or -1) > 0)
        hiT = [t["r"] for t in T if t["sc"] >= CFG["high"]]
        hs = stats(hiT)
        hh = len(hiT) // 2
        hf, hr = stats(hiT[:hh]), stats(hiT[hh:])
        # v170: calls are only taken at score ≥ 85 → that SUBSET is the strategy that matters; judge it the same way
        hlive = (hs["trades"] >= CFG["min_trades"] and hs["exp_r"] > 0.10 and (hs.get("pf") or 0) >= 1.2 and (hf.get("exp_r") or -1) > 0
                 and (hr.get("exp_r") or -1) > 0 and hs["t"] >= 2.0)
        htrial = (hs["trades"] >= 20 and hs["exp_r"] > 0.05 and (hs.get("pf") or 0) >= 1.1 and (hr.get("exp_r") or -1) > 0)
        st = "LIVE" if live or hlive else "TRIAL" if trial or htrial else "TESTING"
        why = ("whole engine passed" if live else "score ≥ 85 subset passed" if hlive else "whole engine profitable (trial)" if trial else
               "score ≥ 85 subset profitable (trial)" if htrial else
               f"loses in the backtest ({a.get('exp_r')}R/trade; score ≥ 85: {hs.get('exp_r', '–')}R over {hs['trades']})")
        out[f"{key[0]}|{key[1]}"] = {"all": a, "first": f, "recent": rcnt, "hi_score": hs, "status": st, "why": why}
    return out


def scan_today(F, sig, sym):
    """signals on the LAST row (a completed daily candle)."""
    out = []
    if len(F) < 210:
        return out
    i = len(F) - 1
    for (eng, side), (ok, sc, lab) in sig.items():
        s = float(sc.iloc[i]) if pd.notna(sc.iloc[i]) else 0
        if s < CFG["watch"]:
            continue
        fired = bool(ok.iloc[i])
        sl = float(_plan(F, side).iloc[i])
        c = float(F["c"].iloc[i])
        R = abs(c - sl)
        if R <= 0:
            continue
        out.append({"symbol": sym, "engine": eng, "name": ENGINES[eng][0], "side": side, "score": round(s), "fired": fired,
                    "setup": str(lab.iloc[i]) or ENGINES[eng][0], "close": round(c, 2), "date": str(F.index[i].date()),
                    "ul_sl": round(sl, 2), "ul_t1": round(c + R if side == "CE" else c - R, 2), "ul_t2": round(c + 2 * R if side == "CE" else c - 2 * R, 2),
                    "ul_t3": round(c + 3 * R if side == "CE" else c - 3 * R, 2), "atr": round(float(F["atr"].iloc[i]), 2),
                    "rsi": round(float(F["rsi"].iloc[i]), 1), "adx": round(float(F["adx"].iloc[i]), 1), "rvol": round(float(F["rvol"].iloc[i] or 0), 2),
                    "rs": round(float(F["rs"].iloc[i] or 0) * 100, 1), "hold": ENGINES[eng][2]})
    return out
