"""🕸 KRT SPIDER — HISTORICAL INTELLIGENCE V3 (v186)

Real daily candles only (Angel, up to ~5 years; split-adjusted as Angel serves them). Nothing here is hard-coded or invented:
  • zones   = swing highs / lows clustered within 0.5 × ATR(20) → every VISIT to a zone counts once (candles of the same visit are not
              re-counted): support visits → BOUNCE (closed back up within 3 days, no close below) or BREAK; resistance → REJECTION or BREAKOUT;
              a break that closes back inside within 3 days = FALSE break. After every visit: max favourable / adverse move in 10 sessions
              and the days it took to move 1 × ATR.
  • target probability = past visits of the SAME zone with the SAME stop rule: for every target, did price reach it before the stop
              inside the holding window (20 sessions)? hit / failed / unresolved shown with the sample size. < 8 visits = LOW SAMPLE.
  • indicators, structure, smart-money proxies and the 100-point score are confirmations — a ranking, not a win probability.
"""
import numpy as np
import pandas as pd

HOLD = 20
LOW_N = 8
PERIODS = (("30 நாள்", 21), ("90 நாள்", 63), ("6 மாதம்", 126), ("1 வருடம்", 252), ("3 வருடம்", 756), ("5 வருடம்", 1260))


def _atr(d, n=20):
    h, l, c = d["high"], d["low"], d["close"]
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    return tr.rolling(n, min_periods=5).mean()


def _ema(s, n):
    return s.ewm(span=n, adjust=False).mean()


def _rsi(c, n=14):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def _r(x, k=2):
    try:
        return round(float(x), k)
    except Exception:
        return None


def swings(d, k=3):
    H, L = d["high"].values, d["low"].values
    hi, lo = [], []
    for i in range(k, len(d) - k):
        if H[i] >= H[i - k:i + k + 1].max():
            hi.append(i)
        if L[i] <= L[i - k:i + k + 1].min():
            lo.append(i)
    return hi, lo


def zones(d, a):
    hi, lo = swings(d)
    pts = sorted([float(d["high"].iloc[i]) for i in hi] + [float(d["low"].iloc[i]) for i in lo])
    Z = []
    for p in pts:
        if Z and p - Z[-1]["hi"] <= 0.5 * a and p - Z[-1]["lo"] <= 0.8 * a:     # v194: width cap — no more 2,700-pt chain zones
            Z[-1]["hi"] = max(Z[-1]["hi"], p)
            Z[-1]["piv"] += 1
        else:
            Z.append({"lo": p, "hi": p, "piv": 1})
    for z in Z:
        z["lo"] -= 0.15 * a
        z["hi"] += 0.15 * a
        z["mid"] = (z["lo"] + z["hi"]) / 2
    return Z


def visits(d, z, a):
    """every separate visit to zone z (from above = support test · from below = resistance test) with its outcome + after-move."""
    C, H, L, T = d["close"].values, d["high"].values, d["low"].values, d.index
    n, i, out = len(d), 1, []
    while i < n:
        prev = C[i - 1]
        sup = prev > z["hi"] and L[i] <= z["hi"]
        res = prev < z["lo"] and H[i] >= z["lo"]
        if not (sup or res):
            i += 1
            continue
        res_ = "BOUNCE" if sup else "REJECT"
        j_end = min(n - 1, i + 3)
        for j in range(i, j_end + 1):
            if (sup and C[j] < z["lo"] - 0.25 * a) or (res and C[j] > z["hi"] + 0.25 * a):
                res_ = "BREAK"
                j_end = j
                break
        e = {"i": i, "j": j_end, "date": str(T[i].date()), "kind": "support" if sup else "resistance", "result": res_, "px": _r(C[i])}
        k10 = min(n - 1, j_end + 10)
        seg_h, seg_l = H[i:k10 + 1].max(), L[i:k10 + 1].min()
        ref = z["hi"] if sup else z["lo"]
        e["mfe"] = _r((seg_h / ref - 1) * 100 if (sup and res_ == "BOUNCE") or (res and res_ == "BREAK") else (1 - seg_l / ref) * 100)
        e["mae"] = _r((1 - seg_l / ref) * 100 if (sup and res_ == "BOUNCE") or (res and res_ == "BREAK") else (seg_h / ref - 1) * 100)
        up_dir = (sup and res_ == "BOUNCE") or (res and res_ == "BREAK")
        days = None
        for j in range(i, k10 + 1):
            if (up_dir and H[j] >= ref + a) or (not up_dir and L[j] <= ref - a):
                days = j - i
                break
        e["days_1atr"] = days
        if res_ == "BREAK":
            e["false"] = bool(any((C[x] > z["lo"]) if sup else (C[x] < z["hi"]) for x in range(j_end + 1, min(n, j_end + 4))))
        out.append(e)
        i = j_end + 2
    return out


