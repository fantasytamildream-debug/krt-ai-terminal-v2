"""👑 GOKI MANNAN JACKPOT RADAR
CE = உங்கள் Chartink "FINAL SCANER MASTER VERSION" (9 rules — Elite S2 அதே rules)
PE = உங்கள் Chartink "DOW EARANGUM" (15-min PDL fresh breakdown + red candle + volume 3× + VWAP கீழ் + RSI<40 + price>50 + vol>5L + mcap>1000)
→ ஒவ்வொரு setup-க்கும் rule-based "AI analysis" score (scanner match, 15m volume / institution proxy, futures OI build-up,
  NIFTY direction, RS, chart extension, candle strength, room to next level, option liquidity) → top 3 = Jackpot Radar.
நேர்மை: Chartink-ஐ நேரடியா call பண்ணல — அதே rules Angel One data-வில் நாமே கணக்கிடுறோம் (VWAP / RSI கணக்கில் சின்ன வித்தியாசம் வரலாம்).
Market cap data இல்லை → F&O stocks எல்லாம் ₹1,000 Cr-க்கு மேல் என்று எடுத்துக்கொள்ளப்படுது. Score = ranking, win probability இல்லை.
"""
import numpy as np
import pandas as pd

from .elite import ema, rsi, sma

STATE = {"radar": None}


def dow_rules(df15, session, now, pdl, ltp, day_vol):
    """DOW EARANGUM (completed 15-min candles மட்டும்)."""
    df = df15[df15.index + pd.Timedelta(minutes=15) <= now]
    if len(df) < 25 or not pdl:
        return None
    today = df[df.index.normalize() == pd.Timestamp(session)]
    if len(today) < 1:
        return None
    c, o, v = df["close"].values, df["open"].values, df["volume"].values
    tp = (today["high"] + today["low"] + today["close"]) / 3
    vwap = float((tp * today["volume"]).sum() / max(today["volume"].sum(), 1))
    r = rsi(c)[-1]
    vs = sma(v, 20)[-1]
    rules = {"15m close < PDL": c[-1] < pdl,
             "[-1] 15m close ≥ PDL (fresh break)": c[-2] >= pdl,
             "Red candle (close < open)": c[-1] < o[-1],
             "15m volume > 3× SMA20": bool(vs) and v[-1] > 3 * vs,
             "15m close < VWAP": c[-1] < vwap,
             "15m RSI < 40": r < 40,
             "Daily close > 50": ltp > 50,
             "Daily volume > 5 lakh": day_vol > 500000,
             "Market cap > 1000 Cr (F&O — assumed)": True}
    bar = df.iloc[-1]
    rng = float(bar["high"] - bar["low"]) or 1e-9
    info = {"vwap": round(vwap, 2), "rsi15": round(float(r), 1), "close15": float(c[-1]), "bar": str(df.index[-1])[11:16],
            "vol_x": round(float(v[-1] / vs), 2) if vs else 0, "body": round(abs(float(bar["close"] - bar["open"])) / rng, 2),
            "hi15": float(bar["high"]), "lo15": float(bar["low"])}
    return {k: bool(x) for k, x in rules.items()}, info


def _vwap_today(df, session):
    t = df[df.index.normalize() == pd.Timestamp(session)]
    if not len(t):
        return None
    tp = (t["high"] + t["low"] + t["close"]) / 3
    return float((tp * t["volume"]).sum() / max(t["volume"].sum(), 1))


