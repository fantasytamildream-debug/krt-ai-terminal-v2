"""🚀 GAMMA-UNWIND V3 PRO — NSE F&O stock options, alert-only (order எதுவும் போடாது).
Engine A INTRADAY + Engine B HOLDING — தனித்தனி strikes, score, SL, exit, stats.
Zone (daily S/D, 10-bar pivot, ATR50) + structure + OI unwinding (5/15/30 min, peak drop, velocity)
+ volume/consolidation (option 5-min) + underlying 15-min breakout + VWAP + regime + liquidity/greeks + risk.
Scores/thresholds = ஆரம்ப hypothesis மட்டும்; backtest செய்யப்படவில்லை. OI குறைவு = writers cover என்று நிரூபணம் இல்லை."""
import numpy as np
import pandas as pd
from .instruments import ist_today
from .optmath import greeks_from_price, r05
from .telegram import send as tg

CFG = {
    "approach_base": 2.5,        # % (configurable baseline)
    "oi_drop": 5.0,              # % from session peak
    "max_contracts": 20,
    "max_entries_day": 3,
    "stock_cooldown_min": 60,
    "sl_pause_after": None,   # monitor continuously
    "max_spread_pct": 5.0,
    "min_value": 1e5,            # ₹ traded value
    "risk_cap": 2500,
    "charges": 150,
    "stale_sec": 180,
    "armed_expiry_min": 30,
    "pro": 85, "strong": 70,
}
ENG = {
    # INTRADAY: அருகிலுள்ள expiry மட்டும், delta 0.30–0.50, theta ≤10%/day, புது entry 09:30–14:45
    "INTRADAY": {"targets": [0.15, 0.25, 0.40], "min_dte": 1, "kind": "GU-INTRADAY",
                 "delta": (0.30, 0.50), "theta": 10, "window": (9 * 60 + 30, 14 * 60 + 45)},
    # HOLDING: expiry ≥8 trading days, delta 0.25–0.45, theta ≤6%/day, daily structure ஒத்துப்போகணும், entry 10:00–15:10
    "HOLDING": {"targets": [0.20, 0.40, 0.60], "min_dte": 8, "kind": "GU-HOLDING",
                "delta": (0.25, 0.45), "theta": 6, "window": (10 * 60, 15 * 60 + 10)},
}
# 🎯 GU CLASSIC — client "GAMMA-UNWIND 0.8.9" strategy-ன் rules (naame ezhudhiyadhu, code copy இல்லை)
CLASSIC = {"oi_drop": 8.0, "oi_strong": 12.0, "oi_falling_bars": 2, "vol_sma": 20, "vol_min_of_last3": 2,
           "consol_min": 4, "consol_max": 12, "consol_atr": 1.0, "min_range_ticks": 2, "max_zero_vol": 1,
           "window": (9 * 60 + 30, 15 * 60 + 15), "min_dte": 4, "targets": [0.25, 0.50, 0.75, 1.00],
           "sl_cap": 0.40, "hold_days": 5, "max_day": 10 ** 6, "min_oi_lots": 50,
           "lite_drop": 4.0, "lite_core": 2, "lite_max": 3,
           # v208 · GAMMA-UNWIND 0.9.2 gates (from its strategy.yaml / README, re-written here — no code copied):
           "oi_tol": 1.0, "zone_k": 0.5, "zone_min": 1.0, "zone_max": 2.5, "liq_bars": 20, "liq_min_lots": 5.0, "liq_zero_max": 5,
           "unwind_ticks": 1, "tick": 0.05, "cutoff": 15 * 60 + 15}     # LITE: daily calls வர — stock break + OI ≥4% + core 2/4
ST = {"day": None, "sel": {}, "zones": [], "contracts": [], "signals": {}, "armed": {}, "last": None,
      "health": {}, "regime": {}, "entries": 0, "cool": {}}


def _atr(h, l, c, n):
    if len(c) < 2:
        return 0.0
    tr = np.maximum(h[1:] - l[1:], np.maximum(abs(h[1:] - c[:-1]), abs(l[1:] - c[:-1])))
    return float(tr[-n:].mean())


def _tdays(a, b):
    return max(0, len(pd.bdate_range(a, b)) - 1)


def _f(x):
    try:
        return float(x)
    except Exception:
        return 0.0


def _fresh(q, now):
    raw = (q or {}).get("exchFeedTime") or (q or {}).get("exchTradeTime")
    try:
        t = pd.to_datetime(raw, dayfirst=not str(raw)[:4].isdigit(), errors="coerce")
        if pd.isna(t):
            return False
        if t.tzinfo:
            t = t.tz_convert("Asia/Kolkata").tz_localize(None)
        if now.tzinfo:
            now = now.tz_convert("Asia/Kolkata").tz_localize(None)
        return now.date() == t.date() and -60 <= (now - t).total_seconds() <= CFG["stale_sec"]
    except (TypeError, ValueError, OverflowError):
        return False


def needs_selection(now, coverage):
    slot = "13:15" if now.strftime("%H:%M") >= "13:15" else "09:20"
    return (ST.get("day") != str(now.date()) or slot not in ST["sel"] or not ST["contracts"]
            or ST.get("retry_sel") or (coverage > ST.get("coverage", 0) and len(ST["contracts"]) < CFG["max_contracts"]))