def zone_stats(d, z, a, px):
    V = visits(d, z, a)
    sup = [v for v in V if v["kind"] == "support"]
    res = [v for v in V if v["kind"] == "resistance"]
    brk = [v for v in V if v["result"] == "BREAK"]
    bounce = [v for v in sup if v["result"] == "BOUNCE"]
    reject = [v for v in res if v["result"] == "REJECT"]
    good = bounce + reject
    role = "RESISTANCE" if z["lo"] > px else "SUPPORT" if z["hi"] < px else "INSIDE"
    held = len(bounce) + len(reject)
    return {"lo": _r(z["lo"]), "hi": _r(z["hi"]), "mid": _r(z["mid"]), "role": role, "touch": len(V), "bounce": len(bounce), "reject": len(reject),
            "brk": len(brk), "brk_ok": sum(1 for v in brk if not v.get("false")), "false_brk": sum(1 for v in brk if v.get("false")),
            "held_pct": round(held / len(V) * 100) if V else None, "sup_n": len(sup), "res_n": len(res),
            "bounce_pct": round(len(bounce) / len(sup) * 100) if sup else None, "reject_pct": round(len(reject) / len(res) * 100) if res else None,
            "avg_up": _r(np.mean([v["mfe"] for v in bounce])) if bounce else None,
            "avg_dn": _r(np.mean([v["mfe"] for v in reject])) if reject else None,
            "max_fav": _r(max([v["mfe"] for v in good])) if good else None, "max_adv": _r(max([v["mae"] for v in good])) if good else None,
            "avg_days": _r(np.mean([v["days_1atr"] for v in good if v["days_1atr"] is not None]), 1) if any(v["days_1atr"] is not None for v in good) else None,
            "last": V[-1]["date"] if V else None, "dist": _r((z["mid"] - px) / px * 100), "visits": V,
            "low_sample": len(V) < LOW_N,
            # v192 what happened AFTER the zone broke (for the Jackpot / Danger lines)
            "up_brk_n": len([v for v in res if v["result"] == "BREAK"]), "up_brk_ok": len([v for v in res if v["result"] == "BREAK" and not v.get("false")]),
            "up_brk_avg": _r(np.mean([v["mfe"] for v in res if v["result"] == "BREAK"])) if any(v["result"] == "BREAK" for v in res) else None,
            "dn_brk_n": len([v for v in sup if v["result"] == "BREAK"]), "dn_brk_ok": len([v for v in sup if v["result"] == "BREAK" and not v.get("false")]),
            "dn_brk_avg": _r(np.mean([v["mfe"] for v in sup if v["result"] == "BREAK"])) if any(v["result"] == "BREAK" for v in sup) else None,
            "brk_dates": [v["date"] for v in V if v["result"] == "BREAK"][-6:]}


def key_lines(Z, px):
    """🚀 JACKPOT LINE = nearest historical resistance above price · ⚠ DANGER LINE = nearest historical support below price, each with what
    price did in the past AFTER a daily close beyond it (follow-through count / avg move within 10 sessions). Real visits only."""
    above = sorted([z for z in Z if z["lo"] > px and z["touch"] >= 2], key=lambda z: z["lo"])
    below = sorted([z for z in Z if z["hi"] < px and z["touch"] >= 2], key=lambda z: -z["hi"])
    out = {}
    if above:
        z = above[0]
        n, ok, av = z["up_brk_n"], z["up_brk_ok"], z["up_brk_avg"]
        lvl = z["hi"]
        txt = (f"₹{lvl:,.2f} மேல daily close ஆனா — முன்னாடி {n} முறை உடைஞ்சதுல {ok} முறை மேல தொடர்ந்தது" + (f" (10 நாள்ல சராசரி +{av}% ≈ {lvl * av / 100:,.1f} pts)" if av else "")
               if n else f"₹{lvl:,.2f} — இதுவரை உடைக்கல; {z['reject']} முறை திருப்பி அனுப்பியது. உடைஞ்சா புது ஏற்றம் வரலாம் (history இல்லை)")
        out["jackpot"] = {"level": lvl, "lo": z["lo"], "hi": z["hi"], "n": n, "ok": ok, "avg": av, "touch": z["touch"], "reject": z["reject"],
                          "dates": z.get("brk_dates"), "dist": _r((lvl - px) / px * 100), "low_sample": n < 3, "text": txt}
    if below:
        z = below[0]
        n, ok, av = z["dn_brk_n"], z["dn_brk_ok"], z["dn_brk_avg"]
        lvl = z["lo"]
        txt = (f"₹{lvl:,.2f} கீழ daily close ஆனா — முன்னாடி {n} முறை உடைஞ்சதுல {ok} முறை கீழ தொடர்ந்தது" + (f" (10 நாள்ல சராசரி −{av}% ≈ {lvl * av / 100:,.1f} pts)" if av else "")
               if n else f"₹{lvl:,.2f} — இதுவரை உடையல; {z['bounce']} முறை bounce. உடைஞ்சா பெரிய இறக்கம் வரலாம் (history இல்லை)")
        out["danger"] = {"level": lvl, "lo": z["lo"], "hi": z["hi"], "n": n, "ok": ok, "avg": av, "touch": z["touch"], "bounce": z["bounce"],
                         "dates": z.get("brk_dates"), "dist": _r((px - lvl) / px * 100), "low_sample": n < 3, "text": txt}
    for k_ in ("jackpot", "danger"):                    # v194: plain-language level history (sample size + what happened)
        if k_ in out:
            o = out[k_]
            z = above[0] if k_ == "jackpot" else below[0]
            ub, uo, db, do = z.get("up_brk_n", 0), z.get("up_brk_ok", 0), z.get("dn_brk_n", 0), z.get("dn_brk_ok", 0)
            o["plain"] = [f"இந்த level-ஐ {z['touch']} முறை தொட்டிருக்கு",
                          f"மேல உடைச்சது {ub} முறை → {uo} முறை தொடர்ந்தது, {ub - uo} முறை fail" + (f" (சராசரி +{z.get('up_brk_avg')}%)" if z.get("up_brk_avg") else ""),
                          f"கீழ உடைச்சது {db} முறை → {do} முறை தொடர்ந்தது, {db - do} முறை fail" + (f" (சராசரி −{z.get('dn_brk_avg')}%)" if z.get("dn_brk_avg") else ""),
                          f"திருப்பி அனுப்பியது {z.get('reject', 0)} · bounce {z.get('bounce', 0)}",
                          "⚠ sample குறைவு (< 3) — நம்பிக்கை குறைவு" if (ub if k_ == "jackpot" else db) < 3 else f"sample {ub if k_ == 'jackpot' else db} breaks · 10 நாள் window"]
    return out