def pppp_rules(df5, session, now, dd):
    """v190 🆕 PPPP (Chartink screener pppp-587, futures segment, CE) — 15 rules, completed 5-min candles only:
    daily close > EMA50 · EMA20 > EMA50 · 15m close > 15m VWAP · 15m RSI(14) > 55 · 5m close > previous 5m high · 5m close > VWAP ·
    green 5m candle · 5m volume > 1.5 × SMA20(volume) of the previous candles · 5m EMA9 > EMA21 · 55 < 5m RSI < 80 ·
    day +0.2 % … +5 % · yesterday's 20-day avg volume > 2 lakh · price > 100."""
    df = df5[df5.index + pd.Timedelta(minutes=5) <= now]
    if len(df) < 40 or dd is None or len(dd) < 55:
        return None
    if not len(df[df.index.normalize() == pd.Timestamp(session)]):
        return None
    c, o, h, v = df["close"].values, df["open"].values, df["high"].values, df["volume"].values
    m15 = df.resample("15min", offset="15min").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()
    c15 = m15["close"].values
    dc = dd["close"].values
    e50, e20 = ema(dc, 50)[-1], ema(dc, 20)[-1]
    vw5, vw15 = _vwap_today(df, session), _vwap_today(m15, session)
    r5, r15 = rsi(c)[-1], rsi(c15)[-1]
    vs = float(np.mean(v[-21:-1])) if len(v) > 21 else 0
    e9, e21 = ema(c, 9)[-1], ema(c, 21)[-1]
    dv20 = float(np.mean(dd["volume"].values[-21:-1]))
    pc = dc[-2]
    rules = {"Daily close > EMA 50": dc[-1] > e50,
             "Daily EMA 20 > EMA 50": e20 > e50,
             "15m close > 15m VWAP": bool(vw15) and c15[-1] > vw15,
             "15m RSI > 55": r15 > 55,
             "5m close > previous 5m high": c[-1] > h[-2],
             "5m close > 5m VWAP": bool(vw5) and c[-1] > vw5,
             "5m green candle": c[-1] > o[-1],
             "5m volume > 1.5 × SMA20": bool(vs) and v[-1] > 1.5 * vs,
             "5m EMA 9 > EMA 21": e9 > e21,
             "5m RSI 55–80": 55 < r5 < 80,
             "Day +0.2 % … +5 %": pc * 1.002 < dc[-1] < pc * 1.05,
             "20-day avg volume > 2 lakh": dv20 > 200000,
             "Price > 100": dc[-1] > 100}
    bar = df.iloc[-1]
    rng = float(bar["high"] - bar["low"]) or 1e-9
    info = {"vwap": round(vw5 or 0, 2), "rsi5": round(float(r5), 1), "rsi15": round(float(r15), 1), "bar": str(df.index[-1])[11:16],
            "vol_x": round(float(v[-1] / vs), 2) if vs else 0, "body": round(abs(float(bar["close"] - bar["open"])) / rng, 2),
            "hi15": float(bar["high"]), "lo15": float(bar["low"])}
    return {k: bool(x) for k, x in rules.items()}, info


def _prev_daily(dd, session):
    """Completed daily bars before today (Chartink "1 day ago")."""
    return dd[dd.index.normalize() < pd.Timestamp(session).normalize()]


def elephant_daily_ok(dd, session, ltp):
    """INTRA ELEPHANT daily pre-filter (no Angel call): rules 1, 2 + today's change window (rules 16, 17 checked again on the 15m close)."""
    pv = _prev_daily(dd, session)
    if len(pv) < 205 or not ltp:
        return False
    pc = pv["close"].values
    if not (pc[-1] > ema(pc, 200)[-1] and ema(pc, 20)[-1] > ema(pc, 50)[-1]):
        return False
    return pc[-1] * 1.005 < ltp < pc[-1] * 1.035