# ---------------- 3. Smart supply/demand + structure
def structure(h, l, c):
    W = 5
    ph = [i for i in range(W, len(h) - W) if h[i] == h[i - W:i + W + 1].max()]
    pl = [i for i in range(W, len(l) - W) if l[i] == l[i - W:i + W + 1].min()]
    st = "SIDEWAYS"
    if len(ph) >= 2 and len(pl) >= 2:
        if h[ph[-1]] > h[ph[-2]] and l[pl[-1]] > l[pl[-2]]:
            st = "BULL"
        elif h[ph[-1]] < h[ph[-2]] and l[pl[-1]] < l[pl[-2]]:
            st = "BEAR"
    bos = choch = sweep = None
    if ph and c[-1] > h[ph[-1]]:
        bos, choch = "BOS-UP", ("CHOCH-UP" if st == "BEAR" else None)
    if pl and c[-1] < l[pl[-1]]:
        bos, choch = "BOS-DOWN", ("CHOCH-DOWN" if st == "BULL" else None)
    if ph and h[-1] > h[ph[-1]] and c[-1] < h[ph[-1]]:
        sweep = "Sweep above high"
    if pl and l[-1] < l[pl[-1]] and c[-1] > l[pl[-1]]:
        sweep = "Sweep below low"
    return {"trend": st, "bos": bos, "choch": choch, "sweep": sweep}


def zones(bars):
    """Volatility S/D zones (10-bar pivot, ATR50 width) + freshness/tests/age/displacement/creation volume → rank."""
    h, l, c, v = (np.array(bars[k], float) for k in ("h", "l", "c", "v"))
    n = len(c)
    if n < 40:
        return [], 0.0
    atr = _atr(h, l, c, 50)
    out = []
    for i in range(10, n - 10):
        for kind in ("SUPPLY", "DEMAND"):
            if kind == "SUPPLY" and h[i] == h[i - 10:i + 11].max():
                top, bot = h[i], h[i] - atr
                if (c[i + 1:] > top).any():
                    continue
                tests = int(((h[i + 11:] >= bot) & (c[i + 11:] <= top)).sum())
            elif kind == "DEMAND" and l[i] == l[i - 10:i + 11].min():
                bot, top = l[i], l[i] + atr
                if (c[i + 1:] < bot).any():
                    continue
                tests = int(((l[i + 11:] <= top) & (c[i + 11:] >= bot)).sum())
            else:
                continue
            disp = float(np.abs(np.diff(c[i:i + 6])).max()) / atr if atr else 0
            vol_at = float(v[i] / max(v[max(0, i - 20):i].mean(), 1))
            age = n - 1 - i
            fresh = 1.0 if tests == 0 else 0.7 if tests == 1 else 0.4 if tests == 2 else 0.2
            rank = 40 * fresh + 25 * min(disp / 1.5, 1) + 20 * min(vol_at / 2, 1) + 15 * (1 if age <= 60 else 0.5)
            out.append({"kind": kind, "bot": round(float(bot), 2), "top": round(float(top), 2), "date": bars["t"][i],
                        "tests": tests, "age": age, "displacement": round(disp, 2), "vol_at": round(vol_at, 2),
                        "rank": int(rank)})
    return out, atr


