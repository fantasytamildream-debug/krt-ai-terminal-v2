"""📐 v174 DAILY CHART PATTERNS for F&O stocks — Cup & Handle · Range box (base) breakout + retest · trend-resistance line.

Built only from the stock's own daily candles (no future bars):
  cup_handle()  left rim → rounded bottom (12–40 % deep) → right rim within 6 % of the left → small handle (≤ ½ the cup, lighter volume)
                breakout = handle high (pivot) · stop = handle low · target = breakout + cup depth (measured move)
  range_box()   ≥ 40 daily bars inside a ≤ 30 % band with ≥ 2 touches at the top and the bottom · breakout = daily close above the top
                · "retest held" = later low came back to the top and the close stayed above · target = top + box height
  trend_res()   line through the last two rising swing highs, projected to today (the next ceiling)
  shape score   0–100 from depth, rim symmetry, roundness, handle depth, volume dry-up, prior up-trend, distance to the 52-week high
  backtest()    every past breakout of these patterns on these stocks (detected with data up to that day only): target vs stop first
                within 40 sessions → honest base rate per pattern. A base rate, not a promise.
"""
import numpy as np
import pandas as pd

CFG = {"cup_min": 25, "cup_max": 160, "depth_lo": 0.12, "depth_hi": 0.40, "rim_tol": 0.06, "h_min": 3, "h_max": 25,
       "box_min": 40, "box_max": 220, "box_w": 0.30, "touch": 0.03, "fresh": 5, "bt_days": 40}


def _ctx(df):
    c = df["close"].values
    i = len(c) - 1
    hi52 = float(df["high"].tail(250).max())
    lo_back = float(df["low"].iloc[max(0, i - 160):max(1, i - 40)].min()) if i > 60 else float(df["low"].min())
    v = df["volume"].values if "volume" in df.columns else None
    dry = None
    if v is not None and len(v) > 60 and float(np.mean(v[-50:])) > 0:
        dry = float(np.mean(v[-10:]) / np.mean(v[-50:]))
    return {"hi52": hi52, "below_hi52": round((hi52 - c[-1]) / hi52 * 100, 1), "dry": round(dry, 2) if dry is not None else None,
            "prior_rise": round((float(df["high"].iloc[max(0, i - 160):max(1, i - 40)].max()) / lo_back - 1) * 100, 1) if lo_back > 0 else None}


def _plan(entry, stop, target):
    risk = entry - stop
    return {"entry": round(entry, 2), "stop": round(stop, 2), "target": round(target, 2),
            "stop_pct": round((stop / entry - 1) * 100, 1), "target_pct": round((target / entry - 1) * 100, 1),
            "rr": round((target - entry) / risk, 2) if risk > 0 else None}


def cup_handle(df, upto=None):
    d = df if upto is None else df.iloc[:upto + 1]
    if len(d) < CFG["cup_min"] + 10:
        return None
    H, L, C = d["high"].values, d["low"].values, d["close"].values
    V = d["volume"].values if "volume" in d.columns else None
    n = len(C) - 1
    best = None
    for hl in range(CFG["h_min"], CFG["h_max"] + 1, 2):              # handle length (bars after the right rim)
        r = n - hl                                                    # right-rim index candidate = highest high near here
        if r < CFG["cup_min"]:
            break
        seg = H[max(0, r - 4):r + 1]
        r = max(0, r - 4) + int(np.argmax(seg))
        for width in range(CFG["cup_min"], CFG["cup_max"] + 1, 5):
            l0 = r - width
            if l0 < 5:
                break
            seg = H[max(0, l0 - 5):l0 + 6]
            lft = max(0, l0 - 5) + int(np.argmax(seg))
            rimL, rimR = H[lft], H[r]
            if rimR < rimL * (1 - CFG["rim_tol"]) or rimR > rimL * (1 + CFG["rim_tol"]):
                continue
            b = lft + int(np.argmin(L[lft:r + 1]))
            bot = L[b]
            rim = max(rimL, rimR)
            depth = (rim - bot) / rim
            if not (CFG["depth_lo"] <= depth <= CFG["depth_hi"]):
                continue
            pos = (b - lft) / max(1, r - lft)
            if not (0.25 <= pos <= 0.75):
                continue
            # roundness: a U spends time near the bottom (a V does not)
            low_zone = bot + 0.33 * (rim - bot)
            u = float(np.mean(C[lft:r + 1] < low_zone))
            if u < 0.10:
                continue
            hlow = float(L[r + 1:n].min()) if n - 1 > r else float(L[r])     # handle = bars after the rim, BEFORE today's bar
            if hlow < bot + 0.5 * (rim - bot):                       # handle deeper than half the cup → broken
                continue
            hdepth = (rim - hlow) / (rim - bot)
            pivot = float(H[r:n].max()) if n > r else rim                   # breakout level = rim / handle high (today excluded)
            vdry = None
            if V is not None and n > r and float(np.mean(V[lft:r + 1])) > 0:
                vdry = float(np.mean(V[r + 1:n]) / np.mean(V[lft:r + 1])) if n - 1 > r else None
            sc = 40
            sc += 15 * (1 - min(1, abs(depth - 0.24) / 0.16))
            sc += 10 * (1 - min(1, abs(rimR / rimL - 1) / CFG["rim_tol"]))
            sc += 10 * min(1, u / 0.35)
            sc += 10 * (1 - min(1, hdepth / 0.5))
            sc += 10 * (1 - min(1, (vdry if vdry is not None else 1) / 1.2)) if vdry is not None else 0
            sc += 5 * (1 - min(1, abs(pos - 0.5) / 0.25))
            if best is None or sc > best["score"]:
                best = {"kind": "cup", "name": "Cup & Handle", "lft": lft, "bot": b, "r": r, "n": n, "rimL": float(rimL), "rimR": float(rimR),
                        "bottom": float(bot), "pivot": pivot, "hlow": hlow, "depth": round(depth * 100, 1), "u": round(u, 2),
                        "handle_depth": round(hdepth * 100), "vdry": round(vdry, 2) if vdry is not None else None, "score": int(round(sc)),
                        "candles": n - lft, "handle": n - r}
    if not best:
        return None
    br = best["pivot"]
    c = float(C[-1])
    stop = best["hlow"] * 0.995
    target = br + (br - best["bottom"])
    best.update(level=round(br, 2), plan=_plan(max(c, br), stop, target), height=round((br - best["bottom"]) / br * 100, 1))
    return best