def target_prob(d, z, side, targets, stop, hold=HOLD, mode="bounce"):
    """past events of this zone with the same rule, entered at the event close, targets / stop at the same % distance from the zone edge:
    mode bounce = support visits that closed above the zone low (CE) / resistance visits that closed below the zone high (PE);
    mode break  = resistance visits that broke out (CE, entry = breakout close) / support visits that broke down (PE).
    hit = target before stop inside `hold` sessions · fail = stop first · unresolved = neither."""
    C, H, L = d["close"].values, d["high"].values, d["low"].values
    a = float(_atr(d).iloc[-1] or 0)
    V = visits(d, z, a)
    if mode == "break":
        ev = [(v["j"], v) for v in V if v["result"] == "BREAK" and v["kind"] == ("resistance" if side == "CE" else "support")]
        ref = z["hi"] if side == "CE" else z["lo"]
    else:
        ev = [(v["i"], v) for v in V if v["kind"] == ("support" if side == "CE" else "resistance") and
              ((C[v["i"]] >= z["lo"]) if side == "CE" else (C[v["i"]] <= z["hi"]))]
        ref = z["hi"] if side == "CE" else z["lo"]
    rows = []
    for tg in targets:
        hit = fail = unres = 0
        days = []
        for i0, v in ev:
            e = C[i0]
            t_px, s_px = e * (tg / ref), e * (stop / ref)
            done, j = None, i0
            for j in range(i0 + 1, min(len(d), i0 + 1 + hold)):
                if side == "CE":
                    if L[j] <= s_px:
                        done = "F"
                        break
                    if H[j] >= t_px:
                        done = "H"
                        break
                else:
                    if H[j] >= s_px:
                        done = "F"
                        break
                    if L[j] <= t_px:
                        done = "H"
                        break
            if done == "H":
                hit += 1
                days.append(j - i0)
            elif done == "F":
                fail += 1
            else:
                unres += 1
        n = hit + fail + unres
        rows.append({"target": _r(tg), "n": n, "hit": hit, "fail": fail, "unres": unres, "rate": round(hit / n * 100) if n else None,
                     "days": _r(np.mean(days), 1) if days else None, "low_sample": n < LOW_N})
    return {"zone": [_r(z["lo"]), _r(z["hi"])], "side": side, "mode": mode, "stop": _r(stop), "hold": hold, "events": len(ev), "rows": rows}