# ---------------- selection (09:20 / 13:15)
def select(ag, inst, C, ltp_of, now, regime):
    today = ist_today()
    cands = []
    for n, bars in (C.get("bars") or {}).items():
        ltp = ltp_of.get(n)
        if not ltp:
            continue
        zs, atr = zones(bars)
        if not zs:
            continue
        thr = min(CFG["approach_base"], max(1.0, 1.5 * atr / ltp * 100))   # adaptive proximity
        h, l, c = (np.array(bars[k], float) for k in ("h", "l", "c"))
        stc = structure(h, l, c)
        lv = (C.get("levels") or {}).get(n) or {}
        for z in zs:
            side = "CE" if z["kind"] == "SUPPLY" else "PE"
            edge = z["bot"] if side == "CE" else z["top"]
            dist = (edge - ltp) / ltp * 100 if side == "CE" else (ltp - edge) / ltp * 100
            inside = z["bot"] <= ltp <= z["top"]
            if not (inside or 0 <= dist <= thr):
                continue
            cands.append({"symbol": n, "side": side, "setup": "BREAKOUT-CE" if side == "CE" else "BREAKDOWN-PE",
                          "zone": [z["bot"], z["top"]], "edge": edge, "dist": round(dist, 2), "thr": round(thr, 2),
                          "ltp": float(ltp), "zone_rank": z["rank"], "tests": z["tests"], "age": z["age"],
                          "displacement": z["displacement"], "zone_date": z["date"], "structure": stc,
                          "atr_pct": round(atr / float(ltp) * 100, 2) if atr and ltp else None,
                          "levels": {k: lv.get(k) for k in ("PDH", "PDL", "PWH", "PWL", "PMH", "PML")},
                          "ul_token": inst["eq"].get(n)})
    best = {}
    for c_ in cands:
        k = (c_["symbol"], c_["side"])
        if k not in best or c_["zone_rank"] > best[k]["zone_rank"]:
            best[k] = c_
    cands = sorted(best.values(), key=lambda x: (-x["zone_rank"], abs(x["dist"])))[:15]
    want = []
    for w in cands:
        for r in inst["opts"].get(w["symbol"], []):
            if r[6] != "NFO":
                continue          # BSE stock options-ல் trade இல்லை
            if r[4] != w["side"]:
                continue
            k = r[3]
            otm = k > w["ltp"] if w["side"] == "CE" else k < w["ltp"]
            if otm and abs(k - w["edge"]) / w["edge"] * 100 <= max(w["thr"], 2.5):
                want.append((w, r))
    toks = {}
    for _, r in want:
        toks.setdefault(r[6], []).append(r[0])
    qs = ag.quotes(toks) if toks else {}
    nearest = {}
    for w, r in want:
        e0 = nearest.get(w["symbol"])
        nearest[w["symbol"]] = r[2] if e0 is None or r[2] < e0 else e0
    groups, info = {}, {}
    for w, r in want:
        q = qs.get(r[0]) or {}
        dte = _tdays(today, pd.Timestamp(r[2]).date())
        engines = []
        if r[2] == nearest[w["symbol"]] and dte >= ENG["INTRADAY"]["min_dte"]:
            engines.append("INTRADAY")
        if dte >= ENG["HOLDING"]["min_dte"]:
            engines.append("HOLDING")
        if not engines:
            continue
        oi, lot, ltp = _f(q.get("opnInterest")), r[5] or 1, _f(q.get("ltp"))
        d = q.get("depth") or {}
        bid = _f(((d.get("buy") or [{}])[0] or {}).get("price"))
        ask = _f(((d.get("sell") or [{}])[0] or {}).get("price"))
        spread = (ask - bid) / ((ask + bid) / 2) * 100 if bid and ask else 99
        value = _f(q.get("tradeVolume")) * (_f(q.get("avgPrice")) or ltp)
        if oi < 50 * lot or value < CFG["min_value"] or spread > CFG["max_spread_pct"] or ltp <= 0:
            continue
        try:
            gk = greeks_from_price(ltp, w["ltp"], r[3], r[2], w["side"], now.to_pydatetime())
        except Exception:
            gk = {"iv": None, "delta": None, "theta_pct": None}
        dlt = gk.get("delta") or 0
        th = gk.get("theta_pct") if gk.get("theta_pct") is not None else 99
        base = {**{k: w.get(k) for k in ("symbol", "side", "setup", "zone", "edge", "zone_rank", "structure", "ul_token", "levels", "atr_pct")},
                "token": r[0], "exch": r[6], "contract": r[1], "strike": r[3], "expiry": r[2], "lot": lot,
                "dte": dte, "oi": int(oi), "value": round(value), "spread": round(spread, 2), "bid": bid, "ask": ask,
                "ltp": ltp, "greeks": gk}
        info[r[1]] = base
        for eng in engines:
            lo, hi = ENG[eng]["delta"]
            rank = (30 * (1 - min(spread / CFG["max_spread_pct"], 1)) + 15 * min(value / 1e7, 1) + 20 * min(oi / (500 * lot), 1)
                    + 25 * (1 if lo <= dlt <= hi else 0.4) + 10 * (1 if th <= ENG[eng]["theta"] else 0))
            groups.setdefault((w["symbol"], w["side"], eng), []).append((int(rank), r[1]))
    merged = {}
    for (sym, side, eng), lst in groups.items():
        lst.sort(key=lambda x: -x[0])
        for i, (rank, con) in enumerate(lst[:2]):
            m = merged.setdefault(con, {**info[con], "engines": {}})
            m["engines"][eng] = {"pick": f"#{i+1}", "rank": rank}
    cons = list(merged.values())
    for c_ in cons:
        c_["strike_rank"] = max(v["rank"] for v in c_["engines"].values())
        c_["engine"] = " + ".join(f"{e} {v['pick']}" for e, v in c_["engines"].items())
    cons.sort(key=lambda x: -(x["zone_rank"] + x["strike_rank"]))
    return cands, cons[:CFG["max_contracts"]]


# ---------------- 4. OI engine
def _oi(ag, c, start, end):
    p = {"exchange": c["exch"], "symboltoken": c["token"], "interval": "FIVE_MINUTE",
         "fromdate": start.strftime("%Y-%m-%d %H:%M"), "todate": end.strftime("%Y-%m-%d %H:%M")}
    try:
        res = ag._call(lambda: ag.api.getOIData(p))
        return [_f(x.get("oi")) for x in (res.get("data") or []) if x.get("oi") is not None]
    except Exception:
        return []


def oi_metrics(oi, prem):
    if len(oi) < 4:
        return {"ok": False}
    peak, cur = max(oi), oi[-1]
    pct = lambda a, b: (b - a) / a * 100 if a else 0.0
    m = {"ok": True, "peak": int(peak), "now": int(cur), "drop": round((peak - cur) / peak * 100, 1) if peak else 0,
         "chg5": round(pct(oi[-2], cur), 2), "chg15": round(pct(oi[-4], cur), 2),
         "chg30": round(pct(oi[-7], cur), 2) if len(oi) >= 7 else None}
    v_now, v_prev = pct(oi[-2], cur), pct(oi[-3], oi[-2])
    m["velocity"] = round(v_now, 2)
    m["accel"] = bool(v_now < v_prev < 0)
    p15 = pct(prem[-4], prem[-1]) if len(prem) >= 4 else 0
    o15 = m["chg15"]
    if abs(o15) < 1 or abs(p15) < 1:
        m["class"] = "Ambiguous"
    elif p15 > 0 and o15 < 0:
        m["class"] = "Potential short covering"
    elif p15 < 0 and o15 < 0:
        m["class"] = "Potential long unwinding"
    elif p15 > 0:
        m["class"] = "Potential long buildup"
    else:
        m["class"] = "Potential short buildup"
    return m