def range_box(df, upto=None):
    d = df if upto is None else df.iloc[:upto + 1]
    if len(d) < CFG["box_min"] + 5:
        return None
    H, L, C = d["high"].values, d["low"].values, d["close"].values
    n = len(C) - 1
    best = None
    for post in range(0, 41, 4):                                      # bars after the box (already broken out)
        e = n - post
        for N in range(CFG["box_min"], CFG["box_max"] + 1, 10):
            s = e - N
            if s < 0:
                break
            top = float(np.percentile(H[s:e + 1], 97))
            bot = float(np.percentile(L[s:e + 1], 3))
            if bot <= 0 or (top - bot) / bot > CFG["box_w"]:
                continue
            tt = int(np.sum(H[s:e + 1] >= top * (1 - CFG["touch"])))
            tb = int(np.sum(L[s:e + 1] <= bot * (1 + CFG["touch"])))
            if tt < 2 or tb < 2:
                continue
            # the box must be the base before NOW: no daily close above the top inside it
            if np.sum(C[s:e + 1] > top * 1.01) > 2:
                continue
            sc = 40 + min(20, N / 8) + min(15, (tt + tb) * 1.5) + 15 * (1 - (top - bot) / bot / CFG["box_w"])
            if best is None or sc > best["score"] + 3:
                best = {"kind": "box", "name": "Range box (base)", "s": s, "e": e, "n": n, "top": top, "bottom": bot, "touch_top": tt, "touch_bot": tb,
                        "score": int(round(min(100, sc))), "candles": N}
    if not best:
        return None
    top, bot, e = best["top"], best["bottom"], best["e"]
    brk = None
    for i in range(e + 1, n + 1):
        if C[i] > top and C[i - 1] <= top * 1.005:
            brk = i
            break
    ret = None
    if brk is not None:
        for i in range(brk + 1, n + 1):
            if L[i] <= top * 1.02 and C[i] > top:
                ret = i
                break
        if C[-1] < top * 0.99:
            best["failed"] = True
    c = float(C[-1])
    stop = (min(L[ret], top) * 0.99) if ret is not None else top - 0.5 * (top - bot)
    best.update(level=round(top, 2), breakout_i=brk, retest_i=ret, plan=_plan(max(c, top), stop, top + (top - bot)),
                height=round((top - bot) / bot * 100, 1))
    return best


def trend_res(df):
    H = df["high"].values
    n = len(H) - 1
    piv = [i for i in range(3, n - 2) if H[i] == H[i - 3:i + 4].max()]
    piv = [i for i in piv if i > n - 120]
    if len(piv) < 2:
        return None
    a, b = piv[-2], piv[-1]
    if H[b] <= H[a] or b - a < 5:
        return None
    slope = (H[b] - H[a]) / (b - a)
    now = H[b] + slope * (n - b)
    c = float(df["close"].iloc[-1])
    if now <= c:
        return None
    return {"a": a, "b": b, "ya": float(H[a]), "yb": float(H[b]), "now": round(float(now), 2), "pct": round((now / c - 1) * 100, 1)}


# ─────────────── v178 · more real patterns (pivot-based, data up to `upto` only) ───────────────
# Double bottom / top · Head & Shoulders / inverse · Ascending / Descending / Symmetrical triangle · Bull / Bear flag.
# side "CE" = bullish trigger (daily CLOSE above level) · side "PE" = bearish trigger (daily CLOSE below level).
PCFG = {"k": 4, "back": 160, "eq": 0.035, "min_h": 0.06, "flat": 0.0007, "pole": 0.12}


def _cut(df, upto):
    d = df if upto is None else df.iloc[:upto + 1]
    return d, d["high"].values, d["low"].values, d["close"].values, len(d) - 1


def _pivots(A, n, k, back, mode):
    lo = max(k, n - back)
    if mode == "h":
        P = [i for i in range(lo, n - k + 1) if A[i] == A[i - k:i + k + 1].max()]
    else:
        P = [i for i in range(lo, n - k + 1) if A[i] == A[i - k:i + k + 1].min()]
    out = []
    for i in P:                                  # equal highs / lows next to each other = ONE swing point
        if out and i - out[-1] <= k:
            continue
        out.append(i)
    return out


def _mk(kind, name, side, level, stop, target, score, n, extra):
    risk = abs(level - stop)
    if risk > 0 and abs(target - level) > 4 * risk:             # measured move capped at 4 R — no fantasy R:R on the card
        target = level + (4 * risk if target > level else -4 * risk)
    p = {"kind": kind, "name": name, "side": side, "level": round(float(level), 2), "score": int(round(max(0, min(100, score)))), "n": n,
         "plan": {"entry": round(float(level), 2), "stop": round(float(stop), 2), "target": round(float(target), 2),
                  "stop_pct": round((stop / level - 1) * 100, 1), "target_pct": round((target / level - 1) * 100, 1),
                  "rr": round(abs(target - level) / risk, 2) if risk > 0 else None},
         "height": round(abs(target - level) / level * 100, 1)}
    p.update(extra)
    return p