def indicators(d):
    c, h, l, v = d["close"], d["high"], d["low"], d["volume"]
    e = {n: float(_ema(c, n).iloc[-1]) for n in (9, 21, 50, 200)}
    rsi = _rsi(c)
    m = _ema(c, 12) - _ema(c, 26)
    sig = _ema(m, 9)
    a = _atr(d, 14)
    up, dn = h.diff(), -l.diff()
    pdm = up.where((up > dn) & (up > 0), 0.0)
    ndm = dn.where((dn > up) & (dn > 0), 0.0)
    tr = a * 14
    pdi = 100 * pdm.rolling(14).sum() / tr.replace(0, np.nan)
    ndi = 100 * ndm.rolling(14).sum() / tr.replace(0, np.nan)
    adx = ((pdi - ndi).abs() / (pdi + ndi).replace(0, np.nan) * 100).rolling(14).mean()
    mid = (h + l) / 2
    ub, lb = mid + 3 * a, mid - 3 * a
    st_up = bool(c.iloc[-1] > (lb.iloc[-10:].max() if len(lb) > 10 else lb.iloc[-1]))
    bb_w = (c.rolling(20).std() * 4 / c.rolling(20).mean())
    squeeze = bool(bb_w.iloc[-1] <= bb_w.iloc[-126:].quantile(0.15)) if len(bb_w.dropna()) > 60 else False
    rel = float(v.iloc[-1] / v.iloc[-21:-1].mean()) if v.iloc[-21:-1].mean() > 0 else None
    upv = float(v.iloc[-20:][c.diff().iloc[-20:] > 0].sum())
    dnv = float(v.iloc[-20:][c.diff().iloc[-20:] < 0].sum())
    div = None
    if len(c) > 40:
        p1, p2 = c.iloc[-40:-20], c.iloc[-20:]
        r1, r2 = rsi.iloc[-40:-20], rsi.iloc[-20:]
        if p2.max() > p1.max() and r2.max() < r1.max() - 3:
            div = "bearish"
        elif p2.min() < p1.min() and r2.min() > r1.min() + 3:
            div = "bullish"
    return {"ema": {k: _r(x) for k, x in e.items()}, "rsi": _r(rsi.iloc[-1], 1), "rsi_div": div, "macd": "bullish" if m.iloc[-1] > sig.iloc[-1] else "bearish",
            "adx": _r(adx.iloc[-1], 1), "supertrend": "up" if st_up else "down", "atr": _r(a.iloc[-1]), "squeeze": squeeze,
            "rel_vol": _r(rel), "buy_vol_pct": round(upv / (upv + dnv) * 100) if upv + dnv else None,
            "ema_stack": "bullish" if e[9] > e[21] > e[50] else "bearish" if e[9] < e[21] < e[50] else "mixed"}


def structure(d):
    hi, lo = swings(d.iloc[-120:] if len(d) > 120 else d)
    dd = d.iloc[-120:] if len(d) > 120 else d
    H = [float(dd["high"].iloc[i]) for i in hi][-3:]
    L = [float(dd["low"].iloc[i]) for i in lo][-3:]
    c = float(d["close"].iloc[-1])
    trend = "SIDEWAYS"
    if len(H) >= 2 and len(L) >= 2:
        if H[-1] > H[-2] and L[-1] > L[-2]:
            trend = "UPTREND"
        elif H[-1] < H[-2] and L[-1] < L[-2]:
            trend = "DOWNTREND"
    ev = []
    if H and c > H[-1]:
        ev.append("BOS ↑" if trend != "DOWNTREND" else "CHOCH ↑")
    if L and c < L[-1]:
        ev.append("BOS ↓" if trend != "UPTREND" else "CHOCH ↓")
    if len(H) >= 2 and abs(H[-1] - H[-2]) / H[-1] < 0.004:
        ev.append("Equal highs (liquidity மேல)")
    if len(L) >= 2 and abs(L[-1] - L[-2]) / L[-1] < 0.004:
        ev.append("Equal lows (liquidity கீழ)")
    l0, h0 = float(d["low"].iloc[-1]), float(d["high"].iloc[-1])
    if L and l0 < L[-1] < c:
        ev.append("Liquidity sweep ↓ + close மேல (Wyckoff spring போல)")
    if H and h0 > H[-1] > c:
        ev.append("Liquidity sweep ↑ + close கீழ (upthrust போல)")
    fvg = None
    for i in range(len(d) - 1, max(2, len(d) - 30), -1):
        if d["low"].iloc[i] > d["high"].iloc[i - 2] and c > d["high"].iloc[i - 2]:
            fvg = {"side": "bull", "lo": _r(d["high"].iloc[i - 2]), "hi": _r(d["low"].iloc[i]), "date": str(d.index[i].date())}
            break
        if d["high"].iloc[i] < d["low"].iloc[i - 2] and c < d["low"].iloc[i - 2]:
            fvg = {"side": "bear", "lo": _r(d["high"].iloc[i]), "hi": _r(d["low"].iloc[i - 2]), "date": str(d.index[i].date())}
            break
    return {"trend": trend, "events": ev, "fvg": fvg, "swing_hi": _r(H[-1]) if H else None, "swing_lo": _r(L[-1]) if L else None}


