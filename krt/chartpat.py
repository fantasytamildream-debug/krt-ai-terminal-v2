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


def _status(p, df):
    c = float(df["close"].iloc[-1])
    lvl = p["level"]
    p["dist"] = round((c / lvl - 1) * 100, 1)
    C = df["close"].values
    if c > lvl:
        first = None
        for k in range(1, min(len(C), 40)):
            if C[-k - 1] <= lvl:
                first = k
                break
        p["since"] = first
        p["status"] = "BREAKOUT" if first is not None and first <= CFG["fresh"] else "EXTENDED" if first is None or first > CFG["fresh"] else "BREAKOUT"
        if p.get("failed"):
            p["status"] = "FAILED"
    else:
        p["status"] = "FAILED" if p.get("failed") else "FORMING"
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


def analyze(df, sym=None):
    """→ {"best": pattern or None, "all": [...], "ctx", "trend"} for one stock (daily OHLCV, oldest → newest)."""
    if df is None or len(df) < 80:
        return None
    df = df[~df.index.duplicated()].sort_index()
    out = []
    for f in (cup_handle, range_box):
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
        if ctx["prior_rise"] and ctx["prior_rise"] >= 20:
            chips.append(f"↗ continuation after a {ctx['prior_rise']:.0f}% rise")
        if (p.get("vdry") is not None and p["vdry"] < 0.85) or (ctx["dry"] is not None and ctx["dry"] < 0.8):
            chips.append("▮ volume drying up")
        if ctx["below_hi52"] <= 5:
            chips.append(f"▲ {ctx['below_hi52']}% below 52-week high")
        chips.append(f"◷ {p['candles']} candles")
        p["chips"] = chips
        p["score"] = int(min(100, p["score"] + (5 if ctx["below_hi52"] <= 5 else 0) + (5 if (ctx["prior_rise"] or 0) >= 25 else 0)))
    out.sort(key=lambda p: ({"BREAKOUT": 0, "FORMING": 1, "EXTENDED": 2, "FAILED": 3}[p["status"]], -p["score"]))
    K = df.tail(260)
    off = len(df) - len(K)
    for p in out:                                               # indices → positions inside the last-260 window the UI draws
        for k in ("lft", "bot", "r", "n", "s", "e", "breakout_i", "retest_i"):
            if p.get(k) is not None:
                p[k] = int(p[k]) - off
    if tr:
        tr = dict(tr, a=tr["a"] - off, b=tr["b"] - off)
    return _py({"sym": sym, "best": out[0] if out else None, "all": out, "ctx": ctx, "trend": tr, "close": round(float(df["close"].iloc[-1]), 2),
            "date": str(df.index[-1].date()),
            "daily": [[str(t.date()), round(float(r.open), 2), round(float(r.high), 2), round(float(r.low), 2), round(float(r.close), 2),
                       float(getattr(r, "volume", 0) or 0)] for t, r in K.iterrows()]})


def backtest(dfs, horizon=None):
    """walk-forward base rate: at every day where the close crosses above its 20-day high, detect patterns with data up to that day only;
    if one breaks out THAT day, follow the next `horizon` sessions: target first = win, stop first = loss, neither = open (exit at close)."""
    horizon = horizon or CFG["bt_days"]
    res = {"cup": [], "box": []}
    for sym, df in dfs.items():
        try:
            df = df[~df.index.duplicated()].sort_index()
            H, L, C = df["high"].values, df["low"].values, df["close"].values
            if len(C) < 200:
                continue
            hi20 = pd.Series(H).rolling(20).max().shift(1).values
            last = -99
            for t in range(160, len(C) - 1):
                if not (C[t] > hi20[t] and C[t - 1] <= hi20[t - 1]) or t - last < 10:
                    continue
                for f in (cup_handle, range_box):
                    p = f(df, upto=t)
                    if not p or not (C[t] > p["level"] >= C[t - 1] * 0.995):
                        continue
                    pl = p["plan"]
                    e, st, tg = C[t], pl["stop"], pl["target"]
                    if st >= e:
                        continue
                    out, r = "OPEN", None
                    for k in range(t + 1, min(len(C), t + 1 + horizon)):
                        if L[k] <= st:
                            out, r = "STOP", -1.0
                            break
                        if H[k] >= tg:
                            out, r = "TARGET", (tg - e) / (e - st)
                            break
                    if r is None:
                        k = min(len(C) - 1, t + horizon)
                        r = (C[k] - e) / (e - st)
                    res[p["kind"]].append({"sym": sym, "date": str(df.index[t].date()), "out": out, "r": round(float(r), 2)})
                    last = t
        except Exception:
            continue
    S = {}
    for k, v in res.items():
        done = [x for x in v if x["out"] != "OPEN"]
        S[k] = {"n": len(v), "target": sum(1 for x in done if x["out"] == "TARGET"), "stop": sum(1 for x in done if x["out"] == "STOP"),
                "win": round(sum(1 for x in done if x["out"] == "TARGET") / len(done) * 100) if done else None,
                "avg_r": round(float(np.mean([x["r"] for x in v])), 2) if v else None, "horizon": horizon}
    return S