def double_bottom(df, upto=None, top=False):
    d, H, L, C, n = _cut(df, upto)
    if n < 60:
        return None
    A = H if top else L
    piv = _pivots(A, n, PCFG["k"], PCFG["back"], "h" if top else "l")
    best = None
    for b in piv[-3:]:
        for a in piv:
            if not (10 <= b - a <= 110):
                continue
            va, vb = A[a], A[b]
            s_ = PCFG.get("s", 1.0)
            if abs(va - vb) / min(va, vb) > PCFG["eq"]:
                continue
            ext = max(va, vb) if top else min(va, vb)
            neck = float(L[a:b + 1].min()) if top else float(H[a:b + 1].max())
            h = abs(neck - ext) / neck
            if h < PCFG["min_h"]:
                continue
            pre = C[max(0, a - 25):a]
            if not len(pre) or (top and pre.min() > va * (1 - 0.06 * s_)) or (not top and pre.max() < va * (1 + 0.06 * s_)):
                continue                                   # a reversal needs a prior move INTO the first top / bottom
            after = C[b + 1:n + 1]
            if len(after) and ((top and after.max() > ext * (1 + 0.02 * s_)) or (not top and after.min() < ext * (1 - 0.02 * s_))):
                continue                                   # broke the extreme → pattern invalid
            if n - b > 45 or b - a < 15 or h < 0.08 * s_:
                continue                                   # old / too tight → not a live pattern
            trig = [i for i in range(b + 1, n + 1) if (C[i] < neck if top else C[i] > neck)]
            if trig and n - trig[0] > 15:
                continue                                   # triggered long ago → stale
            sc = 55 + 15 * (1 - abs(va - vb) / min(va, vb) / PCFG["eq"]) + min(15, h * 100 / s_) + min(10, (b - a) / 6)
            if best is None or sc > best[0]:
                best = (sc, a, b, neck, ext)
    if not best:
        return None
    sc, a, b, neck, ext = best
    hgt = abs(neck - ext)
    if top:
        return _mk("dtop", "Double top", "PE", neck, neck + 0.5 * hgt, neck - hgt, sc, n,
                   {"pts": [[int(a), float(H[a])], [int(a + int(np.argmin(L[a:b + 1]))), float(neck)], [int(b), float(H[b])]], "neck": [[int(a), float(neck)], [int(n), float(neck)]],
                    "candles": int(n - a)})
    return _mk("dbot", "Double bottom", "CE", neck, neck - 0.5 * hgt, neck + hgt, sc, n,
               {"pts": [[int(a), float(L[a])], [int(a + int(np.argmax(H[a:b + 1]))), float(neck)], [int(b), float(L[b])]], "neck": [[int(a), float(neck)], [int(n), float(neck)]],
                "candles": int(n - a)})


def double_top(df, upto=None):
    return double_bottom(df, upto, top=True)


def head_shoulders(df, upto=None, inverse=False):
    d, H, L, C, n = _cut(df, upto)
    if n < 60:
        return None
    A = L if inverse else H
    s_ = PCFG.get("s", 1.0)
    piv = _pivots(A, n, PCFG["k"], PCFG["back"], "l" if inverse else "h")
    best = None
    for j in range(len(piv) - 1, 1, -1):
        rs, hd, ls = piv[j], piv[j - 1], piv[j - 2]
        if n - rs > 40 or not (5 <= hd - ls <= 60 and 5 <= rs - hd <= 60):
            continue
        a_ls, a_hd, a_rs = A[ls], A[hd], A[rs]
        if inverse:
            if not (a_hd < min(a_ls, a_rs) * (1 - 0.03 * s_)):
                continue
        elif not (a_hd > max(a_ls, a_rs) * (1 + 0.03 * s_)):
            continue
        if abs(a_ls - a_rs) / a_hd > max(0.008, 0.06 * s_):
            continue
        if inverse:
            t1 = ls + int(np.argmax(H[ls:hd + 1]))
            t2 = hd + int(np.argmax(H[hd:rs + 1]))
            y1, y2 = float(H[t1]), float(H[t2])
        else:
            t1 = ls + int(np.argmin(L[ls:hd + 1]))
            t2 = hd + int(np.argmin(L[hd:rs + 1]))
            y1, y2 = float(L[t1]), float(L[t2])
        if t2 == t1:
            continue
        sl_ = (y2 - y1) / (t2 - t1)
        neck_now = y2 + sl_ * (n - t2)
        neck_hd = y1 + sl_ * (hd - t1)
        hgt = abs(a_hd - neck_hd)
        if hgt / neck_hd < 0.05 * s_ or neck_now <= 0:
            continue
        pre = C[max(0, ls - 30):ls]
        if not len(pre) or (not inverse and pre.min() > a_ls * (1 - 0.07 * s_)) or (inverse and pre.max() < a_ls * (1 + 0.07 * s_)):
            continue
        after = C[rs + 1:n + 1]
        if len(after) and ((not inverse and after.max() > a_rs * (1 + 0.01 * s_)) or (inverse and after.min() < a_rs * (1 - 0.01 * s_))):
            continue
        trig = [i for i in range(rs + 1, n + 1) if (C[i] > y2 + sl_ * (i - t2) if inverse else C[i] < y2 + sl_ * (i - t2))]
        if trig and n - trig[0] > 15:
            continue
        sc = 60 + 15 * (1 - abs(a_ls - a_rs) / a_hd / max(0.008, 0.06 * s_)) + min(15, hgt / neck_hd * 150 / s_) + (5 if abs(sl_) / neck_hd < 0.002 * s_ else 0)
        best = (sc, ls, hd, rs, t1, t2, y1, y2, neck_now, hgt)
        break
    if not best:
        return None
    sc, ls, hd, rs, t1, t2, y1, y2, neck_now, hgt = best
    pts = [[int(ls), float(A[ls])], [int(t1), y1], [int(hd), float(A[hd])], [int(t2), y2], [int(rs), float(A[rs])]]
    neck = [[int(t1), y1], [int(n), float(neck_now)]]
    if inverse:
        stop = max(neck_now - 0.5 * hgt, float(A[rs]))
        return _mk("ihs", "Inverse Head & Shoulders", "CE", neck_now, min(stop, neck_now * 0.995), neck_now + hgt, sc, n,
                   {"pts": pts, "neck": neck, "candles": int(n - ls)})
    stop = min(neck_now + 0.5 * hgt, float(A[rs]))
    return _mk("hs", "Head & Shoulders", "PE", neck_now, max(stop, neck_now * 1.005), neck_now - hgt, sc, n,
               {"pts": pts, "neck": neck, "candles": int(n - ls)})