def levels(d, px):
    c = d["close"]
    w = d.resample("W-FRI").agg({"high": "max", "low": "min"}).dropna()
    m = d.resample("ME").agg({"high": "max", "low": "min"}).dropna()
    y = d.iloc[-252:]
    o = {"pdh": _r(d["high"].iloc[-1]), "pdl": _r(d["low"].iloc[-1]),
         "pwh": _r(w["high"].iloc[-2]) if len(w) > 1 else None, "pwl": _r(w["low"].iloc[-2]) if len(w) > 1 else None,
         "pmh": _r(m["high"].iloc[-2]) if len(m) > 1 else None, "pml": _r(m["low"].iloc[-2]) if len(m) > 1 else None,
         "h52": _r(y["high"].max()), "l52": _r(y["low"].min())}
    pp = (d["high"].iloc[-1] + d["low"].iloc[-1] + c.iloc[-1]) / 3
    bc = (d["high"].iloc[-1] + d["low"].iloc[-1]) / 2
    o["cpr"] = [_r(min(bc, 2 * pp - bc)), _r(pp), _r(max(bc, 2 * pp - bc))]
    o["inside_bar"] = bool(d["high"].iloc[-1] <= d["high"].iloc[-2] and d["low"].iloc[-1] >= d["low"].iloc[-2]) if len(d) > 2 else False
    sw_h, sw_l = float(d["high"].iloc[-60:].max()), float(d["low"].iloc[-60:].min())
    o["fib_golden"] = [_r(sw_h - 0.618 * (sw_h - sw_l)), _r(sw_h - 0.5 * (sw_h - sw_l))]
    o["gap_pct"] = _r((d["open"].iloc[-1] / c.iloc[-2] - 1) * 100) if len(d) > 2 else None
    return o


def tf_view(d):
    def side(s):
        if len(s) < 25:
            return "data குறைவு"
        e9, e21 = _ema(s, 9).iloc[-1], _ema(s, 21).iloc[-1]
        return "Bullish" if s.iloc[-1] > e9 > e21 else "Bearish" if s.iloc[-1] < e9 < e21 else "Mixed"
    w = d["close"].resample("W-FRI").last().dropna()
    m = d["close"].resample("ME").last().dropna()
    return {"Daily": side(d["close"]), "Weekly": side(w), "Monthly": side(m)}


def period_stats(d):
    c = float(d["close"].iloc[-1])
    out = []
    for name, n in PERIODS:
        if len(d) < n * 0.9:
            out.append({"name": name, "ok": False})
            continue
        s = d.iloc[-n:]
        out.append({"name": name, "ok": True, "ret": _r((c / s["close"].iloc[0] - 1) * 100, 1), "hi": _r(s["high"].max()), "lo": _r(s["low"].min()),
                    "pos": round((c - s["low"].min()) / max(1e-9, s["high"].max() - s["low"].min()) * 100)})
    return out


def score100(side, pat, brk, ind, st, tfv, rr, oi=None):
    """spec's initial weights — a ranking, calibrated later; missing data gets 0 and is shown as missing."""
    bull = side == "CE"
    sc = {}
    sc["pattern"] = min(20, round((pat or {}).get("score", 0) / 5)) if pat and (pat.get("side") or "CE") == side else 0
    sc["breakout"] = 20 if brk == "confirmed" else 10 if brk == "near" else 0
    rv = ind.get("rel_vol") or 0
    bv = ind.get("buy_vol_pct") or 50
    sc["volume"] = min(15, (8 if rv >= 1.5 else 4 if rv >= 1.1 else 0) + (7 if (bv >= 58 if bull else bv <= 42) else 3 if (bv >= 52 if bull else bv <= 48) else 0))
    want = "Bullish" if bull else "Bearish"
    sc["mtf"] = 5 * sum(1 for v in tfv.values() if v == want)
    sm = 0
    if (st["trend"] == "UPTREND") == bull and st["trend"] != "SIDEWAYS":
        sm += 4
    if any(("↑" in e) == bull and ("BOS" in e or "CHOCH" in e) for e in st["events"]):
        sm += 3
    if st.get("fvg") and (st["fvg"]["side"] == "bull") == bull:
        sm += 3
    sc["smart"] = min(10, sm)
    sc["oi"] = oi if oi is not None else 0
    sc["rr"] = 10 if rr and rr >= 2.5 else 7 if rr and rr >= 2 else 3 if rr and rr >= 1.5 else 0
    tot = sum(sc.values())
    cls = "ELITE SETUP" if tot >= 90 else "STRONG SETUP" if tot >= 80 else "WATCHLIST" if tot >= 70 else "AVOID"
    return tot, cls, sc