def elephant_rules(df15, session, now, dd):
    """v235 🐘 INTRA ELEPHANT (your Chartink scan, futures segment, CE) — 19 rules on the last COMPLETED 15-min candle [0]:
    1  1 day ago close > 1 day ago daily EMA 200          2  1 day ago daily EMA 20 > EMA 50
    3  15m close > 15m VWAP (today)                       4  15m close > 15m EMA 20
    5  15m EMA 9 > EMA 20                                  6  15m EMA 20 > EMA 20 three candles ago
    7  15m RSI(14) > 58     8  15m RSI(14) < 75            9  15m RSI > previous 15m RSI
    10 15m volume > 1.5 × SMA20(volume) of the previous candles
    11 15m close > max(high) of the previous 8 candles      12 previous close ≤ max(high) of the 8 candles before it (fresh break)
    13 green candle   14 close in the top 20 % of the range   15 body ≥ 55 % of the range
    16 close > 1 day ago close × 1.005   17 close < 1 day ago close × 1.035
    18 previous 15m open ≤ 1 day ago close × 1.015   19 close ≤ VWAP × 1.018 (not extended)"""
    df = df15[df15.index + pd.Timedelta(minutes=15) <= now]
    if len(df) < 30 or dd is None:
        return None
    pv = _prev_daily(dd, session)
    if len(pv) < 205:
        return None
    today = df[df.index.normalize() == pd.Timestamp(session).normalize()]
    if not len(today):
        return None
    c, o, h, l, v = (df[k].values.astype(float) for k in ("close", "open", "high", "low", "volume"))
    pc = pv["close"].values
    pdc = float(pc[-1])
    vw = _vwap_today(df, session)
    e9, e20 = ema(c, 9), ema(c, 20)
    r = rsi(c)
    vs = float(np.mean(v[-21:-1])) if len(v) > 21 else 0
    mx1, mx2 = float(np.max(h[-9:-1])), float(np.max(h[-10:-2]))
    rng = (h[-1] - l[-1]) or 1e-9
    rules = {"1D ago close > daily EMA200": pdc > ema(pc, 200)[-1],
             "1D ago daily EMA20 > EMA50": ema(pc, 20)[-1] > ema(pc, 50)[-1],
             "15m close > VWAP": bool(vw) and c[-1] > vw,
             "15m close > EMA20": c[-1] > e20[-1],
             "15m EMA9 > EMA20": e9[-1] > e20[-1],
             "15m EMA20 rising (vs 3 bars ago)": e20[-1] > e20[-4],
             "15m RSI > 58": r[-1] > 58,
             "15m RSI < 75": r[-1] < 75,
             "15m RSI rising": r[-1] > r[-2],
             "15m volume > 1.5× SMA20": bool(vs) and v[-1] > 1.5 * vs,
             "Close > 8-bar high (breakout)": c[-1] > mx1,
             "Previous bar ≤ its 8-bar high (fresh)": c[-2] <= mx2,
             "Green candle": c[-1] > o[-1],
             "Close in top 20% of range": c[-1] >= l[-1] + rng * 0.80,
             "Body ≥ 55% of range": (c[-1] - o[-1]) >= rng * 0.55,
             "Close > prev day close +0.5%": c[-1] > pdc * 1.005,
             "Close < prev day close +3.5%": c[-1] < pdc * 1.035,
             "Prev 15m open ≤ prev day close +1.5%": o[-2] <= pdc * 1.015,
             "Close ≤ VWAP +1.8% (not extended)": bool(vw) and c[-1] <= vw * 1.018}
    info = {"vwap": round(vw or 0, 2), "rsi15": round(float(r[-1]), 1), "close15": float(c[-1]), "bar": str(df.index[-1])[11:16],
            "vol_x": round(float(v[-1] / vs), 2) if vs else 0, "body": round(float(abs(c[-1] - o[-1]) / rng), 2),
            "hi15": float(h[-1]), "lo15": float(l[-1]), "brk": round(mx1, 2)}
    return {k: bool(x) for k, x in rules.items()}, info