def stock_ctx(ag, c, now):
    t0 = now.normalize() + pd.Timedelta(hours=9, minutes=15)
    df = ag.candles("NSE", c["ul_token"], "FIFTEEN_MINUTE", t0, now)
    if not df.empty:
        df = df[df.index + pd.Timedelta(minutes=15) <= now]
    if df.empty or df.index[-1] != now.floor("15min") - pd.Timedelta(minutes=15):
        return {}
    tp = (df["high"] + df["low"] + df["close"]) / 3
    vwap = float((tp * df["volume"]).sum() / max(df["volume"].sum(), 1))
    cl = df["close"].values
    tr = "UP" if len(cl) >= 3 and cl[-1] > cl[-2] > cl[-3] else "DOWN" if len(cl) >= 3 and cl[-1] < cl[-2] < cl[-3] else "FLAT"
    out = {"close15": float(cl[-1]), "vwap": round(vwap, 2), "trend15": tr}
    try:
        if not c.get("_need5"):
            raise RuntimeError("lazy")         # Angel load குறைக்க — A/B/C/H pass ஆனா மட்டும் fetch
        d5 = ag.candles("NSE", c["ul_token"], "FIVE_MINUTE", t0, now)
        d5 = d5[d5.index + pd.Timedelta(minutes=5) <= now] if not d5.empty else d5
        if len(d5) and d5.index[-1] == now.floor("5min") - pd.Timedelta(minutes=5):
            out["close5"] = float(d5["close"].iloc[-1])
            c5_ = d5["close"].values
            out["drift6"] = float(c5_[-1] - c5_[-6]) if len(c5_) >= 6 else float(c5_[-1] - c5_[0])
            if float(d5["volume"].sum() or 0) > 0:
                tp5 = (d5["high"] + d5["low"] + d5["close"]) / 3
                out["vwap5"] = round(float((tp5 * d5["volume"]).sum() / d5["volume"].sum()), 2)
            v5 = d5["volume"].values
            sma = v5[-21:-1].mean() if len(v5) > 5 else 0
            out["stock_vol_ok"] = bool(sma and v5[-1] > sma and int((v5[-3:] > sma).sum()) >= 2)
    except Exception:
        pass
    return out


def nifty_d20(ag, now):
    """NIFTY முந்தைய நாள் close vs 20-நாள் SMA (client: NIFTY-D20, D-1 daily)."""
    key = str(now.date())
    if ST.get("_nd20", (None,))[0] == key:
        return ST["_nd20"][1]
    try:
        df = ag.candles("NSE", "99926000", "ONE_DAY", now - pd.Timedelta(days=60), now.normalize() - pd.Timedelta(minutes=1))
        cl = df["close"].values
        val = ("UP" if cl[-1] > cl[-20:].mean() else "DOWN") if len(cl) >= 20 else None
    except Exception:
        val = None
    if val is not None:
        ST["_nd20"] = (key, val)
    return val


def classic_eval(c, df, oi_raw, ul, q, now, nd20):
    """GU CLASSIC 5 checks (ஒரே completed 5-min candle-ல் எல்லாம்)."""
    o, h, l, cl, v = (df[k].values for k in ("open", "high", "low", "close", "volume"))
    K = CLASSIC
    ce = c["side"] == "CE"
    out = {}
    peak = max(oi_raw) if oi_raw else 0
    drop = (peak - oi_raw[-1]) / peak * 100 if peak else 0
    n = K["oi_falling_bars"]
    falling = len(oi_raw) > n and all(oi_raw[-k] < oi_raw[-k - 1] for k in range(1, n + 1))
    # v147: far (monthly, ≥15 days) contracts unwind OI much slower than near-expiry ones — GU won Nov 3–11 on near contracts.
    # Since the Nov expiry every watched contract is Dec (23 days) and A / C almost never passed. Thresholds now scale with expiry.
    far = c.get("dte", 0) >= 15
    try:
        from .autopilot import level as _apl
        apl = _apl("GU")                     # v152: 🤖 autopilot loosens one step per day with no setup (max 3)
    except Exception:
        apl = 0
    need_drop = max(3.5 if far else 5.0, (5.0 if far else K["oi_drop"] - K.get("oi_tol", 0)) - 1.0 * apl)   # 0.9.2: 8 % − 1 % tolerance
    out[f"A · OI unwind ≥{need_drop:g}% + falling"] = bool(drop >= need_drop and falling)
    sma = v[-K["vol_sma"]:].mean() if len(v) >= K["vol_sma"] else v.mean()
    out["B · Volume (2 of 3 > SMA20)"] = bool(sma and v[-1] > sma and int((v[-3:] > sma).sum()) >= K["vol_min_of_last3"]
                                             and ul.get("stock_vol_ok", True))
    atr14 = _atr(h[:-1], l[:-1], cl[:-1], 14)
    cons = False
    for m in range(min(K["consol_max"], len(h) - 1), K["consol_min"] - 1, -1):
        if atr14 and (h[-m - 1:-1].max() - l[-m - 1:-1].min()) <= ((1.5 if far else K["consol_atr"]) + 0.25 * apl) * atr14:
            cons = True
            break
    out[f"C · Quiet base (4–12 bars ≤{(1.5 if far else 1) + 0.25 * apl:g} ATR)"] = cons
    out["H · Premium jump (range ≥2 ticks, volume)"] = bool((h[-1] - l[-1]) >= 0.05 * K["min_range_ticks"] - 1e-9
                                                          and int((v[-6:] == 0).sum()) <= K["max_zero_vol"] and cl[-1] > o[-1])
    # ── v208 · 0.9.2 gates ──
    spot = ul.get("close5") or ul.get("close15")
    edge = c.get("edge")
    ap = c.get("atr_pct")
    lim = max(K["zone_min"], min(K["zone_k"] * ap, K["zone_max"])) if ap else K["zone_min"]
    gap = ((edge - spot) / spot * 100 if ce else (spot - edge) / spot * 100) if (spot and edge) else None   # + = still approaching, − = past
    out[f"Zone · stock edge-க்கு ≤{lim:.1f}% (gap {gap:+.2f}%)" if gap is not None else "Zone · stock price இல்லை"] = bool(gap is not None and abs(gap) <= lim + 1e-9)
    vw = ul.get("vwap5") or ul.get("vwap")
    f1 = bool(spot and vw and ((spot > vw) if ce else (spot < vw)))
    dr = ul.get("drift6")
    f2 = bool(dr is not None and ((dr > 0) if ce else (dr < 0)))
    out[f"Direction · {'VWAP மேல' if ce else 'VWAP கீழ'} அல்லது 25-min {'ஏற்றம்' if ce else 'இறக்கம்'}"] = f1 or f2
    if oi_raw and len(oi_raw) <= len(cl) + 2:
        pi = max(range(len(oi_raw)), key=lambda i: (oi_raw[i], -i))
        j = len(cl) - (len(oi_raw) - pi)
        out["Unwind · premium OI-peak-க்கு அப்புறம் ஏறியது"] = bool(0 <= j < len(cl) and cl[-1] >= cl[j] + K["unwind_ticks"] * K["tick"] - 1e-9)
    lot_ = max(1, int(c.get("lot") or 1))
    vl = v[-K["liq_bars"]:]
    out[f"Liquidity · 20 bars avg ≥{K['liq_min_lots']:g} lots"] = bool(len(vl) and vl.mean() / lot_ >= K["liq_min_lots"]
                                                                      and int((vl == 0).sum()) <= K["liq_zero_max"])
    info = {"NIFTY-D20 trend (info)": (nd20 == ("UP" if ce else "DOWN")) if nd20 else None,
            "Stock 5m close zone-ஐ தாண்டியது (info)": bool(spot and edge and ((spot > edge) if ce else (spot < edge)))}
    try:                                   # v124: TODAY's market must agree too. GU won Nov 4–11 (market rising) and lost after Nov 11
        from .calls import MARKET as _MK, breadth_now as _bn      # (same rules, falling market — every call was CE). Live check added.
        np_ = _MK.get("nifty_pct")
        b_ = _bn()
        live_ok = True
        if np_ is not None:
            live_ok = np_ >= -0.15 if ce else np_ <= 0.15
        if live_ok and b_:
            live_ok = (b_[0] >= b_[1] * 0.8) if ce else (b_[1] >= b_[0] * 0.8)
        out["NIFTY + breadth today with the side"] = bool(live_ok)
    except Exception:
        pass
    mins = now.hour * 60 + now.minute
    out["Time 9:30–3:15"] = K["window"][0] <= mins <= K["window"][1]
    out["Expiry ≥4 days · OI ≥50 lots"] = bool(c.get("dte", 0) >= K["min_dte"] and c.get("oi", 0) >= K["min_oi_lots"] * c["lot"])
    d = (q or {}).get("depth") or {}
    ask = _f(((d.get("sell") or [{}])[0] or {}).get("price"))
    entry = r05(ask or float(cl[-1]))
    ok = all(out.values())
    core = [out[k] for k in out if k[:1] in ("A", "B", "C", "H")]
    must = [v for k, v in out.items() if k[:1] not in ("A", "B", "C", "H")]
    core_n = sum(core)
    lite = (not ok) and all(must) and drop >= max(2.0, (3.0 if far else K["lite_drop"]) - 0.5 * apl) and core_n >= K["lite_core"]
    return {"checks": out, "info": info, "zone_gap": None if gap is None else round(gap, 2), "zone_lim": round(lim, 2), "ok": ok, "lite": lite, "core_n": core_n, "drop": round(drop, 1), "strong": drop >= K["oi_strong"], "entry": entry,
            "sl": r05(entry * (1 - K["sl_cap"])), "targets": [r05(entry * (1 + x)) for x in K["targets"]],
            "ul_sl": (c["zone"][0] if ce else c["zone"][1]) if c.get("zone") else None}