def analyse(sym, d, px=None, pat=None, live=None):
    """the full card. d = daily OHLCV (closed candles), px = live LTP (or last close), pat = chartpat best pattern for this symbol."""
    if d is None or len(d) < 120:
        return None
    d = d.dropna().astype("float64")
    live = live or {}
    last = float(d["close"].iloc[-1])
    px = float(px or last)
    a = float(_atr(d).iloc[-1] or 0) or float((d["high"] - d["low"]).mean())
    Z = [zone_stats(d, z, a, px) for z in zones(d, a)]
    Z = [z for z in Z if z["touch"] >= 2 and abs(z["dist"]) <= 15]
    sups = sorted([z for z in Z if z["role"] in ("SUPPORT", "INSIDE") and z["mid"] <= px * 1.005], key=lambda z: -z["mid"])[:3]
    ress = sorted([z for z in Z if z["role"] in ("RESISTANCE", "INSIDE") and z["mid"] >= px * 0.995], key=lambda z: z["mid"])[:3]
    ind = indicators(d)
    st = structure(d)
    lv = levels(d, px)
    tfv = tf_view(d)
    per = period_stats(d)
    s0, r0 = (sups[0] if sups else None), (ress[0] if ress else None)
    # decision — never just because price touched a level: needs the confirmation (break with volume / bounce with buying)
    rv = live.get("vol_ratio") or ind.get("rel_vol") or 0
    side, brk, why = "WAIT", None, []
    up_ok = ind["ema_stack"] != "bearish" and st["trend"] != "DOWNTREND"
    dn_ok = ind["ema_stack"] != "bullish" and st["trend"] != "UPTREND"
    if r0 and px > r0["hi"] and rv >= 1.3 and up_ok:
        side, brk = "CE", "confirmed"
        why.append(f"₹{r0['hi']:g} resistance volume ({rv:.1f}×) உடன் உடைஞ்சிருக்கு")
    elif s0 and px < s0["lo"] and rv >= 1.3 and dn_ok:
        side, brk = "PE", "confirmed"
        why.append(f"₹{s0['lo']:g} support volume ({rv:.1f}×) உடன் உடைஞ்சிருக்கு")
    elif s0 and s0["lo"] <= px <= s0["hi"] * 1.01 and (s0["bounce_pct"] or 0) >= 60 and s0["sup_n"] >= 3 and up_ok and px > float(d["low"].iloc[-1]):
        side, brk = "CE", "near"
        why.append(f"₹{s0['lo']:g}–{s0['hi']:g} support-ல இருக்கு (முன்னாடி {s0['bounce']}/{s0['sup_n']} support visits bounce)")
    elif r0 and r0["lo"] * 0.99 <= px <= r0["hi"] and (r0["reject_pct"] or 0) >= 60 and r0["res_n"] >= 3 and dn_ok:
        side, brk = "PE", "near"
        why.append(f"₹{r0['lo']:g}–{r0['hi']:g} resistance-ல இருக்கு (முன்னாடி {r0['reject']}/{r0['res_n']} visits rejection)")
    Zraw = zones(d, a)

    def raw(zs):
        return next((q for q in Zraw if zs and abs(q["mid"] - zs["mid"]) < 0.01), None)

    def mk(vs):
        """the plan for one side: bounce when price sits on the zone, else the breakout / breakdown trigger."""
        bounce_ok = brk == "near" and side == vs
        if vs == "CE":
            if bounce_ok and s0:
                z, mode, entry, stop = s0, "bounce", px, s0["lo"] - 0.25 * a
            elif r0:
                z, mode, entry, stop = r0, "break", (max(px, r0["hi"]) if brk == "confirmed" and side == "CE" else r0["hi"]), r0["lo"] - 0.25 * a
            else:                                      # v194: no history above → trigger = 20-day high (structural), not the current price
                hh20 = float(d["high"].iloc[-20:].max())
                z, mode, entry, stop = None, "discovery", max(hh20, px), max(hh20, px) - 1.2 * a
        else:
            if bounce_ok and r0:
                z, mode, entry, stop = r0, "bounce", px, r0["hi"] + 0.25 * a
            elif s0:
                z, mode, entry, stop = s0, "break", (min(px, s0["lo"]) if brk == "confirmed" and side == "PE" else s0["lo"]), s0["hi"] + 0.25 * a
            else:
                ll20 = float(d["low"].iloc[-20:].min())
                z, mode, entry, stop = None, "discovery", min(ll20, px), min(ll20, px) + 1.2 * a
        risk = abs(entry - stop)
        if risk <= 0:
            return None, None
        sgn = 1 if vs == "CE" else -1
        tg = [x["mid"] for x in sorted([x for x in Z if sgn * (x["mid"] - entry) >= 0.8 * risk], key=lambda x: sgn * x["mid"])][:3]
        while len(tg) < 3:                             # no history beyond → ATR price-discovery steps (labelled in the UI)
            tg.append(entry + sgn * a * (1.5 + len(tg)) if not tg else tg[-1] + sgn * a)
        live_now = side == vs and brk is not None and mode != "discovery"
        pl = {"side": vs, "mode": mode, "entry": _r(entry), "stop": _r(stop), "targets": [_r(t) for t in tg[:3]], "rr": round(abs(tg[0] - entry) / risk, 2),
              "rr_t2": round(abs(tg[1] - entry) / risk, 2), "invalid": _r(stop), "risk_pct": _r(risk / entry * 100),
              "trigger": (None if live_now else (f"{_f(entry)} மேல daily close" if vs == "CE" else f"{_f(entry)} கீழ daily close")),
              "hold": "2–7 நாள் (daily chart)" if live_now else "trigger ஆன பிறகு 2–7 நாள்"}
        t_ = target_prob(d, raw(z), vs, tg[:3], stop, mode=mode) if z and raw(z) else None
        if t_ and t_["rows"] and t_["rows"][0]["days"]:
            pl["hold_days"] = t_["rows"][0]["days"]
            pl["hold"] = f"சுமார் {max(1, round(t_['rows'][0]['days']))}–{max(2, round((t_['rows'][1]['days'] or t_['rows'][0]['days'] * 1.6)))} நாள் (முன்னாடி T1 / T2 வர ஆன சராசரி நாள்)"
        return pl, t_
    plans, tps = {}, {}
    for vs in ("CE", "PE"):
        plans[vs], tps[vs] = mk(vs)

    def rate(vs):
        t_ = tps.get(vs)
        if not t_ or not t_["rows"] or t_["rows"][0]["n"] < LOW_N:
            return None
        return t_["rows"][0]["rate"]
    rc, rp = rate("CE"), rate("PE")
    tfu = sum(1 for v in tfv.values() if v == "Bullish")
    tfd = sum(1 for v in tfv.values() if v == "Bearish")
    if side != "WAIT":
        lean, lw = side, "இப்போ confirm ஆன பக்கம்"
    elif rc is not None and rp is not None and abs(rc - rp) >= 10:
        lean = "CE" if rc > rp else "PE"
        lw = f"historical-ஆ {lean} T1 hit {max(rc, rp)}% vs {'PE' if lean == 'CE' else 'CE'} {min(rc, rp)}%"
    elif (rc is not None) != (rp is not None) and (rc or rp or 0) >= 55:
        lean = "CE" if rc is not None else "PE"
        lw = f"historical-ஆ {lean} T1 hit {rc if rc is not None else rp}%"
    elif tfu != tfd:
        lean = "CE" if tfu > tfd else "PE"
        lw = f"Daily / Weekly / Monthly-ல {max(tfu, tfd)} {'Bullish' if lean == 'CE' else 'Bearish'}" + (f" · history CE {rc}% / PE {rp}%" if rc is not None and rp is not None else "")
    else:
        lean = "CE" if up_ok and not dn_ok else "PE" if dn_ok and not up_ok else "CE"
        lw = "trend structure" + (f" · history CE {rc}% / PE {rp}% (கிட்டத்தட்ட சமம்)" if rc is not None and rp is not None else "")
    view_side = lean
    plan, tp = plans.get(view_side), tps.get(view_side)
    rr = (plan or {}).get("rr")
    lean_info = {"side": lean, "why": lw, "ce_rate": rc, "pe_rate": rp}
    tot, cls, parts = score100(view_side, pat, brk, ind, st, tfv, (plan or {}).get("rr_t2"))
    if side != "WAIT" and tot < 70:
        why.append(f"score {tot}/100 — 70-க்கு கீழ, அதனால WAIT")
        side = "WAIT"
    # dated bounce / rejection markers for the chart
    marks = []
    for z in (sups[:2] + ress[:2]):
        for v in z["visits"][-6:]:
            if v["result"] in ("BOUNCE", "REJECT"):
                marks.append({"date": v["date"], "px": v["px"], "kind": v["result"], "move": v["mfe"], "days": v["days_1atr"]})
    keyl = key_lines(Z, px)
    for z in Z:
        z.pop("visits", None)
    moves = sorted(marks, key=lambda m: m["date"], reverse=True)[:6]
    out = {"symbol": sym, "px": _r(px), "last_close": _r(last), "asof": str(d.index[-1].date()), "days": len(d), "from": str(d.index[0].date()),
           "atr": _r(a), "supports": sups, "resistances": ress, "indicators": ind, "structure": st, "levels": lv, "tf": tfv, "periods": per,
           "decision": side, "breakout": brk, "why": why, "plan": plan, "tprob": tp, "plans": plans, "tprobs": tps, "lean": lean_info, "score": tot, "class": cls, "parts": parts, "marks": marks,
           "moves": moves, "pattern": pat, "keylines": keyl}
    out["tamil"] = tamil(out)
    return out