def analyse(r, side, bu_tag, nifty_pct, nret, f, lv, edge=None):
    """Rule-based 'AI analysis' → score 0–100 + checklist."""
    ce = side == "CE"
    chk, sc = {}, 0
    rules = r["rules"]
    n_ok = sum(rules.values())
    full = n_ok == len(rules)
    sc += 35 if full else 20 if n_ok == len(rules) - 1 else 0
    chk[f"Scanner {n_ok}/{len(rules)}"] = full
    vx = (r.get("info") or {}).get("vol_x") or 0
    sc += 20 if vx >= 5 else 15 if vx >= 3 else 8 if vx >= 2 else 0
    chk[f"15m volume {vx}× (institution proxy)"] = vx >= 3
    if (r.get("vol_ratio") or 0) >= 2:
        sc += 5
    k = bu_tag.get(r["symbol"], "")
    oi_ok = (ce and k in ("Long Built Up", "Short Covering")) or (not ce and k in ("Short Built Up", "Long Unwinding"))
    if oi_ok:
        sc += 15
    chk[f"Futures OI: {k or 'தெரியல'}"] = oi_ok
    nd = (nifty_pct >= 0.2) if ce else (nifty_pct <= -0.2)
    na = (nifty_pct <= -0.2) if ce else (nifty_pct >= 0.2)
    sc += 10 if nd else -10 if na else 0
    chk[f"NIFTY {nifty_pct:+.2f}% {'ஒத்துப்போகுது' if nd else 'எதிர்' if na else 'flat'}"] = nd
    rs = (r["price"] / f["c20"] - 1 - nret) if f.get("c20") else 0
    rs_ok = (rs > 0) == ce
    if rs_ok:
        sc += 5
    chk[f"RS vs NIFTY {rs * 100:+.1f}%"] = rs_ok
    atr = f.get("atr") or r["price"] * 0.02
    vw = (r.get("info") or {}).get("vwap") or r["price"]
    ext = abs(r["price"] - vw) / atr if atr else 0
    sc += 10 if ext <= 1.0 else 0 if ext <= 2 else -10
    chk[f"VWAP-ல் இருந்து {ext:.1f} ATR (late இல்லை)"] = ext <= 1.0
    body = (r.get("info") or {}).get("body") or 0
    if body >= 0.6:
        sc += 5
    chk[f"Candle body {int(body * 100)}%"] = body >= 0.6
    nxt = [lv.get(x) for x in (("PWH", "PMH") if ce else ("PWL", "PML")) if lv.get(x)]
    nxt = [x for x in nxt if (x > r["price"]) == ce]
    room = (min(abs(x - r["price"]) for x in nxt) / atr) if (nxt and atr) else 9
    if room >= 1:
        sc += 5
    chk[f"அடுத்த level வரை {min(room, 9):.1f} ATR room"] = room >= 1
    r["score"] = int(max(0, min(100, sc)))
    r["chk"], r["rs"], r["ext_atr"], r["oi"] = chk, round(rs * 100, 2), round(ext, 2), k
    r["atr"] = atr
    return r