# ---------------- 6/8/9 evaluate one contract
def evaluate(ag, c, now, ul, q, regime):
    t0 = now.normalize() + pd.Timedelta(hours=9, minutes=15)
    df = ag.candles(c["exch"], c["token"], "FIVE_MINUTE", t0, now)
    if not df.empty:
        df = df[df.index + pd.Timedelta(minutes=5) <= now]
    ev = {"A": False, "B": False, "C": False, "H": False, "armed": False, "trigger": None, "hard": {}, "score": 0, "tier": "—"}
    if len(df) < 8 or df.index[-1] != now.floor("5min") - pd.Timedelta(minutes=5):
        ev["note"] = "Trade இல்லை / போதுமான 5-min bars இல்லை"
        return ev
    o, h, l, cl, v = (df[k].values for k in ("open", "high", "low", "close", "volume"))
    oi_raw = _oi(ag, c, t0, now)
    oi = oi_metrics(oi_raw, cl)
    ev["oi"] = oi
    try:
        ev["classic"] = classic_eval(c, df, oi_raw, ul, q, now, ST.get("_nd20_val"))
        ck = ev["classic"]["checks"]
        core_ok = sum(1 for k_, v in ck.items() if k_[:1] in ("A", "B", "C", "H") and v)
        if (core_ok >= CLASSIC["lite_core"] and ev["classic"].get("drop", 0) >= CLASSIC["lite_drop"]) and "close5" not in ul:
            c["_need5"] = True
            try:
                ul2 = stock_ctx(ag, c, now) or ul
            finally:
                c["_need5"] = False
            ev["classic"] = classic_eval(c, df, oi_raw, ul2, q, now, ST.get("_nd20_val"))
    except Exception as e:
        ev["classic"] = {"ok": False, "checks": {}, "err": str(e)}
    ev["A"] = bool(oi.get("ok") and oi["drop"] >= CFG["oi_drop"])
    base_v = v[3:-1] if len(v) > 8 else v[:-1]           # காலை முதல் 3 bars (opening spike) baseline-ல் சேர்க்க வேண்டாம்
    avg20 = base_v[-20:].mean() if len(base_v) else 0
    med20 = float(np.median(base_v[-20:])) if len(base_v) else 0
    rv = float(v[-1] / avg20) if avg20 else 0
    rising = len(v) >= 9 and v[-9:-3].mean() > 0 and v[-3:].mean() >= 1.3 * v[-9:-3].mean()
    ev["B"] = bool(rising or int((v[-3:] > 1.2 * med20).sum()) >= 2)
    base_h, base_l = float(h[-7:-1].max()), float(l[-7:-1].min())
    atr14 = _atr(h, l, cl, 14)
    rng6 = base_h - base_l
    prior = (h[-19:-7].max() - l[-19:-7].min()) if len(h) >= 19 else rng6
    ev["C"] = bool(atr14 and (rng6 <= 1.5 * atr14 or (prior and rng6 / prior <= 0.6)))
    ev["H"] = bool((v[-7:] > 0).all() and avg20 > 0 and (cl > 0).all())
    ev["armed"] = ev["A"] and (ev["B"] + ev["C"] + ev["H"]) >= 2      # OI unwind கட்டாயம் + மீதி 3-ல் 2
    mid = (base_h + base_l) / 2
    body = abs(cl[-1] - o[-1]) / max(h[-1] - l[-1], 1e-9)
    rejections = int(((h[-13:-1] > base_h) & (cl[-13:-1] < base_h)).sum())
    if cl[-1] > base_h and v[-1] > avg20:
        ev["trigger"] = "PREMIUM BREAKOUT"
    elif l[-1] < base_l and cl[-1] > mid and v[-1] > avg20 * 0.8:
        ev["trigger"] = "SHAKEOUT-RECLAIM"
    ev.update(rv=round(rv, 2), cons_high=round(base_h, 2), cons_low=round(base_l, 2), ltp=round(float(cl[-1]), 2),
              compression=round(rng6 / prior, 2) if prior else None, body=round(float(body), 2), rejections=rejections)
    ce = c["side"] == "CE"
    ulc = ul.get("close15")
    ul_break = bool(ulc and ((ulc > c["edge"] and ulc > ul["vwap"]) if ce else (ulc < c["edge"] and ulc < ul["vwap"])))
    ev["ul_break"] = ul_break
    d = (q or {}).get("depth") or {}
    bid = _f(((d.get("buy") or [{}])[0] or {}).get("price"))
    ask = _f(((d.get("sell") or [{}])[0] or {}).get("price"))
    spread = (ask - bid) / ((ask + bid) / 2) * 100 if bid and ask else 99
    entry = r05(ask or ev["ltp"])
    sl = r05(base_l if ev["trigger"] == "PREMIUM BREAKOUT" else min(base_l, float(l[-1])))
    risk = round((entry - sl) * c["lot"] + CFG["charges"]) if entry > sl else 10 ** 9
    ev.update(entry=entry, sl=sl, risk=risk, spread=round(spread, 2))
    gk = c.get("greeks") or {}
    stc = (c.get("structure") or {}).get("trend")
    bos = (c.get("structure") or {}).get("bos")
    daily_ok = (stc == "BULL" or bos == "BOS-UP") if ce else (stc == "BEAR" or bos == "BOS-DOWN")
    common = 12 * c.get("zone_rank", 0) / 100 + (8 if (stc == "BULL" and ce) or (stc == "BEAR" and not ce) else 3 if stc == "SIDEWAYS" else 0)
    if oi.get("ok"):
        common += 12 * min(oi["drop"] / 12, 1) + (4 if oi["chg15"] < 0 else 0) + (4 if oi.get("accel") else 0)
    common += 8 * min(rv / 2, 1) + (7 if spread <= 2 else 4 if spread <= 4 else 0)
    vw_ok = bool(ulc) and ((ulc > ul["vwap"]) if ce else (ulc < ul["vwap"]))
    common += (8 if vw_ok else 0) + (7 if ul.get("trend15") == ("UP" if ce else "DOWN") else 0)
    common += (8 if ev["trigger"] else 0) + (4 if body >= 0.5 else 0) + (3 if rejections < 2 else 0)
    rg = (regime or {}).get("trend")
    common += 5 if (rg == "TRENDING UP" and ce) or (rg == "TRENDING DOWN" and not ce) else 2 if rg in ("RANGE-BOUND", None) else 0
    th = gk.get("theta_pct") if gk.get("theta_pct") is not None else 99
    iv_ = gk.get("iv") or 0
    dl = gk.get("delta") or 0
    mins = now.hour * 60 + now.minute
    ev["by_engine"] = {}
    for eng in (c.get("engines") or {}):
        E = ENG[eng]
        hard = {"Fresh data": _fresh(q, now), "Underlying breakout": ul_break,
                "Liquidity": spread <= CFG["max_spread_pct"] and c["oi"] >= 50 * c["lot"],
                "Expiry": c["dte"] >= E["min_dte"], "Risk ≤ cap": risk <= CFG["risk_cap"],
                "Data sane": bool(bid <= ask and entry > 0 and sl > 0),
                "Entry window": E["window"][0] <= mins <= E["window"][1]}
        if eng == "HOLDING":
            hard["Daily structure"] = bool(daily_ok)
            hard["Theta ≤6%/day"] = th <= E["theta"]
        sc = common + 4 + (3 if th <= E["theta"] else 0) + (3 if 0 < iv_ < 60 else 0)
        if not (E["delta"][0] <= dl <= E["delta"][1]):
            sc -= 3
        sc = int(round(max(0, min(sc, 100))))
        ok = all(hard.values())
        tier = "—"
        if ev["armed"] and ev["trigger"]:
            tier = "PRO ENTRY" if ok and sc >= CFG["pro"] else "STRONG WATCHLIST" if sc >= CFG["strong"] else "WATCHLIST"
        ev["by_engine"][eng] = {"score": sc, "hard": hard, "hard_ok": ok, "tier": tier}
    best = max(ev["by_engine"].values(), key=lambda x: x["score"]) if ev["by_engine"] else {"score": 0, "hard": {}, "tier": "—", "hard_ok": False}
    ev.update(score=best["score"], hard=best["hard"], hard_ok=best["hard_ok"], tier=best["tier"])
    return ev