def inv_head_shoulders(df, upto=None):
    return head_shoulders(df, upto, inverse=True)


def triangle(df, upto=None):
    d, H, L, C, n = _cut(df, upto)
    if n < 60:
        return None
    best = None
    for W in (30, 45, 60, 80):
        s = n - W
        hp = [i for i in _pivots(H, n, 3, W, "h") if i >= s]
        lp = [i for i in _pivots(L, n, 3, W, "l") if i >= s]
        if len(hp) < 2 or len(lp) < 2:
            continue
        hp, lp = hp[-4:], lp[-4:]
        mh, bh = np.polyfit(hp, H[hp], 1)
        ml, bl = np.polyfit(lp, L[lp], 1)
        px = float(C[-1])
        rh, rl = mh / px, ml / px
        x0 = min(hp[0], lp[0])
        up0, lo0 = mh * x0 + bh, ml * x0 + bl
        upn, lon = mh * n + bh, ml * n + bl
        if not (lo0 < up0 and lon < upn * 1.002) or (upn - lon) > (up0 - lo0) * 0.85:
            continue
        tol = 0.015 * PCFG.get("s", 1.0)
        inside = np.mean([(L[i] >= (ml * i + bl) * (1 - tol)) and (H[i] <= (mh * i + bh) * (1 + tol)) for i in range(x0, n)])
        if inside < 0.85:
            continue
        f = PCFG["flat"]
        if abs(rh) < f and rl > f:
            name, side = "Ascending triangle", "CE"
        elif abs(rl) < f and rh < -f:
            name, side = "Descending triangle", "PE"
        elif rh < -f and rl > f:
            name = "Symmetrical triangle"
            side = "CE" if C[-1] >= C[max(0, x0 - 40)] else "PE"
        else:
            continue
        hgt = up0 - lo0
        if hgt / px < 0.04 * PCFG.get("s", 1.0):
            continue
        sc = 55 + 20 * inside + min(15, (len(hp) + len(lp)) * 2.5) + min(10, W / 8)
        if best is None or sc > best[0]:
            best = (sc, name, side, x0, mh, bh, ml, bl, hgt, upn, lon)
    if not best:
        return None
    sc, name, side, x0, mh, bh, ml, bl, hgt, upn, lon = best
    lines = {"upper": [[int(x0), float(mh * x0 + bh)], [int(n), float(upn)]], "lower": [[int(x0), float(ml * x0 + bl)], [int(n), float(lon)]]}
    if side == "CE":
        return _mk("tri", name, "CE", upn, max(lon, upn - 0.5 * hgt), upn + hgt, sc, n, {**lines, "candles": int(n - x0)})
    return _mk("tri", name, "PE", lon, min(upn, lon + 0.5 * hgt), lon - hgt, sc, n, {**lines, "candles": int(n - x0)})


def flag(df, upto=None):
    d, H, L, C, n = _cut(df, upto)
    if n < 40:
        return None
    best = None
    for e in range(n - 22, n - 3):
        for s in range(e - 15, e - 3):
            if s < 1:
                continue
            up = (H[e] - L[s]) / L[s]
            dn = (H[s] - L[e]) / H[s]
            seg_h, seg_l = H[e + 1:n], L[e + 1:n]
            if len(seg_h) < 3:
                continue
            if up >= PCFG["pole"] and H[e] >= H[s:n].max() * 0.999:
                pole = H[e] - L[s]
                if (H[e] - seg_l.min()) / pole > 0.5:
                    continue
                lvl = float(max(H[e], seg_h.max()))
                sc = 55 + min(20, up * 100 / PCFG.get("s", 1.0)) + 15 * (1 - (H[e] - seg_l.min()) / pole / 0.5) + min(10, len(seg_h))
                if best is None or sc > best[0]:
                    best = (sc, "Bull flag", "CE", s, e, lvl, float(seg_l.min()) * 0.995, lvl + pole, float(L[s]), float(H[e]))
            elif dn >= PCFG["pole"] and L[e] <= L[s:n].min() * 1.001:
                pole = H[s] - L[e]
                if (seg_h.max() - L[e]) / pole > 0.5:
                    continue
                lvl = float(min(L[e], seg_l.min()))
                sc = 55 + min(20, dn * 100 / PCFG.get("s", 1.0)) + 15 * (1 - (seg_h.max() - L[e]) / pole / 0.5) + min(10, len(seg_h))
                if best is None or sc > best[0]:
                    best = (sc, "Bear flag", "PE", s, e, lvl, float(seg_h.max()) * 1.005, lvl - pole, float(H[s]), float(L[e]))
    if not best:
        return None
    sc, name, side, s, e, lvl, stop, tgt, y0, y1 = best
    ex = {}
    if n - e >= 5:                                   # v196: converging consolidation after the pole = PENNANT (flag = parallel)
        xs = np.arange(e + 1, n + 1)
        mh_, bh_ = np.polyfit(xs, H[e + 1:n + 1], 1)
        ml_, bl_ = np.polyfit(xs, L[e + 1:n + 1], 1)
        if mh_ < 0 < ml_:
            name = name.replace("flag", "pennant")
            ex = {"upper": [[int(e + 1), float(mh_ * (e + 1) + bh_)], [int(n), float(mh_ * n + bh_)]],
                  "lower": [[int(e + 1), float(ml_ * (e + 1) + bl_)], [int(n), float(ml_ * n + bl_)]]}
    return _mk("flag", name, side, lvl, stop, tgt, sc, n, {"pts": [[int(s), y0], [int(e), y1]], "flag": [int(e), int(n)], "candles": int(n - s), **ex})