def scan(ag, inst, C, universe, bu_tag, nifty_pct, nret, now, session, live, elite_rows, max_15m=20):
    """Elite scan-ன் CE rows (FINAL SCANER MASTER) + DOW EARANGUM PE scan."""
    out = []
    bars_, feat_, lev_ = C.get("bars") or {}, C.get("feat") or {}, C.get("levels") or {}
    # CE — FINAL SCANER MASTER VERSION (Elite S2 = அதே 9 rules)
    for e in elite_rows or []:
        if e.get("side") != "CE" or len(e.get("s2") or {}) != 9:
            continue
        if sum(e["s2"].values()) < 8:
            continue
        f = feat_.get(e["symbol"]) or {}
        nm = "MASTER BLASTER" if (e.get("pct") or 0) >= 3 else "FINAL SCANER MASTER"     # Close/Open ≥ 1.03 → MASTER BLASTER
        r = {"symbol": e["symbol"], "side": "CE", "scanner": nm, "price": e["price"], "pct": e.get("pct"),
             "vol_ratio": e.get("vol_ratio"), "rules": dict(e["s2"]), "info": dict(e.get("s2_info") or {})}
        r["info"]["body"] = r["info"].get("body", 0.6)
        out.append(analyse(r, "CE", bu_tag, nifty_pct, nret, f, lev_.get(e["symbol"]) or {}))
    # PE — DOW EARANGUM: முதலில் daily pre-filter (இன்று PDL-க்கு கீழ் / அருகில், price > 50, volume > 5L)
    cands = []
    for u in universe:
        lv = lev_.get(u["symbol"]) or {}
        pdl = lv.get("PDL")
        if not pdl or u["ltp"] <= 50 or u.get("volume", 0) <= 500000:
            continue
        if u["ltp"] <= pdl * 1.003:
            cands.append(u)
    cands.sort(key=lambda u: -u["vol_ratio"])
    t0 = (pd.Timestamp(session) - pd.tseries.offsets.BDay(3)).normalize() + pd.Timedelta(hours=9, minutes=15)
    end = now if live else pd.Timestamp(session) + pd.Timedelta(hours=15, minutes=30)
    for u in cands[:max_15m]:
        tok = inst["eq"].get(u["symbol"])
        try:
            df = ag.candles("NSE", tok, "FIFTEEN_MINUTE", t0, end)
        except Exception:
            continue
        if df is None or df.empty:
            continue
        lv = lev_.get(u["symbol"]) or {}
        res = dow_rules(df, session, end, lv.get("PDL"), u["ltp"], u.get("volume", 0))
        if not res or sum(res[0].values()) < 8:
            continue
        f = feat_.get(u["symbol"]) or {}
        r = {"symbol": u["symbol"], "side": "PE", "scanner": "DOW EARANGUM", "price": u["ltp"], "pct": u["pct"],
             "vol_ratio": u["vol_ratio"], "rules": res[0], "info": res[1]}
        out.append(analyse(r, "PE", bu_tag, nifty_pct, nret, f, lv))
    # 🆕 PPPP (Chartink pppp-587, CE) — daily pre-filter first, then 5-min candles for the best few
    pc_ = []
    for u in universe:
        if u["ltp"] <= 100 or not (0.2 < (u.get("pct") or 0) < 5):
            continue
        dd = _daily_df(bars_.get(u["symbol"]), u)
        if dd is None or len(dd) < 55:
            continue
        dcl = dd["close"].values
        if not (dcl[-1] > ema(dcl, 50)[-1] and ema(dcl, 20)[-1] > ema(dcl, 50)[-1]):
            continue
        if float(np.mean(dd["volume"].values[-21:-1])) <= 200000:
            continue
        pc_.append((u, dd))
    pc_.sort(key=lambda x: -(x[0].get("vol_ratio") or 0))
    t5 = (pd.Timestamp(session) - pd.tseries.offsets.BDay(2)).normalize() + pd.Timedelta(hours=9, minutes=15)
    for u, dd in pc_[:max_15m]:
        tok = inst["eq"].get(u["symbol"])
        try:
            df5 = ag.candles("NSE", tok, "FIVE_MINUTE", t5, end)
        except Exception:
            continue
        if df5 is None or df5.empty:
            continue
        res = pppp_rules(df5, session, end, dd)
        if not res or sum(res[0].values()) < len(res[0]) - 1:
            continue
        f = feat_.get(u["symbol"]) or {}
        r = {"symbol": u["symbol"], "side": "CE", "scanner": "PPPP", "price": u["ltp"], "pct": u["pct"],
             "vol_ratio": u["vol_ratio"], "rules": res[0], "info": res[1]}
        out.append(analyse(r, "CE", bu_tag, nifty_pct, nret, f, lev_.get(u["symbol"]) or {}))
    # 🐘 v235 INTRA ELEPHANT (CE, 15-min) — daily pre-filter on local bars, then 15-min candles for the best few
    el_ = []
    for u in universe:
        try:
            dd = _daily_df(bars_.get(u["symbol"]), u)
            if dd is not None and elephant_daily_ok(dd, session, u.get("ltp")):
                el_.append((u, dd))
        except Exception:
            continue
    el_.sort(key=lambda x: -(x[0].get("vol_ratio") or 0))
    t15 = (pd.Timestamp(session) - pd.tseries.offsets.BDay(3)).normalize() + pd.Timedelta(hours=9, minutes=15)
    for u, dd in el_[:15]:
        tok = inst["eq"].get(u["symbol"])
        try:
            df15 = ag.candles("NSE", tok, "FIFTEEN_MINUTE", t15, end)
        except Exception:
            continue
        if df15 is None or df15.empty:
            continue
        res = elephant_rules(df15, session, end, dd)
        if not res or sum(res[0].values()) < len(res[0]) - 1:
            continue
        f = feat_.get(u["symbol"]) or {}
        r = {"symbol": u["symbol"], "side": "CE", "scanner": "INTRA ELEPHANT", "price": u["ltp"], "pct": u["pct"],
             "vol_ratio": u["vol_ratio"], "rules": res[0], "info": res[1]}
        out.append(analyse(r, "CE", bu_tag, nifty_pct, nret, f, lev_.get(u["symbol"]) or {}))
    # SL / targets (underlying)
    for r in out:
        atr, inf = r["atr"], r["info"]
        if r["side"] == "CE":
            r["sl"] = round(min(inf.get("vwap") or r["price"], r["price"] - 0.5 * atr), 2)
        else:
            r["sl"] = round(max(inf.get("hi15") or r["price"], r["price"] + 0.5 * atr), 2)
        r["targets"] = []
        r["full"] = all(r["rules"].values())
        r["found"] = now.strftime("%H:%M")
    out.sort(key=lambda r: (-int(r["full"]), -r["score"]))
    return out