# ---------------- main cycle
def run(ag, inst, C, ltp_of, now, regime, sl_today=0):
    day = str(now.date())
    mins = now.hour * 60 + now.minute
    if ST["day"] != day:
        ST.update(day=day, sel={}, zones=[], contracts=[], signals={}, armed={}, entries=0, cool={}, sel_try=0)   # v136: sel_try reset daily
    ST["regime"] = regime
    slot = "13:15" if mins >= 13 * 60 + 15 else "09:20" if mins >= 9 * 60 + 20 else None
    health = {"api_fail": 0, "stale": 0, "checked": 0, "sl_today":sl_today}
    t_start = pd.Timestamp.now()
    if slot and needs_selection(now, len(C.get("bars") or {})):
        try:
            zl, cons = select(ag, inst, C, ltp_of, now, regime)
        except Exception as e:
            zl, cons = [], []
            health["sel_err"] = str(e)[:120]
        ST["sel_try"] = ST.get("sel_try", 0) + (0 if cons else 1)
        ST["retry_sel"] = not cons
        ST["coverage"] = len(C.get("bars") or {})
        ST["sel"][slot] = now.strftime("%H:%M")
        ST["zones"] = zl
        keep = {x["contract"]: x for x in ST["contracts"]}
        for x in cons:
            keep[x["contract"]] = {**keep.get(x["contract"], {}), **x}
        ST["contracts"] = sorted(keep.values(), key=lambda x: -(x["zone_rank"] + x["strike_rank"]))[:CFG["max_contracts"]]
    ST["_nd20_val"] = nifty_d20(ag, now) if ST["contracts"] else None
    ST["last_run"] = now.strftime("%H:%M")
    toks = {}
    for c in ST["contracts"]:
        toks.setdefault(c["exch"], []).append(c["token"])
    qs = ag.quotes(toks) if toks else {}
    ctx = {}
    for c in ST["contracts"]:
        q = qs.get(c["token"]) or qs.get(str(c["token"])) or {}
        if not _fresh(q, now) or _f(q.get("ltp")) <= 0:
            health["stale"] += 1
            c["eval"] = {"note": "Fresh option quote pending", "tier": "—"}
            continue
        if c["symbol"] not in ctx:
            try:
                ctx[c["symbol"]] = stock_ctx(ag, c, now)
            except Exception:
                ctx[c["symbol"]] = {}
                health["api_fail"] += 1
        try:
            c["eval"] = evaluate(ag, c, now, ctx[c["symbol"]], q, regime)
        except Exception as e:
            c["eval"] = {"note": f"error: {e}", "tier": "—"}
            health["api_fail"] += 1
        health["checked"] += 1
        ev = c["eval"]
        key = f"{day}|{c['contract']}"
        cl_ = ev.get("classic") or {}
        if cl_.get("ok") or cl_.get("lite"):
            try:
                from .calls import add_gu_classic
                add_gu_classic(c, cl_, now, CLASSIC, lite=not cl_.get("ok"))
            except Exception as e:
                health.setdefault("classic_err", str(e))
        if ev.get("armed"):
            ST["armed"].setdefault(key, now.strftime("%H:%M"))
        a_at = ST["armed"].get(key)
        if a_at and not ev.get("trigger"):
            age = (now - pd.Timestamp(f"{day} {a_at}")).total_seconds() / 60
            ev["armed_status"] = "EXPIRED" if age > CFG["armed_expiry_min"] else f"ARMED {a_at}"
        if not (ev.get("armed") and ev.get("trigger")):
            continue
        # ஒரே contract-க்கு இரண்டு engine-ம் qualify ஆனால் — அதிக score உள்ள engine முதலில்
        engs = sorted((ev.get("by_engine") or {}).items(), key=lambda kv: -kv[1]["score"])
        for eng, be in engs:
            skey = f"{key}|{eng}"
            if skey in ST["signals"]:
                continue
            tier, block = be["tier"], None
            if tier == "PRO ENTRY":
                same = [s_ for s_ in ST["signals"].values() if s_["symbol"] == c["symbol"] and s_["tier"] == "PRO ENTRY"]
                last = ST["cool"].get(c["symbol"])
                if any(s_["contract"] == c["contract"] for s_ in same):
                    block = "Duplicate exposure (மற்ற engine-ல் ஏற்கனவே ENTRY)"
                elif ST["entries"] >= CFG["max_entries_day"]:
                    block = "இன்றைய max ENTRY (3) அடைந்தது"
                # Keep evaluating after losing signals. Position, stop, cooldown and
                # duplicate checks remain in force. Loss count is visible in diagnostics.
                elif any(s_["side"] != c["side"] for s_ in same):
                    block = "முரண்பாடான CE/PE"
                elif last and (now - pd.Timestamp(f"{day} {last}")).total_seconds() / 60 < CFG["stock_cooldown_min"]:
                    block = "Stock cooldown"
                if block:
                    tier = "STRONG WATCHLIST"
                else:
                    ST["entries"] += 1
                    ST["cool"][c["symbol"]] = now.strftime("%H:%M")
            if tier == "WATCHLIST" and any(k_.startswith(key) for k_ in ST["signals"]):
                continue
            e = ev["entry"]
            tgs = [r05(e * (1 + x)) for x in ENG[eng]["targets"]]
            sig = {**{k: c[k] for k in ("symbol", "side", "setup", "contract", "token", "exch", "strike",
                                        "expiry", "dte", "lot", "zone", "edge", "ul_token")},
                   "engine": eng, "pick": c["engines"][eng]["pick"],
                   "id": f"GU-{eng[0]}-{day.replace('-', '')}-{len(ST['signals'])+1:03d}",
                   "time": now.strftime("%H:%M"), "tier": tier, "block": block, "score": be["score"], "hard": be["hard"],
                   "trigger": ev["trigger"], "entry": e, "entry_zone": [r05(e * 0.98), r05(e * 1.02)], "sl": ev["sl"],
                   "targets": tgs, "risk": ev["risk"], "oi": ev.get("oi"), "rv": ev["rv"], "greeks": c.get("greeks"),
                   "ul_close": ctx[c["symbol"]].get("close15")}
            ST["signals"][skey] = sig
            if tier in ("PRO ENTRY", "STRONG WATCHLIST"):
                head = f"🔥 {sig['symbol']} {sig['strike']:g} {sig['side']} – {eng} " + ("CALL" if tier == "PRO ENTRY" else "STRONG WATCHLIST")
                tg("🚀 GAMMA-UNWIND V3 PRO\n\n" + head +
                   f"\n\nEntry Zone: ₹{sig['entry_zone'][0]}–₹{sig['entry_zone'][1]}\n" +
                   "".join(f"🎯 T{i+1}: ₹{t}\n" for i, t in enumerate(tgs)) +
                   f"\n🛑 Must Follow SL: ₹{sig['sl']}\n\nOI Unwind: {(sig['oi'] or {}).get('drop', '–')}%\n"
                   f"Relative Volume: {sig['rv']}x\nPro Score: {sig['score']}/100\nTrigger: {sig['trigger']} @ {sig['time']}\n"
                   f"Risk: High Risk – 1 Lot (≈₹{sig['risk']})\nExpiry: {sig['expiry']}\n" +
                   (f"⚠ {block}\n" if block else "") + "\nAlert only · not advice · ID " + sig["id"], skey)
    health["seconds"] = round((pd.Timestamp.now() - t_start).total_seconds())
    health["time"] = now.strftime("%H:%M")
    ST["health"] = health
    ST["last"] = now.strftime("%H:%M")
    health["total"] = health["checked"] + health["stale"]
    if health["stale"] > max(3, health["total"] // 2):
        tg(f"⚠ GAMMA-UNWIND data quality warning: {health['stale']}/{health['total']} quotes stale", f"dq|{day}|{now:%H}")
    # V7 GU DAILY: 10:30 வரை ALERT / LITE இல்லைன்னா — watch list-ல் best (stock zone break + NIFTY + time + expiry ✓, மொத்தம் ≥5/8) → 1 daily pick
    try:
        from .calls import STORE as _S
        today_gu = [x for x in _S.load()["calls"].values() if x["date"] == day and x["kind"] == "GU-CLASSIC"]
        if mins >= 10 * 60 + 30 and len(today_gu) < 2 and not any((x.get("gu") or {}).get("daily") for x in today_gu):
            best = None
            for c in ST["contracts"]:
                cl_ = (c.get("eval") or {}).get("classic") or {}
                ck = cl_.get("checks") or {}
                if not ck or not all(v for k_, v in ck.items() if k_[:1] not in ("A", "B", "C", "H")):
                    continue
                n_ = sum(ck.values())
                if n_ >= 5 and (best is None or (n_, cl_.get("drop", 0)) > best[0]):
                    best = ((n_, cl_.get("drop", 0)), c, cl_)
            if best:
                from .calls import add_gu_classic
                best[2]["core_n"] = sum(1 for k_, v in best[2]["checks"].items() if k_[:1] in ("A", "B", "C", "H") and v)
                if add_gu_classic(best[1], best[2], now, dict(CLASSIC, lite_max=9), lite=True):
                    for x in _S.load()["calls"].values():
                        if x["date"] == day and x["kind"] == "GU-CLASSIC" and x["symbol"] == best[1]["symbol"]:
                            x.setdefault("gu", {})["daily"] = True
                            x["source_label"] = "GU Daily pick"
                            _S.dirty = True
    except Exception as e:
        health["daily_err"] = str(e)[:100]
    return snapshot()


def snapshot():
    sigs = sorted(ST["signals"].values(), key=lambda s: s["time"], reverse=True)
    cons = ST["contracts"]
    lead = sorted([c for c in cons if ((c.get("eval") or {}).get("oi") or {}).get("ok")],
                  key=lambda c: -c["eval"]["oi"]["drop"])[:10]
    why = {k: 0 for k in ("A", "B", "C", "H", "armed", "trigger", "stock")}
    for c in cons:
        e = c.get("eval") or {}
        for k in ("A", "B", "C", "H"):
            why[k] += bool(e.get(k))
        why["armed"] += bool(e.get("armed"))
        why["trigger"] += bool(e.get("trigger"))
        why["stock"] += bool(e.get("ul_break"))
    why["total"] = len(cons)
    why["classic"] = sum(1 for c in cons if ((c.get("eval") or {}).get("classic") or {}).get("ok"))
    return {"why": why, "day": ST["day"], "selected": ST["sel"], "last": ST["last"], "zones": ST["zones"], "contracts": cons,
            "signals": sigs, "armed": [c for c in cons if (c.get("eval") or {}).get("armed")],
            "oi_leaders": lead, "health": ST["health"], "regime": ST["regime"], "entries": ST["entries"], "cfg": CFG,
            "classic_cfg": CLASSIC, "nifty_d20": ST.get("_nd20_val"), "last_run": ST.get("last_run"), "n_contracts": len(ST["contracts"]),
            "sel_times": ST.get("sel")}