def triple_bottom(df, upto=None, top=False):
    """v196 Triple bottom / top: three swing lows (highs) within the equal-level tolerance, ≥ 8 candles apart, after a prior move INTO them.
    neckline = highest high (lowest low) between them · breakout = close beyond the neckline · target = neckline ± pattern height."""
    d, H, L, C, n = _cut(df, upto)
    if n < 60:
        return None
    A = H if top else L
    s_ = PCFG.get("s", 1.0)
    piv = _pivots(A, n, PCFG["k"], PCFG["back"], "h" if top else "l")
    best = None
    for k in range(len(piv) - 1, 1, -1):
        c3 = piv[k]
        if n - c3 > 40:
            break
        for j in range(k - 1, 0, -1):
            b2 = piv[j]
            for i in range(j - 1, -1, -1):
                a1 = piv[i]
                if b2 - a1 < 8 or c3 - b2 < 8 or c3 - a1 > 150:
                    continue
                v = [A[a1], A[b2], A[c3]]
                if (max(v) - min(v)) / min(v) > PCFG["eq"]:
                    continue
                ext = max(v) if top else min(v)
                neck = float(L[a1:c3 + 1].min()) if top else float(H[a1:c3 + 1].max())
                h = abs(neck - ext) / neck
                if h < max(PCFG["min_h"], 0.05 * s_):
                    continue
                pre = C[max(0, a1 - 25):a1]
                if not len(pre) or (top and pre.min() > v[0] * (1 - 0.06 * s_)) or (not top and pre.max() < v[0] * (1 + 0.06 * s_)):
                    continue
                after = C[c3 + 1:n + 1]
                if len(after) and ((top and after.max() > ext * (1 + 0.02 * s_)) or (not top and after.min() < ext * (1 - 0.02 * s_))):
                    continue
                trig = [t for t in range(c3 + 1, n + 1) if (C[t] < neck if top else C[t] > neck)]
                if trig and n - trig[0] > 15:
                    continue
                sc = 62 + 15 * (1 - (max(v) - min(v)) / min(v) / PCFG["eq"]) + min(15, h * 100 / s_) + min(8, (c3 - a1) / 10)
                if best is None or sc > best[0]:
                    best = (sc, a1, b2, c3, neck, ext)
    if not best:
        return None
    sc, a1, b2, c3, neck, ext = best
    hgt = abs(neck - ext)
    pts = [[int(a1), float(A[a1])], [int(b2), float(A[b2])], [int(c3), float(A[c3])]]
    if top:
        return _mk("ttop", "Triple top", "PE", neck, neck + 0.5 * hgt, neck - hgt, sc, n, {"pts": pts, "neck": [[int(a1), neck], [int(n), neck]], "candles": int(n - a1)})
    return _mk("tbot", "Triple bottom", "CE", neck, neck - 0.5 * hgt, neck + hgt, sc, n, {"pts": pts, "neck": [[int(a1), neck], [int(n), neck]], "candles": int(n - a1)})


def triple_top(df, upto=None):
    return triple_bottom(df, upto, top=True)


def wedge(df, upto=None):
    """v196 two fitted trend lines through the swing highs / lows of the last 30–90 candles:
    Rising wedge (both up, converging) → PE on a close below the lower line · Falling wedge (both down, converging) → CE above the upper line ·
    Ascending channel (parallel, up) → PE on a lower-line break · Descending channel → CE on an upper-line break ·
    Broadening (megaphone, diverging) → trade the side price is breaking. Target = the widest part of the pattern (measured move)."""
    d, H, L, C, n = _cut(df, upto)
    if n < 60:
        return None
    best = None
    f = PCFG["flat"]
    s_ = PCFG.get("s", 1.0)
    for W in (30, 45, 60, 90):
        s = n - W
        hp = [i for i in _pivots(H, n, 3, W, "h") if i >= s]
        lp = [i for i in _pivots(L, n, 3, W, "l") if i >= s]
        if len(hp) < 2 or len(lp) < 2:
            continue
        hp, lp = hp[-4:], lp[-4:]
        mh, bh = np.polyfit(hp, H[hp], 1)
        ml, bl = np.polyfit(lp, L[lp], 1)
        px = float(C[-1])
        rh, rl = mh / px, ml / px
        x0 = min(hp[0], lp[0])
        up0, lo0, upn, lon = mh * x0 + bh, ml * x0 + bl, mh * n + bh, ml * n + bl
        w0, wn = up0 - lo0, upn - lon
        if w0 <= 0 or wn <= 0 or w0 / px < 0.03 * s_:
            continue
        tol = 0.015 * s_
        inside = np.mean([(L[i] >= (ml * i + bl) * (1 - tol)) and (H[i] <= (mh * i + bh) * (1 + tol)) for i in range(x0, n)])
        if inside < 0.8:
            continue
        ratio = wn / w0
        name = side = None
        if rh > f and rl > f and ratio < 0.8:
            name, side, lvl, stp = "Rising wedge", "PE", lon, upn
        elif rh < -f and rl < -f and ratio < 0.8:
            name, side, lvl, stp = "Falling wedge", "CE", upn, lon
        elif rh > f and rl > f and 0.8 <= ratio <= 1.25:
            name, side, lvl, stp = "Ascending channel (break down)", "PE", lon, lon + 0.5 * wn
        elif rh < -f and rl < -f and 0.8 <= ratio <= 1.25:
            name, side, lvl, stp = "Descending channel (break up)", "CE", upn, upn - 0.5 * wn
        elif rh > f and rl < -f and ratio > 1.3:
            up_half = px >= (upn + lon) / 2
            name = "Broadening (megaphone)"
            side, lvl, stp = ("CE", upn, upn - 0.5 * wn) if up_half else ("PE", lon, lon + 0.5 * wn)
        if not name:
            continue
        hgt = max(w0, wn)
        tgt = lvl + hgt if side == "CE" else lvl - hgt
        sc = 55 + 20 * inside + min(15, (len(hp) + len(lp)) * 2.5) + (8 if "wedge" in name else 0)
        if best is None or sc > best[0]:
            best = (sc, name, side, lvl, stp, tgt, x0, mh, bh, ml, bl, upn, lon)
    if not best:
        return None
    sc, name, side, lvl, stp, tgt, x0, mh, bh, ml, bl, upn, lon = best
    kind = "wedge" if "wedge" in name else "chan" if "channel" in name else "broad"
    return _mk(kind, name, side, lvl, stp, tgt, sc, n, {"upper": [[int(x0), float(mh * x0 + bh)], [int(n), float(upn)]],
                                                       "lower": [[int(x0), float(ml * x0 + bl)], [int(n), float(lon)]], "candles": int(n - x0)})