# ───────────── V7: உங்கள் Chartink daily / weekly scanners ─────────────
def _daily_df(bars, u):
    """Completed daily bars + இன்றைய live candle (Chartink மாதிரி)."""
    if not bars or not bars.get("c"):
        return None
    df = pd.DataFrame({"open": bars["o"], "high": bars["h"], "low": bars["l"], "close": bars["c"], "volume": bars.get("v") or [0] * len(bars["c"])},
                      index=pd.to_datetime(bars["t"]))
    if u and u.get("ltp"):
        t = pd.Timestamp.now().normalize()
        if t not in df.index:
            df.loc[t] = [u.get("open") or u["ltp"], u.get("high") or u["ltp"], u.get("low") or u["ltp"], u["ltp"], u.get("volume") or 0]
    return df


def _weekly(df):
    return df.resample("W-FRI").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()


def daily_scanners(df):
    """→ {scanner: (rules, info)} — CHAT HPY · GROK BEST ONE HOLDING 1 MONTH · MONSTER HOLDING (CE side)."""
    if df is None or len(df) < 60:
        return {}
    c, o, h, v = df["close"].values, df["open"].values, df["high"].values, df["volume"].values
    w = _weekly(df)
    if len(w) < 22:
        return {}
    wc, wo, wv = w["close"].values, w["open"].values, w["volume"].values
    s20, s50 = sma(c, 20)[-1], sma(c, 50)[-1]
    vs20 = sma(v.astype(float), 20)[-1]
    r = rsi(c)[-1]
    wr = rsi(wc)[-1]
    ws20 = sma(wc, 20)[-1]
    wvs20 = sma(wv.astype(float), 20)[-1]
    wchg = (wc[-1] - wc[-2]) / wc[-2] if wc[-2] else 0
    hi20_prev = h[-21:-1].max()
    info = {"vol_x": round(float(v[-1] / vs20), 2) if vs20 else 0, "body": round(abs(c[-1] - o[-1]) / max(h[-1] - df["low"].values[-1], 1e-9), 2),
            "vwap": float(c[-1]), "rsi_d": round(float(r), 1), "rsi_w": round(float(wr), 1), "wchg": round(wchg * 100, 2)}
    out = {}
    out["CHAT HPY"] = ({
        "Close > SMA20": c[-1] > s20, "SMA20 > SMA50": s20 > s50, "Close > Open": c[-1] > o[-1], "RSI(14) > 60": r > 60,
        "Volume > 1.5× SMA20": bool(vs20) and v[-1] > 1.5 * vs20, "Close > 20-day high": c[-1] > hi20_prev,
        "W close > W SMA20": wc[-1] > ws20, "W RSI > 55": wr > 55, "W close > last week": wc[-1] > wc[-2],
        "Close > 50": c[-1] > 50, "Avg volume > 2 lakh": vs20 > 200000}, info)
    out["GROK BEST ONE HOLDING"] = ({
        "W close > W SMA20": wc[-1] > ws20, "Week change > 4%": wchg > 0.04, "W volume > 1.5× SMA20": bool(wvs20) and wv[-1] > 1.5 * wvs20,
        "W RSI > 60": wr > 60, "W close > last week": wc[-1] > wc[-2], "1w > 2w close": wc[-2] > wc[-3], "2w > 3w close": wc[-3] > wc[-4],
        "W open ≤ last W close": wo[-1] <= wc[-2], "W close ≥ last W open": wc[-1] >= wo[-2]}, info)
    out["MONSTER HOLDING"] = ({
        "W close > W SMA20": wc[-1] > ws20, "Week change > 8%": wchg > 0.08, "W volume > 1.3× SMA20": bool(wvs20) and wv[-1] > 1.3 * wvs20,
        "W RSI > 60": wr > 60, "Close > SMA20": c[-1] > s20, "Close > SMA50": c[-1] > s50, "Volume > 2× SMA20": bool(vs20) and v[-1] > 2 * vs20,
        "W close ≥ W open": wc[-1] >= wo[-1], "Price 80–2500": 80 <= c[-1] <= 2500}, info)
    out["MON"] = mon_rules(df)
    return {k: ({a: bool(b) for a, b in rr.items()}, inf) for k, (rr, inf) in out.items() if rr}