def _f(x):
    return f"₹{x:,.2f}".rstrip("0").rstrip(".") if isinstance(x, (int, float)) else "–"


def tamil(o):
    """the 10 questions of the spec, answered from the numbers above (no invented counts)."""
    s0 = (o["supports"] or [None])[0]
    r0 = (o["resistances"] or [None])[0]
    st, ind, p, tp = o["structure"], o["indicators"], o["plan"] or {}, o["tprob"]
    trend = {"UPTREND": "மேல் நோக்கி (higher high, higher low)", "DOWNTREND": "கீழ் நோக்கி (lower high, lower low)"}.get(st["trend"], "ஒரு range-க்குள்ள (sideways)")
    q = []
    now = f"{o['symbol']} இப்ப {_f(o['px'])}. Trend {trend}. RSI {ind['rsi']}, volume சராசரியை விட {ind['rel_vol'] or '–'}×, கடைசி 20 நாள்ல buying volume {ind['buy_vol_pct'] or '–'}%."
    if o.get("pattern"):
        now += f" {o['pattern'].get('name')} pattern ({o['pattern'].get('status')}) தெரியுது."
    q.append(["இப்ப இந்த stock-ல் என்ன நடக்குது?", now])
    hist = []
    if s0:
        hist.append(f"{_f(s0['lo'])}–{_f(s0['hi'])} support-ஐ {s0['touch']} முறை தொட்டு {s0['bounce']} முறை bounce ஆகியிருக்கு"
                    + (f" (bounce ஆனப்போ சராசரி +{s0['avg_up']}%)" if s0.get("avg_up") is not None else "") + (" — sample குறைவு" if s0["low_sample"] else ""))
    if r0:
        hist.append(f"{_f(r0['lo'])}–{_f(r0['hi'])} resistance-ல {r0['touch']} முறையில {r0['reject']} முறை rejection, {r0['brk']} முறை breakout "
                    f"({r0['false_brk']} false)" + (" — sample குறைவு" if r0["low_sample"] else ""))
    q.append(["முன்னாடி இதே price zone-ல் என்ன நடந்துச்சு?", ". ".join(hist) or "இந்த விலைக்கு பக்கத்துல முக்கிய zone இல்லை."])
    tf = o["tf"]
    upv = sum(1 for v in tf.values() if v == "Bullish")
    dnv = sum(1 for v in tf.values() if v == "Bearish")
    q.append(["மேல போக வாய்ப்பு இருக்கா, கீழ போக வாய்ப்பு இருக்கா?",
              f"Daily / Weekly / Monthly: {', '.join(f'{k} {v}' for k, v in tf.items())}. " +
              ("மேல் பக்கம் சாதகம்." if upv > dnv else "கீழ் பக்கம் சாதகம்." if dnv > upv else "தெளிவான பக்கம் இல்லை.")])
    trig = []
    if r0:
        trig.append(f"{_f(r0['hi'])} மேல volume-உடன் daily close = CE")
    if s0:
        trig.append(f"{_f(s0['lo'])} கீழ close = PE")
    q.append(["எந்த price break பண்ணா entry consider பண்ணலாம்?", " · ".join(trig) or "level இல்லை"])
    dec = {"CE": "CE பார்க்கலாம்", "PE": "PE பார்க்கலாம்", "WAIT": "WAIT — confirmation இன்னும் வரல"}[o["decision"]]
    q.append(["CE பார்க்கணுமா, PE பார்க்கணுமா, WAIT பண்ணணுமா?", dec + (" — " + "; ".join(o["why"]) if o["why"] else "")])
    q.append(["Target என்ன?", " / ".join(_f(t) for t in p.get("targets") or []) or "–"])
    q.append(["Stoploss என்ன?", _f(p.get("stop")) + " (underlying daily close)"])
    if p.get("trigger"):
        q[-3][1] += f" (இப்போ entry இல்லை — trigger: {p['trigger']})"
    q.append(["எவ்வளவு நேரம் hold பண்ணலாம்?", p.get("hold") or "–"])
    if tp and tp["rows"]:
        hr = " · ".join(f"{_f(r['target'])}: {r['hit']}/{r['n']}" + (f" ({r['rate']}%)" if r["rate"] is not None else "") for r in tp["rows"])
        hr += f" — முன்னாடி {tp['events']} {'breakout' if tp.get('mode') == 'break' else 'bounce'} events, {tp['hold']} sessions-க்குள், அதே stop rule" + (" · ⚠ LOW SAMPLE SIZE — PROBABILITY UNRELIABLE" if any(r["low_sample"] for r in tp["rows"]) else "")
    else:
        hr = "போதுமான historical events இல்லை — LOW SAMPLE SIZE"
    q.append(["Historical success rate என்ன?", hr])
    q.append(["இந்த trade எப்ப invalid ஆகும்?", f"{_f(p.get('invalid'))} {'கீழ' if p.get('side') == 'CE' else 'மேல'} daily close ஆனா setup cancel."])
    return q