def rounding(df, upto=None):
    """v196 Rounding bottom (saucer) / rounding top: a quadratic fits the closes of the window well (R² ≥ 0.6) with the turn in the middle,
    depth 8–35 %, price back near the rim → breakout = close beyond the rim · target = rim ± depth."""
    d, H, L, C, n = _cut(df, upto)
    if n < 60:
        return None
    s_ = PCFG.get("s", 1.0)
    best = None
    for W in (40, 60, 90, 120):
        if n < W + 5:
            continue
        y = C[n - W:n + 1]
        x = np.arange(len(y))
        a2, a1, a0 = np.polyfit(x, y, 2)
        fit = a2 * x * x + a1 * x + a0
        ss = float(((y - y.mean()) ** 2).sum()) or 1.0
        r2 = 1 - float(((y - fit) ** 2).sum()) / ss
        if r2 < 0.72 or a2 == 0:
            continue
        vx = -a1 / (2 * a2)
        if not (0.3 * len(y) <= vx <= 0.7 * len(y)):
            continue
        top = a2 < 0
        seg_h, seg_l = H[n - W:n + 1], L[n - W:n + 1]
        rim = float(seg_l[: max(3, W // 7)].min()) if top else float(seg_h[: max(3, W // 7)].max())
        ext = float(seg_h.max()) if top else float(seg_l.min())
        depth = abs(rim - ext) / rim
        if not (0.08 * s_ <= depth <= 0.35 * s_ * 1.5):
            continue
        if abs(C[-1] / rim - 1) > 0.06 * s_:
            continue
        sc = 55 + 30 * (r2 - 0.72) / 0.28 + min(10, depth * 60 / s_) + min(5, W / 24)
        if best is None or sc > best[0]:
            best = (sc, W, top, rim, ext, vx, a2, a1, a0)
    if not best:
        return None
    sc, W, top, rim, ext, vx, a2, a1, a0 = best
    hgt = abs(rim - ext)
    pts = [[int(n - W + t), float(a2 * t * t + a1 * t + a0)] for t in range(0, W + 1, max(1, W // 12))]
    neck = [[int(n - W), rim], [int(n), rim]]
    if top:
        return _mk("rtop", "Rounding top", "PE", rim, rim + 0.4 * hgt, rim - hgt, sc, n, {"pts": pts, "neck": neck, "candles": int(W)})
    return _mk("rbot", "Rounding bottom", "CE", rim, rim - 0.4 * hgt, rim + hgt, sc, n, {"pts": pts, "neck": neck, "candles": int(W)})


HARM = {   # name: (AB/XA range, AD/XA range)   BC/AB 0.382–0.886 · CD/BC 1.13–2.618 for all
    "Gartley": ((0.55, 0.68), (0.74, 0.83)),
    "Bat": ((0.36, 0.52), (0.85, 0.92)),
    "Butterfly": ((0.74, 0.83), (1.24, 1.66)),
    "Crab": ((0.36, 0.64), (1.55, 1.70)),
}


def _zigzag(H, L, n, k=3, back=140):
    hp = [(i, "H") for i in _pivots(H, n, k, back, "h")]
    lp = [(i, "L") for i in _pivots(L, n, k, back, "l")]
    zz = []
    for i, t in sorted(hp + lp):
        v = H[i] if t == "H" else L[i]
        if zz and zz[-1][1] == t:
            if (t == "H" and v > zz[-1][2]) or (t == "L" and v < zz[-1][2]):
                zz[-1] = (i, t, v)
            continue
        zz.append((i, t, float(v)))
    return zz


def harmonic(df, upto=None):
    """v196 Harmonic XABCD (Gartley · Bat · Butterfly · Crab) and plain ABCD on zig-zag swing points (k = 3).
    D must be the latest swing (≤ 6 candles old) → buy (sell) signal = close beyond the D candle's high (low).
    SL beyond D · target = 61.8 % retracement of AD (T1 38.2 %). Fibonacci ratio windows as on the pattern posters."""
    d, H, L, C, n = _cut(df, upto)
    if n < 60:
        return None
    zz = _zigzag(H, L, n)
    if len(zz) < 4:
        return None
    best = None
    D = zz[-1]
    if n - D[0] > 6:
        return None
    bull = D[1] == "L"
    if len(zz) >= 5:
        X, A, B, Cc = zz[-5], zz[-4], zz[-3], zz[-2]
        XA = abs(A[2] - X[2])
        AB, BC, CD, AD = abs(A[2] - B[2]), abs(Cc[2] - B[2]), abs(D[2] - Cc[2]), abs(A[2] - D[2])
        if XA > 0 and AB > 0 and BC > 0:
            r_ab, r_bc, r_cd, r_ad = AB / XA, BC / AB, CD / BC, AD / XA
            if 0.382 <= r_bc <= 0.886 and 1.13 <= r_cd <= 2.618:
                for nm, ((a0, a1), (d0, d1)) in HARM.items():
                    if a0 <= r_ab <= a1 and d0 <= r_ad <= d1:
                        err = abs(r_ab - (a0 + a1) / 2) + abs(r_ad - (d0 + d1) / 2)
                        sc = 72 - 40 * err + (6 if nm in ("Gartley", "Bat") else 0)
                        if best is None or sc > best[0]:
                            best = (sc, nm, [X, A, B, Cc, D], AD)
    if best is None:
        A, B, Cc = zz[-4], zz[-3], zz[-2]
        AB, BC, CD = abs(A[2] - B[2]), abs(Cc[2] - B[2]), abs(D[2] - Cc[2])
        if AB > 0 and BC > 0 and 0.58 <= BC / AB <= 0.82 and 1.2 <= CD / BC <= 1.7 and 0.85 <= CD / AB <= 1.2:
            best = (62 - 30 * abs(CD / AB - 1), "ABCD", [A, B, Cc, D], abs(A[2] - D[2]))
    if not best:
        return None
    sc, nm, P, AD = best
    Di = P[-1][0]
    lvl = float(H[Di:n + 1].max()) if bull else float(L[Di:n + 1].min())
    a_ = float(np.mean(H[max(0, n - 14):n + 1] - L[max(0, n - 14):n + 1]))
    stp = P[-1][2] - 0.3 * a_ if bull else P[-1][2] + 0.3 * a_
    tgt = P[-1][2] + 0.618 * AD if bull else P[-1][2] - 0.618 * AD
    if (bull and tgt <= lvl) or (not bull and tgt >= lvl):
        return None
    labs = ["X", "A", "B", "C", "D"][-len(P):]
    full = ("Bullish " if bull else "Bearish ") + nm
    return _mk("harm", full, "CE" if bull else "PE", lvl, stp, tgt, sc, n,
               {"pts": [[int(i), float(v)] for i, t, v in P], "labels": labs, "candles": int(n - P[0][0]),
                "t1": round(P[-1][2] + (0.382 if bull else -0.382) * AD, 2)})


DETECTORS = (cup_handle, range_box, double_bottom, double_top, head_shoulders, inv_head_shoulders, triangle, flag,
             triple_bottom, triple_top, wedge, rounding, harmonic)
REVERSAL = ("dbot", "dtop", "hs", "ihs", "tbot", "ttop", "wedge", "rbot", "rtop", "harm", "broad")


def _status(p, df):
    c = float(df["close"].iloc[-1])
    lvl = p["level"]
    side = p.setdefault("side", "CE")
    bull = side == "CE"
    p["dist"] = round(((c / lvl - 1) if bull else (lvl / c - 1)) * 100, 1)
    C = df["close"].values
    trig = (c > lvl) if bull else (c < lvl)
    if trig:
        first = None
        for k in range(1, min(len(C), 40)):
            if (C[-k - 1] <= lvl) if bull else (C[-k - 1] >= lvl):
                first = k
                break
        p["since"] = first
        p["status"] = "BREAKOUT" if first is not None and first <= CFG["fresh"] else "EXTENDED"
        if p.get("failed"):
            p["status"] = "FAILED"
        p["pullback"] = bool(p["status"] in ("BREAKOUT", "EXTENDED") and (first or 0) >= 2 and 0 <= p["dist"] <= 2.0)
    else:
        p["status"] = "FAILED" if p.get("failed") else "FORMING"
        p["pullback"] = False
    p["reversal"] = p.get("kind") in REVERSAL
    return p


def _py(x):
    if isinstance(x, dict):
        return {k: _py(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_py(v) for v in x]
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.floating):
        return float(x)
    return x


TF_SCALE = {"1m": 0.08, "5m": 0.15, "15m": 0.22, "1h": 0.35, "4h": 0.6, "1D": 1.0, "1W": 1.8}
_TFL = __import__("threading").RLock()
_BASE = (dict(CFG), dict(PCFG))


def analyze(df, sym=None, tf="1D"):
    """any timeframe: the same detectors with every %-threshold scaled for the candle size (5m 0.15× · 15m 0.22× · 1h 0.35× · 1W 1.8×)."""
    s_ = TF_SCALE.get(tf, 1.0)
    if s_ == 1.0:
        return _analyze(df, sym)
    with _TFL:
        c0, p0 = _BASE
        CFG.update(depth_lo=c0["depth_lo"] * s_, depth_hi=c0["depth_hi"] * s_, rim_tol=c0["rim_tol"] * s_, box_w=c0["box_w"] * s_,
                   touch=c0["touch"] * s_)
        PCFG.update(eq=p0["eq"] * s_, min_h=p0["min_h"] * s_, flat=p0["flat"] * s_, pole=p0["pole"] * s_, s=s_)
        try:
            a = _analyze(df, sym)
        finally:
            CFG.update(c0)
            PCFG.clear()
            PCFG.update(p0)
    if a:
        a["tf"] = tf
        for p in a["all"]:
            p["chips"] = [c for c in p.get("chips") or [] if "52-week" not in c] + [f"⏱ {tf}"]
    return a


def _analyze(df, sym=None):
    """→ {"best": pattern or None, "all": [...], "ctx", "trend"} for one stock (OHLCV, oldest → newest)."""
    if df is None or len(df) < 80:
        return None
    df = df[~df.index.duplicated()].sort_index()
    out = []
    for f in DETECTORS:
        try:
            p = f(df)
        except Exception:
            p = None
        if p:
            out.append(_status(p, df))
    ctx = _ctx(df)
    tr = trend_res(df)
    for p in out:
        chips = []
        bull = p.get("side", "CE") == "CE"
        if bull and p.get("kind") not in REVERSAL and ctx["prior_rise"] and ctx["prior_rise"] >= 20:
            chips.append(f"↗ continuation after a {ctx['prior_rise']:.0f}% rise")
        if (p.get("vdry") is not None and p["vdry"] < 0.85) or (ctx["dry"] is not None and ctx["dry"] < 0.8):
            chips.append("▮ volume drying up")
        if p.get("kind") in REVERSAL:
            chips.append("🔄 reversal pattern")
        if not bull:
            chips.append("🔻 bearish — PE side")
        if bull and ctx["below_hi52"] <= 5:
            chips.append(f"▲ {ctx['below_hi52']}% below 52-week high")
        chips.append(f"◷ {p['candles']} candles")
        p["chips"] = chips
        if bull and p.get("kind") not in REVERSAL:
            p["score"] = int(min(100, p["score"] + (5 if ctx["below_hi52"] <= 5 else 0) + (5 if (ctx["prior_rise"] or 0) >= 25 else 0)))
    out.sort(key=lambda p: ({"BREAKOUT": 0, "FORMING": 1, "EXTENDED": 2, "FAILED": 3}[p["status"]], -p["score"]))
    K = df.tail(260)
    off = len(df) - len(K)
    for p in out:                                               # indices → positions inside the last-260 window the UI draws
        for k in ("lft", "bot", "r", "n", "s", "e", "breakout_i", "retest_i"):
            if p.get(k) is not None:
                p[k] = int(p[k]) - off
        for k in ("pts", "neck", "upper", "lower"):
            if p.get(k):
                p[k] = [[int(a) - off, b] for a, b in p[k]]
        if p.get("flag"):
            p["flag"] = [int(v) - off for v in p["flag"]]
    if tr:
        tr = dict(tr, a=tr["a"] - off, b=tr["b"] - off)
    return _py({"sym": sym, "best": out[0] if out else None, "all": out, "ctx": ctx, "trend": tr, "close": round(float(df["close"].iloc[-1]), 2),
            "date": str(df.index[-1].date()),
            "daily": [[(str(t.date()) if (t.hour, t.minute) == (0, 0) else t.strftime("%Y-%m-%d %H:%M")), round(float(r.open), 2), round(float(r.high), 2),
                       round(float(r.low), 2), round(float(r.close), 2), float(getattr(r, "volume", 0) or 0), str(t.date())] for t, r in K.iterrows()]})


def backtest(dfs, horizon=None):
    """walk-forward base rate for EVERY pattern: on each day the close crosses its 20-day high (bullish) or low (bearish), detect the
    patterns with data up to that day only; if one triggers THAT day, follow the next `horizon` sessions: target first = win, stop first
    = loss, neither = exit at the close. Keyed by pattern name."""
    from collections import defaultdict
    horizon = horizon or CFG["bt_days"]
    res = defaultdict(list)
    for sym, df in dfs.items():
        try:
            df = df[~df.index.duplicated()].sort_index()
            H, L, C = df["high"].values, df["low"].values, df["close"].values
            if len(C) < 200:
                continue
            hi20 = pd.Series(H).rolling(20).max().shift(1).values
            lo20 = pd.Series(L).rolling(20).min().shift(1).values
            last = {"CE": -99, "PE": -99}
            for t in range(160, len(C) - 1):
                up = C[t] > hi20[t] and C[t - 1] <= hi20[t - 1]
                dn = C[t] < lo20[t] and C[t - 1] >= lo20[t - 1]
                if not (up or dn):
                    continue
                side = "CE" if up else "PE"
                if t - last[side] < 10:
                    continue
                for f in DETECTORS:
                    try:
                        p = f(df, upto=t)
                    except Exception:
                        p = None
                    if not p or p.get("side", "CE") != side:
                        continue
                    lvl = p["level"]
                    if side == "CE" and not (C[t] > lvl >= C[t - 1] * 0.995):
                        continue
                    if side == "PE" and not (C[t] < lvl <= C[t - 1] * 1.005):
                        continue
                    pl = p["plan"]
                    e, st, tg = C[t], pl["stop"], pl["target"]
                    if (side == "CE" and not (st < e < tg)) or (side == "PE" and not (tg < e < st)):
                        continue
                    out, r, days = "OPEN", None, None
                    for k in range(t + 1, min(len(C), t + 1 + horizon)):
                        if (side == "CE" and L[k] <= st) or (side == "PE" and H[k] >= st):
                            out, r, days = "STOP", -1.0, k - t
                            break
                        if (side == "CE" and H[k] >= tg) or (side == "PE" and L[k] <= tg):
                            out, r, days = "TARGET", abs(tg - e) / abs(e - st), k - t
                            break
                    if r is None:
                        k = min(len(C) - 1, t + horizon)
                        r = (C[k] - e) / (e - st)
                    res[p["name"]].append({"sym": sym, "date": str(df.index[t].date()), "out": out, "r": round(float(r), 2), "days": days})
                    last[side] = t
        except Exception:
            continue
    S = {}
    for k, v in res.items():
        done = [x for x in v if x["out"] != "OPEN"]
        S[k] = {"n": len(v), "target": sum(1 for x in done if x["out"] == "TARGET"), "stop": sum(1 for x in done if x["out"] == "STOP"),
                "win": round(sum(1 for x in done if x["out"] == "TARGET") / len(done) * 100) if done else None,
                "avg_r": round(float(np.mean([x["r"] for x in v])), 2) if v else None, "horizon": horizon,
                "days_t": int(np.median([x["days"] for x in v if x["out"] == "TARGET"])) if any(x["out"] == "TARGET" for x in v) else None,
                "days_s": int(np.median([x["days"] for x in v if x["out"] == "STOP"])) if any(x["out"] == "STOP" for x in v) else None}
    return S