def mon_rules(df):
    """v235 📅 MON (your Chartink daily scan, futures segment, CE) — 17 rules on today's daily candle (live candle while the market is open):
    close > EMA20 · EMA20 > EMA50 · EMA20 > EMA20 3 days ago · close > yesterday's 5-day high · yesterday close ≤ its 5-day high ·
    2 days ago close ≤ its 5-day high · close > prev close +1.2 % · close < prev close +6 % · open ≤ prev close +1.5 % ·
    volume > 1.3 × yesterday's 20-day SMA volume · 55 < RSI < 75 · RSI rising · green · close in top 25 % · body ≥ 50 % · close ≤ EMA20 × 1.10"""
    if df is None or len(df) < 60:
        return ({}, {})
    c, o, h, l, v = (df[k].values.astype(float) for k in ("close", "open", "high", "low", "volume"))
    e20, e50 = ema(c, 20), ema(c, 50)
    r = rsi(c)
    mh = lambda end: float(np.max(h[end - 5:end])) if end > 5 else float("inf")       # max(5, high) ending at bar end-1
    n = len(c)
    vs = sma(v, 20)[-2]
    rng = (h[-1] - l[-1]) or 1e-9
    rules = {"Close > EMA20": c[-1] > e20[-1], "EMA20 > EMA50": e20[-1] > e50[-1], "EMA20 > EMA20 3 days ago": e20[-1] > e20[-4],
             "Close > yesterday's 5-day high": c[-1] > mh(n - 1),
             "Yesterday close ≤ its 5-day high": c[-2] <= mh(n - 2),
             "2 days ago close ≤ its 5-day high": c[-3] <= mh(n - 3),
             "Close > prev close +1.2%": c[-1] > c[-2] * 1.012, "Close < prev close +6%": c[-1] < c[-2] * 1.06,
             "Open ≤ prev close +1.5%": o[-1] <= c[-2] * 1.015,
             "Volume > 1.3× SMA20 (yesterday)": bool(vs == vs and vs) and v[-1] > 1.3 * vs,
             "RSI > 55": r[-1] > 55, "RSI < 75": r[-1] < 75, "RSI rising": r[-1] > r[-2],
             "Green candle": c[-1] > o[-1], "Close in top 25% of range": c[-1] >= l[-1] + rng * 0.75,
             "Body ≥ 50% of range": (c[-1] - o[-1]) >= rng * 0.50, "Close ≤ EMA20 +10%": c[-1] <= e20[-1] * 1.10}
    info = {"vol_x": round(float(v[-1] / vs), 2) if vs == vs and vs else 0, "body": round(float(abs(c[-1] - o[-1]) / rng), 2),
            "vwap": float(c[-1]), "rsi_d": round(float(r[-1]), 1)}
    return (rules, info)


def scan_daily(C, universe, bu_tag, nifty_pct, nret, now):
    """Daily / weekly scanners (local data — Angel call இல்லை) → holding candidates."""
    out = []
    bars_, feat_, lev_ = C.get("bars") or {}, C.get("feat") or {}, C.get("levels") or {}
    for u in universe:
        n = u["symbol"]
        try:
            res = daily_scanners(_daily_df(bars_.get(n), u))
        except Exception:
            continue
        for name, (rules, info) in res.items():
            ok = sum(rules.values())
            if ok < len(rules) - 1:
                continue
            f = feat_.get(n) or {}
            r = {"symbol": n, "side": "CE", "scanner": name, "price": u["ltp"], "pct": u["pct"], "vol_ratio": u["vol_ratio"],
                 "rules": rules, "info": info, "hold": 10 if "HOLDING" in name else 5}
            out.append(analyse(r, "CE", bu_tag, nifty_pct, nret, f, lev_.get(n) or {}))
    for r in out:
        atr = r["atr"]
        r["sl"] = round(r["price"] - 1.5 * atr, 2)
        r["targets"] = []
        r["full"] = all(r["rules"].values())
        r["found"] = now.strftime("%H:%M")
    return out
