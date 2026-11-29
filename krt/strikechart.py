"""📈 v157 SMART STRIKE CHART INTELLIGENCE ENGINE (V3.0) — evidence-based analysis of ONE option strike.

Every number comes from the strike's own candles (and its underlying's), never from a fixed table:
  levels      · swing pivots (5m / 15m / 1h) + previous day / week + opening range + equal highs/lows + FVGs + gaps +
                round numbers + S/R flips → merged into zones and ranked (touches · wick rejection · volume · recency · timeframe)
  structure   · HH / HL / LH / LL · BOS · CHOCH / MSS · liquidity sweeps · order blocks · retests — confirmed pivots only (no repaint)
  breakout    · RESISTANCE TESTING → BREAKOUT CONFIRMED (close + body + volume mandatory, ≥ 2 of momentum / underlying / VWAP /
                1h / OI) or CAUTION — WEAK BREAKOUT;  support: TESTING / REVERSAL CONFIRMED / BREAKDOWN CONFIRMED
  targets     · the next 3 real levels above (never invented) · probability = empirical first-passage on this strike's own
                history: how often price went that far (in ATR) before the stop, inside the stated horizon. n < 30 → unavailable
  rejection   · historical tests of levels on this strike: breakout / rejection / unresolved inside 6 bars (n shown)
  traps       · bull / bear trap · false breakout · failed retest · liquidity grab · exhaustion · volume divergence · premium decay
  quality     · 0–100 (structure 20 · S/R 15 · volume 15 · OI 15 · underlying 15 · VWAP 10 · momentum 5 · spread 5), scored only
                on data that exists · separate from probability
  jackpot     · mandatory conditions + score ≥ 90 · early watch ladder WATCH → DEVELOPING → CONFIRMED → ACTIVE → TARGET HIT /
                WEAKENING / INVALIDATED
  backtest    · the breakout method replayed on this strike's past bars (T1/T2/T3/SL/false-breakout rates, expectancy after costs)
"""
import math

import numpy as np
import pandas as pd

from .trident import resample, _ema, _atr

VERSION = "SCI v3.1"
CFG = {"risk": 2500, "k": 3, "zone_atr": 0.35, "test_atr": 0.5, "rvol_brk": 1.3, "rvol_jp": 1.5, "body": 0.5, "min_n": 30,
       "min_tests": 15, "spread_max": 3.0, "cost_fixed": 47.0, "cost_pct": 0.0015, "slip_pct": 0.005, "theta_max": 0.06,
       "jp_score": 90, "horizon_min": 60, "test_win": 6}


# ───────────────────────── helpers ─────────────────────────
def _rvol(d, n=20):
    if "volume" not in d.columns or float(d["volume"].tail(n).sum() or 0) <= 0:
        return None
    v = d["volume"].astype(float)
    return v / v.rolling(n, min_periods=5).mean().shift(1)


def _vwap(d):
    tp = (d["high"] + d["low"] + d["close"]) / 3
    day = d.index.normalize()
    if "volume" in d.columns and float(d["volume"].sum() or 0) > 0:
        v = d["volume"].astype(float).replace(0, np.nan).fillna(1e-9)
        return (tp * v).groupby(day).cumsum() / v.groupby(day).cumsum()
    return tp.groupby(day).expanding().mean().reset_index(level=0, drop=True)


def _trend(d):
    if d is None or len(d) < 22:
        return None
    e = _ema(d["close"], 20)
    up = float(d["close"].iloc[-1]) > float(e.iloc[-1])
    sl = float(e.iloc[-1] - e.iloc[-4])
    return "Bullish" if up and sl > 0 else "Bearish" if not up and sl < 0 else "Neutral"


def _rsi(c, n=14):
    dd = c.diff()
    up = dd.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-dd.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def pivots(d, k):
    """→ (highs, lows) as lists of (bar_index, price, known_at_index). A pivot is only usable from known_at (k bars later)."""
    H, L = d["high"].values, d["low"].values
    hi, lo = [], []
    for j in range(k, len(d) - k):
        if H[j] >= H[j - k:j + k + 1].max() and H[j] > H[j - 1]:
            hi.append((j, float(H[j]), j + k))
        if L[j] <= L[j - k:j + k + 1].min() and L[j] < L[j - 1]:
            lo.append((j, float(L[j]), j + k))
    return hi, lo


def _day_hl(d):
    g = d.groupby(d.index.date)
    return {day: (float(x["high"].max()), float(x["low"].min()), float(x["close"].iloc[-1]), float(x["open"].iloc[0])) for day, x in g}


def _step(px):
    return 100 if px > 2000 else 50 if px > 500 else 10 if px > 100 else 5 if px > 30 else 1


# ───────────────────────── 2 · level detection ─────────────────────────
def level_ctx(d):
    """pre-computed per-day facts so zones_at() stays cheap when it runs once per bar (backtest / tests)."""
    dates = np.array(d.index.date)
    hm = np.array(d.index.strftime("%H:%M"))
    dhl = _day_hl(d)
    orm = {}
    for day in sorted(set(dates)):
        m = (dates == day) & (hm < "09:45")
        if m.sum() >= 3:
            orm[day] = (float(d["high"].values[m].max()), float(d["low"].values[m].min()))
    days = sorted(dhl)
    prev = {day: (dhl[days[k - 1]] if k else None) for k, day in enumerate(days)}
    return {"dates": dates, "hm": hm, "dhl": dhl, "orm": orm, "prev": prev}


def zones_at(d, i, P, atr, ctx=None, extra=None):
    """Zones known at bar i (only pivots confirmed by bar i + previous-day levels + today's opening range after 09:45)."""
    hi, lo = P
    a = float(atr.iloc[i]) if pd.notna(atr.iloc[i]) else float((d["high"] - d["low"]).iloc[max(0, i - 20):i + 1].mean())
    px = float(d["close"].iloc[i])
    tol = max(CFG["zone_atr"] * a, px * 0.004)
    lv = [(p, "H", j) for j, p, k in hi if k <= i][-60:] + [(p, "L", j) for j, p, k in lo if k <= i][-60:]
    if ctx:
        day = ctx["dates"][i]
        pv = ctx["prev"].get(day)
        if pv:
            lv += [(pv[0], "PDH", i), (pv[1], "PDL", i)]
        if ctx["hm"][i] >= "09:45" and day in ctx["orm"]:
            lv += [(ctx["orm"][day][0], "ORH", i), (ctx["orm"][day][1], "ORL", i)]
    lv += list(extra or [])
    lv.sort(key=lambda x: x[0])
    Z = []
    for p, tag, j in lv:
        if Z and p - Z[-1]["hi"] <= tol and p - Z[-1]["lo"] <= 2 * tol:      # cap the width → no chain-merged giant zones
            z = Z[-1]
            z["hi"], z["n"] = max(z["hi"], p), z["n"] + 1
            z["tags"].add(tag)
            z["kinds"].append(tag)
            z["last"] = max(z["last"], j)
            z["ps"].append(p)
        else:
            Z.append({"lo": p, "hi": p, "n": 1, "tags": {tag}, "kinds": [tag], "last": j, "ps": [p]})
    for z in Z:
        z["mid"] = round(float(np.mean(z["ps"])), 2)
        z["lo"], z["hi"] = round(z["lo"], 2), round(z["hi"], 2)
        z["strong"] = z["n"] >= 2 or bool(z["tags"] & {"PDH", "PDL", "PWH", "PWL"})
    return Z, a


def rank_levels(d, Z, a, i, frames=None):
    """Touch episodes · wick rejection · volume at touches · recency · higher-timeframe pivots → score, MAJOR / MINOR."""
    H, L, O, C = (d[c].values for c in ("high", "low", "open", "close"))
    rv = _rvol(d)
    rvv = rv.values if rv is not None else None
    htf = {}
    for lab, f in (frames or {}).items():
        if f is not None and len(f) > 10:
            ph, pl = pivots(f, 2)
            htf[lab] = [p for _, p, _ in ph] + [p for _, p, _ in pl]
    px = float(C[i])
    for z in Z:
        lo_, hi_ = z["lo"] - 0.15 * a, z["hi"] + 0.15 * a
        touch, rej, vol, last, inside = 0, [], [], None, False
        for j in range(max(0, i - 600), i + 1):
            hit = (H[j] >= lo_ and L[j] <= hi_)
            if hit and not inside:
                touch += 1
                last = j
                body_top, body_bot = max(O[j], C[j]), min(O[j], C[j])
                rej.append(max(H[j] - body_top, body_bot - L[j]) / a if a else 0)
                if rvv is not None and np.isfinite(rvv[j]):
                    vol.append(rvv[j])
            inside = hit
        tfs = [lab for lab, ps in htf.items() if any(lo_ <= p <= hi_ for p in ps)]
        tag_b = sum({"PDH": 2, "PDL": 2, "PWH": 3, "PWL": 3, "ORH": 1, "ORL": 1, "PSY": 0.5, "FVG": 1, "GAP": 1}.get(t, 0) for t in z["tags"])
        if "H" in z["tags"] and "L" in z["tags"]:
            z["tags"].add("FLIP")
            tag_b += 2
        rec = 1.0 / (1 + (i - (last if last is not None else i - 600)) / 75)
        z.update(touches=touch, rej=round(float(np.mean(rej)), 2) if rej else 0.0, vol=round(float(np.mean(vol)), 2) if vol else None,
                 tfs=tfs, recency=round(rec, 2))
        z["score"] = round(1.5 * min(touch, 6) + 3 * min(z["rej"], 1.5) + (min(z["vol"], 3) if z["vol"] else 0) + 3 * rec + 2 * len(tfs)
                           + tag_b + 1.5 * (z["n"] - 1), 2)
        z["eq"] = "EQH · buy-side liquidity" if z["kinds"].count("H") >= 2 and px < z["lo"] else \
                  "EQL · sell-side liquidity" if z["kinds"].count("L") >= 2 and px > z["hi"] else None
    sc = sorted(z["score"] for z in Z)
    cut = sc[int(len(sc) * 0.6)] if sc else 0
    for z in Z:
        z["major"] = bool(z["score"] >= cut and (z["touches"] >= 2 or z["tags"] & {"PDH", "PDL", "PWH", "PWL"}))
    return Z


def fvgs(d, look=150):
    """Unfilled fair value gaps (3-candle imbalance) — known from the 3rd candle on, removed once price trades through."""
    out = []
    H, L = d["high"].values, d["low"].values
    n = len(d)
    for j in range(max(2, n - look), n):
        if L[j] > H[j - 2]:
            top, bot = float(L[j]), float(H[j - 2])
            if not (L[j + 1:].min() <= bot if j + 1 < n else False):
                out.append({"kind": "bull", "top": round(top, 2), "bot": round(bot, 2), "t": d.index[j - 1].strftime("%Y-%m-%d %H:%M")})
        if H[j] < L[j - 2]:
            top, bot = float(L[j - 2]), float(H[j])
            if not (H[j + 1:].max() >= top if j + 1 < n else False):
                out.append({"kind": "bear", "top": round(top, 2), "bot": round(bot, 2), "t": d.index[j - 1].strftime("%Y-%m-%d %H:%M")})
    return out[-3:]


# ───────────────────────── 8 · smart-money structure ─────────────────────────
def structure(d, a_series, k=2):
    ph, pl = pivots(d, k)
    ev, labels = [], []
    C, O, H, L = (d[c].values for c in ("close", "open", "high", "low"))
    pts = sorted([(j, p, kk, "H") for j, p, kk in ph] + [(j, p, kk, "L") for j, p, kk in pl])
    lh = ll = None
    for j, p, kk, t in pts:
        if t == "H":
            lab = None if lh is None else ("HH" if p > lh else "LH")
            lh = p
        else:
            lab = None if ll is None else ("HL" if p > ll else "LL")
            ll = p
        if lab:
            labels.append({"t": d.index[j].strftime("%Y-%m-%d %H:%M"), "i": j, "p": round(p, 2), "lab": lab, "known": d.index[min(kk, len(d) - 1)].strftime("%H:%M")})
    trend = None
    last_h = last_l = None
    hi_i = lo_i = 0
    obs = []
    for i in range(1, len(d)):
        while hi_i < len(ph) and ph[hi_i][2] <= i:
            last_h = ph[hi_i]
            hi_i += 1
        while lo_i < len(pl) and pl[lo_i][2] <= i:
            last_l = pl[lo_i]
            lo_i += 1
        a = float(a_series.iloc[i]) if pd.notna(a_series.iloc[i]) else 0
        rng = H[i] - L[i]
        disp = a and abs(C[i] - O[i]) >= 0.6 * rng and rng >= 1.2 * a
        if last_h and C[i] > last_h[1] >= C[i - 1]:
            kind = "BOS" if trend in (None, "bull") else ("MSS" if disp else "CHOCH")
            ev.append({"t": d.index[i].strftime("%Y-%m-%d %H:%M"), "i": i, "p": round(last_h[1], 2), "kind": kind, "dir": "bull"})
            trend = "bull"
            for j in range(i - 1, max(0, i - 7), -1):
                if C[j] < O[j]:
                    obs.append({"dir": "bull", "top": round(float(H[j]), 2), "bot": round(float(L[j]), 2), "t": d.index[j].strftime("%Y-%m-%d %H:%M"), "i": j})
                    break
        elif last_l and C[i] < last_l[1] <= C[i - 1]:
            kind = "BOS" if trend in (None, "bear") else ("MSS" if disp else "CHOCH")
            ev.append({"t": d.index[i].strftime("%Y-%m-%d %H:%M"), "i": i, "p": round(last_l[1], 2), "kind": kind, "dir": "bear"})
            trend = "bear"
            for j in range(i - 1, max(0, i - 7), -1):
                if C[j] > O[j]:
                    obs.append({"dir": "bear", "top": round(float(H[j]), 2), "bot": round(float(L[j]), 2), "t": d.index[j].strftime("%Y-%m-%d %H:%M"), "i": j})
                    break
        elif last_h and H[i] > last_h[1] and C[i] < last_h[1]:
            ev.append({"t": d.index[i].strftime("%Y-%m-%d %H:%M"), "i": i, "p": round(last_h[1], 2), "kind": "BSL SWEEP", "dir": "bear"})
        elif last_l and L[i] < last_l[1] and C[i] > last_l[1]:
            ev.append({"t": d.index[i].strftime("%Y-%m-%d %H:%M"), "i": i, "p": round(last_l[1], 2), "kind": "SSL SWEEP", "dir": "bull"})
    for e in [x for x in ev if x["kind"] in ("BOS", "CHOCH", "MSS")][-4:]:
        lvl = e["p"]
        for i in range(e["i"] + 2, min(len(d), e["i"] + 25)):
            a = float(a_series.iloc[i]) if pd.notna(a_series.iloc[i]) else 0
            if e["dir"] == "bull" and L[i] <= lvl + 0.2 * a and C[i] > lvl:
                ev.append({"t": d.index[i].strftime("%Y-%m-%d %H:%M"), "i": i, "p": lvl, "kind": "RETEST", "dir": "bull"})
                break
            if e["dir"] == "bear" and H[i] >= lvl - 0.2 * a and C[i] < lvl:
                ev.append({"t": d.index[i].strftime("%Y-%m-%d %H:%M"), "i": i, "p": lvl, "kind": "RETEST", "dir": "bear"})
                break
    live_ob = []
    for ob in obs[-6:]:
        later = C[ob["i"] + 1:]
        if ob["dir"] == "bull" and (later < ob["bot"]).any():
            continue
        if ob["dir"] == "bear" and (later > ob["top"]).any():
            continue
        live_ob.append(ob)
    ev.sort(key=lambda e: e["i"])
    return {"labels": labels[-6:], "events": ev[-6:], "trend": trend, "obs": live_ob[-2:]}


# ───────────────────────── 6 · probabilities (empirical first passage) ─────────────────────────
def first_passage(d, atr, up_mult, dn_mult, H, mask=None):
    """Share of past start bars where price rose up_mult×ATR before falling dn_mult×ATR within H bars of the SAME session."""
    hi, lo, c = d["high"].values, d["low"].values, d["close"].values
    days = d.index.normalize().values
    A = atr.values
    n = len(d)
    hit = tot = 0
    for s in range(20, n - 1):
        if mask is not None and not mask[s]:
            continue
        a = A[s]
        if not np.isfinite(a) or a <= 0:
            continue
        end = s + H
        if end >= n or days[end] != days[s]:
            continue
        up, dn = c[s] + up_mult * a, c[s] - dn_mult * a
        res = None
        for j in range(s + 1, end + 1):
            if lo[j] <= dn:
                res = 0
                break
            if hi[j] >= up:
                res = 1
                break
        tot += 1
        hit += res == 1
    return (hit / tot if tot else None), tot


def level_tests(d, atr, Zs, win=6):
    """Historical tests of the levels known at each bar: up-tests of resistance → breakout / rejection / unresolved;
    down-tests of support → bounce / breakdown / unresolved (inside `win` bars of the same session). Bucketed by strength."""
    C, H, L = d["close"].values, d["high"].values, d["low"].values
    days = d.index.normalize().values
    res = {"R": {"strong": [0, 0, 0], "weak": [0, 0, 0]}, "S": {"strong": [0, 0, 0], "weak": [0, 0, 0]}}
    for i in range(25, len(d) - 1):
        Z, a = Zs[i]
        if not Z or not a:
            continue
        r = min((z for z in Z if z["lo"] > C[i - 1]), key=lambda z: z["lo"], default=None)
        s = max((z for z in Z if z["hi"] < C[i - 1]), key=lambda z: z["hi"], default=None)
        end = min(len(d) - 1, i + win)
        if r and H[i] >= r["lo"] - 0.15 * a and C[i - 1] < r["lo"] - 0.15 * a:
            o = 2
            for j in range(i, end + 1):
                if days[j] != days[i]:
                    break
                if C[j] > r["hi"] + 0.1 * a:
                    o = 0
                    break
                if C[j] < r["lo"] - a:
                    o = 1
                    break
            res["R"]["strong" if r["strong"] else "weak"][o] += 1
        if s and L[i] <= s["hi"] + 0.15 * a and C[i - 1] > s["hi"] + 0.15 * a:
            o = 2
            for j in range(i, end + 1):
                if days[j] != days[i]:
                    break
                if C[j] < s["lo"] - 0.1 * a:
                    o = 1
                    break
                if C[j] > s["hi"] + a:
                    o = 0
                    break
            res["S"]["strong" if s["strong"] else "weak"][o] += 1
    return res


def _tri(v):
    n = sum(v)
    if n < CFG["min_tests"]:
        return {"n": n, "ok": False}
    return {"n": n, "ok": True, "a": round(v[0] / n * 100), "b": round(v[1] / n * 100), "u": round(v[2] / n * 100)}


# ───────────────────────── 22 · breakout method replayed on this strike ─────────────────────────
def breakout_signals(d, atr, Zs, rv, ul_ok=None):
    C, O, H, L = (d[c].values for c in ("close", "open", "high", "low"))
    sig = []
    for i in range(25, len(d)):
        Z, a = Zs[i - 1]
        if not Z or not a:
            continue
        r = min((z for z in Z if z["hi"] >= C[i - 1]), key=lambda z: z["lo"], default=None)
        if not r or C[i] <= r["hi"] + 0.05 * a or C[i - 1] > r["hi"]:
            continue
        rng = H[i] - L[i]
        body = abs(C[i] - O[i]) / rng if rng else 0
        rvi = float(rv.iloc[i]) if rv is not None and pd.notna(rv.iloc[i]) else None
        if body < CFG["body"] or C[i] < O[i] or (rvi is not None and rvi < CFG["rvol_brk"]):
            continue
        above = sorted([z for z in Z if z["lo"] > C[i] + 0.2 * a], key=lambda z: z["lo"])[:3]
        sig.append({"i": i, "level": r["hi"], "lo": r["lo"], "sl": round(r["lo"] - 0.3 * a, 2), "entry": float(C[i]),
                    "targets": [z["mid"] for z in above], "rvol": rvi, "body": body, "a": a,
                    "jp": bool((rvi or 0) >= CFG["rvol_jp"] and body >= 0.6 and (ul_ok is None or ul_ok[i]))})
    return sig


def _outcome(d, s, H=None):
    C, Hh, L = d["close"].values, d["high"].values, d["low"].values
    days = d.index.normalize().values
    i, n = s["i"], len(d)
    got, sl_hit, amb, false_b = 0, False, False, False
    last = i
    for j in range(i + 1, n):
        if days[j] != days[i] or (H and j > i + H):
            break
        last = j
        tg_now = sum(1 for t in s["targets"] if Hh[j] >= t)
        if L[j] <= s["sl"]:
            sl_hit = True
            amb = tg_now > got
            break
        got = max(got, tg_now)
        if j <= i + 3 and C[j] < s["lo"]:
            false_b = True
    R = s["entry"] - s["sl"]
    if sl_hit and got == 0:
        r = -1.0
    elif got >= 1:
        r = (s["targets"][0] - s["entry"]) / R if R > 0 else 0
    else:
        r = (C[last] - s["entry"]) / R if R > 0 else 0
    return {"t": got, "sl": sl_hit, "amb": amb, "false": false_b, "r": r, "bars": last - i}


def backtest(d, atr, Zs, rv, ul_ok=None):
    sig = breakout_signals(d, atr, Zs, rv, ul_ok)
    today = d.index[-1].date()
    past = [s for s in sig if d.index[s["i"]].date() < today]

    def agg(S):
        if not S:
            return {"n": 0}
        O_ = [_outcome(d, s) for s in S]
        n = len(O_)
        rr = [o["r"] - 0.1 for o in O_]
        eq = np.cumsum(rr)
        w = [x for x in rr if x > 0]
        l_ = [x for x in rr if x <= 0]
        nt = lambda k: sum(1 for s, o in zip(S, O_) if len(s["targets"]) >= k)
        return {"n": n, "t1": round(sum(o["t"] >= 1 for o in O_) / n * 100), "t2": round(sum(o["t"] >= 2 for o in O_) / max(1, nt(2)) * 100) if nt(2) else None,
                "t3": round(sum(o["t"] >= 3 for o in O_) / max(1, nt(3)) * 100) if nt(3) else None, "sl": round(sum(o["sl"] for o in O_) / n * 100),
                "false": round(sum(o["false"] for o in O_) / n * 100), "amb": sum(o["amb"] for o in O_), "exp_r": round(float(np.mean(rr)), 2),
                "pf": round(sum(w) / abs(sum(l_)), 2) if l_ and sum(l_) else None, "max_dd_r": round(float((np.maximum.accumulate(eq) - eq).max()), 1),
                "bars": round(float(np.mean([o["bars"] for o in O_])), 1)}
    days = sorted({d.index[s["i"]].date() for s in past})
    cut = days[int(len(days) * 0.6)] if len(days) >= 3 else None
    return {"all": agg(past), "jackpot_like": agg([s for s in past if s["jp"]]),
            "oos": agg([s for s in past if cut and d.index[s["i"]].date() >= cut]),
            "period": f"{days[0]} → {days[-1]}" if days else None, "signals": sig, "note": "breakout = close above the nearest known level "
            "with body ≥ 50 % and volume ≥ 1.3×; SL = level − 0.3 ATR; targets = next 3 known levels; same-session; 0.1R costs; a candle "
            "touching SL and a target counts as SL"}


def tech_sl(level_lo, sup, a, e_hi):
    """Technical stop: just below the level that must hold … then, if a MAJOR support sits within 1.5 ATR under that stop, the stop
    goes below it too (otherwise price can tag the stop and bounce off that support), and it is never closer than 1 ATR to the
    entry-zone top (inside normal candle noise). Never tightened to fit a risk budget."""
    sl, why = level_lo - 0.3 * a, [f"below ₹{level_lo:g} − 0.3 ATR"]
    for z in sorted([z for z in sup if z["hi"] < sl + 0.01], key=lambda z: -z["hi"]):      # one step only (not a chain)
        if z["major"] and sl - z["hi"] <= 1.5 * a:
            sl = z["lo"] - 0.3 * a
            why.append(f"major support ₹{z['mid']:g} just below → stop under it")
        break
    if e_hi - sl < a:
        sl = e_hi - a
        why.append("kept ≥ 1 ATR from entry (outside normal noise)")
    return round(sl, 2), " · ".join(why)


def passage3(d, atr, up_mult, dn_mult, H):
    """Two-way first passage on this strike's past bars: share that reached +up first / −down first / neither within H bars."""
    hi, lo, c = d["high"].values, d["low"].values, d["close"].values
    days = d.index.normalize().values
    A = atr.values
    n = len(d)
    u = dn = no = 0
    for s in range(20, n - 1):
        a = A[s]
        if not np.isfinite(a) or a <= 0:
            continue
        end = s + H
        if end >= n or days[end] != days[s]:
            continue
        up, dw = c[s] + up_mult * a, c[s] - dn_mult * a
        r = 0
        for j in range(s + 1, end + 1):
            if lo[j] <= dw:
                r = -1
                break
            if hi[j] >= up:
                r = 1
                break
        u += r == 1
        dn += r == -1
        no += r == 0
    t = u + dn + no
    return (round(u / t * 100), round(dn / t * 100), round(no / t * 100), t) if t else (None, None, None, 0)


def fibonacci(d, P, a):
    """Last significant swing leg (≥ 2 ATR, confirmed pivots only) → retracements, the golden zone (0.5–0.618), the golden pocket
    (0.618–0.65) and extensions (1.272 / 1.618)."""
    hi, lo = P
    if not hi or not lo or not a:
        return None
    ph, pl = hi[-1], lo[-1]
    if ph[0] > pl[0]:                                   # up-leg: low → high, pullback zone below
        a_, b_ = pl, ph
        dirn = "up"
    else:
        a_, b_ = ph, pl
        dirn = "down"
    rng = abs(b_[1] - a_[1])
    if rng < 2 * a:
        return None
    sg = 1 if dirn == "up" else -1
    lv = lambda f: round(b_[1] - sg * rng * f, 2)
    ext = lambda f: round(a_[1] + sg * rng * f, 2)
    return {"dir": dirn, "from": round(a_[1], 2), "to": round(b_[1], 2), "t_from": d.index[a_[0]].strftime("%Y-%m-%d %H:%M"),
            "t_to": d.index[b_[0]].strftime("%Y-%m-%d %H:%M"), "levels": {k: lv(f) for k, f in (("0.236", .236), ("0.382", .382), ("0.5", .5), ("0.618", .618), ("0.786", .786))},
            "golden": sorted([lv(.5), lv(.618)]), "pocket": sorted([lv(.618), lv(.65)]), "ext": {"1.272": ext(1.272), "1.618": ext(1.618)}}


def trendlines(d, P, a):
    """Auto trendlines from the last two confirmed swing lows / highs (no future bars) · value now · broken or holding."""
    out = []
    C = d["close"].values
    n = len(d)
    for kind, pts in (("support", P[1]), ("resistance", P[0])):
        if len(pts) < 2:
            continue
        (i1, p1, _), (i2, p2, _) = pts[-2], pts[-1]
        if i2 - i1 < 3:
            continue
        slope = (p2 - p1) / (i2 - i1)
        now_v = p2 + slope * (n - 1 - i2)
        if abs(now_v - C[-1]) > 6 * a:
            continue
        broken = (C[-1] < now_v - 0.1 * a) if kind == "support" else (C[-1] > now_v + 0.1 * a)
        out.append({"kind": kind, "rising": slope > 0, "t1": d.index[i1].strftime("%Y-%m-%d %H:%M"), "p1": round(p1, 2),
                    "t2": d.index[i2].strftime("%Y-%m-%d %H:%M"), "p2": round(p2, 2), "slope": round(slope, 4), "now": round(now_v, 2), "broken": bool(broken)})
    return out


def agents(A_, fib, tl, proj, px, a):
    """🤖 rule-based analyst agents — each looks at ONE thing and votes for a long-premium buyer (+1 / 0 / −1); the chief combines
    them, and the risk / trap agents can veto. Fast and repeatable (no guessing, no external AI call)."""
    out = []

    def ag(name, icon, vote, say, veto=False):
        out.append({"name": name, "icon": icon, "vote": vote, "say": say, "veto": veto})
    st = A_["structure"]
    last = next((e for e in reversed(st["events"]) if e["kind"] in ("BOS", "CHOCH", "MSS")), None)
    ag("Structure", "🧱", 1 if st["trend"] == "bull" else -1 if st["trend"] == "bear" else 0,
       f"trend {st['trend'] or 'unclear'}" + (f" · last {last['kind']} {'up' if last['dir'] == 'bull' else 'down'} at {last['t'][-5:]}" if last else ""))
    stt = A_["state"]
    lv = 1 if stt in ("BREAKOUT CONFIRMED", "SUPPORT REVERSAL CONFIRMED") else -1 if stt == "BREAKDOWN CONFIRMED" else 0
    ag("Levels", "📏", lv, {"RESISTANCE TESTING": "at resistance — needs a close above", "SUPPORT TESTING": "on support — needs a reversal candle"}.get(stt, stt.lower()))
    rv_, vw_ = A_.get("rvol"), (A_.get("quality", {}).get("parts", {}).get("vwap") or 0)
    mv = (1 if (rv_ or 0) >= 1.3 else 0) + (1 if vw_ >= 7 else -1)
    ag("Volume & momentum", "🔊", max(-1, min(1, mv)), f"volume {rv_ if rv_ is not None else '–'}× · {'above' if vw_ >= 7 else 'below'} VWAP")
    if fib:
        g0, g1 = fib["golden"]
        inz = g0 <= px <= g1
        if fib["dir"] == "up":
            v_ = 1 if inz else -1 if px < fib["levels"]["0.786"] else 0
            ag("Fibonacci", "🌀", v_, f"up-leg ₹{fib['from']:g}→₹{fib['to']:g} · golden zone ₹{g0:g}–₹{g1:g} · " +
               ("price IN the golden zone (classic buy-the-dip area)" if inz else "below 0.786 — leg failing" if v_ < 0 else "outside the golden zone"))
        else:
            v_ = -1 if inz else 1 if px > fib["levels"]["0.786"] else 0
            ag("Fibonacci", "🌀", v_, f"down-leg ₹{fib['from']:g}→₹{fib['to']:g} · golden zone ₹{g0:g}–₹{g1:g} · " +
               ("price IN the golden zone of a fall (sellers' area)" if inz else "above 0.786 — fall reversing" if v_ > 0 else "outside the golden zone"))
    else:
        ag("Fibonacci", "🌀", 0, "no clean swing leg (≥ 2 ATR) to measure")
    if tl:
        sup_ = next((t for t in tl if t["kind"] == "support"), None)
        res_ = next((t for t in tl if t["kind"] == "resistance"), None)
        v_, say = 0, []
        if sup_:
            v_ += -1 if sup_["broken"] else (1 if sup_["rising"] else 0)
            say.append(f"support line ₹{sup_['now']:g} {'BROKEN' if sup_['broken'] else 'holding'}")
        if res_:
            v_ += 1 if res_["broken"] else 0
            say.append(f"resistance line ₹{res_['now']:g} {'BROKEN up' if res_['broken'] else 'above'}")
        ag("Trendlines", "📐", max(-1, min(1, v_)), " · ".join(say))
    else:
        ag("Trendlines", "📐", 0, "no valid trendline yet")
    U = A_.get("underlying")
    ag("Underlying", "🏢", 0 if not U else (1 if U["aligned"] else -1), "no data" if not U else
       f"15m {U['t15']} · 1h {U['t60']} · {'above' if U['above_vwap'] else 'below'} VWAP → {'supports' if U['aligned'] else 'does not support'} this option")
    sw = next((e for e in reversed(st["events"]) if "SWEEP" in e["kind"]), None)
    ag("Smart money", "🧲", 0 if not sw else (1 if sw["dir"] == "bull" else -1),
       "no recent liquidity sweep" if not sw else f"{sw['kind']} at ₹{sw['p']:g} ({sw['t'][-5:]}) → {'buyers trapped sellers' if sw['dir'] == 'bull' else 'sellers trapped buyers'}")
    if proj and proj.get("p_up") is not None:
        d_ = proj["p_up"] - proj["p_dn"]
        ag("Probability", "📊", 1 if d_ >= 15 else -1 if d_ <= -15 else 0,
           f"past {proj['n']} moves: up to ₹{proj['up']:g} first {proj['p_up']}% · down to ₹{proj['dn']:g} first {proj['p_dn']}% · neither {proj['p_none']}%")
    else:
        ag("Probability", "📊", 0, "not enough history for a two-way estimate")
    pl = A_.get("plan")
    ag("Risk", "🛡", 0, "SKIP — 1 lot risk over ₹2,500" if pl and pl.get("skip") else ("within ₹2,500" if pl else "no plan yet"), veto=bool(pl and pl.get("skip")))
    tr = A_.get("traps") or []
    ag("Trap guard", "🪤", -1 if tr else 0, " · ".join(tr) if tr else "no trap seen", veto=any(t.startswith(("BULL TRAP", "FALSE", "FAILED", "HIGH REJECTION")) for t in tr))
    score = sum(x["vote"] for x in out)
    veto = [x["name"] for x in out if x["veto"]]
    if not A_.get("signals_on"):
        verdict = "REVIEW ONLY"
    elif veto:
        verdict = "AVOID"
    elif pl and score >= 4 and not pl.get("chase"):
        verdict = "BUY (paper)"
    elif pl and pl.get("chase") and score >= 4:
        verdict = "WAIT FOR DIP"
    elif score <= -3:
        verdict = "AVOID"
    else:
        verdict = "WAIT"
    return {"agents": out, "score": score, "of": len(out), "veto": veto, "verdict": verdict,
            "bulls": sum(1 for x in out if x["vote"] > 0), "bears": sum(1 for x in out if x["vote"] < 0)}


# ───────────────────────── underlying ─────────────────────────
def underlying_view(u5, side):
    if u5 is None or len(u5) < 40:
        return None
    vw = _vwap(u5)
    u15, u60 = resample(u5, "15min"), resample(u5, "60min")
    px = float(u5["close"].iloc[-1])
    t15, t60 = _trend(u15), _trend(u60)
    dhl = _day_hl(u5)
    days = sorted(dhl)
    pdh = pdl = None
    if len(days) >= 2:
        pdh, pdl = dhl[days[-2]][0], dhl[days[-2]][1]
    want = "Bullish" if side == "CE" else "Bearish"
    above = px > float(vw.iloc[-1])
    al = sum([t15 == want, t60 == want, above if side == "CE" else not above])
    return {"px": round(px, 2), "vwap": round(float(vw.iloc[-1]), 2), "above_vwap": above, "t15": t15, "t60": t60, "pdh": pdh, "pdl": pdl,
            "brk": "above PDH" if pdh and px > pdh else "below PDL" if pdl and px < pdl else "inside previous-day range",
            "aligned": al >= 2, "against": (t60 and t60 != want and t60 != "Neutral" and t15 != want), "score_n": al,
            "chg6": round((px / float(u5["close"].iloc[-7]) - 1) * 100, 2) if len(u5) > 7 else None}


def ul_mask(d, u5, side):
    """per option bar: was the underlying on the right side of its VWAP + 15m EMA trend at that time (for the backtest subset)."""
    if u5 is None or len(u5) < 40:
        return None
    vw = _vwap(u5)
    e = _ema(u5["close"], 60)
    ok = ((u5["close"] > vw) & (u5["close"] > e)) if side == "CE" else ((u5["close"] < vw) & (u5["close"] < e))
    return ok.reindex(d.index, method="ffill").fillna(False).values


# ───────────────────────── main ─────────────────────────
def analyze(*args, **kw):
    """public entry: core analysis + the agent desk on top of it."""
    R = _analyze(*args, **kw)
    if R.get("ok"):
        try:
            R["agents"] = clean(agents(R, R.get("fib"), R.get("trend"), R.get("proj"), R["px"], R["atr"]))
        except Exception as e:
            R["agents"] = {"agents": [], "verdict": "WAIT", "err": str(e)[:80]}
    return R


def _analyze(p5, p1=None, u5=None, side="CE", tf="5", lot=None, call=None, quote=None, now=None, market_open=True, close_hm="15:25",
            strike=None, expiry=None, oi_first=None, calib=None):
    """p5: option 5-min candles (≈10 days) · p1: 1-min (optional) · u5: underlying 5-min · call: original call plan (never rewritten)."""
    if p5 is None or len(p5) < 60:
        return {"ok": False, "status": "INSUFFICIENT DATA", "msg": f"only {0 if p5 is None else len(p5)} candles for this strike"}
    now = pd.Timestamp(now) if now is not None else p5.index[-1]
    frames = {"5": p5, "15": resample(p5, "15min"), "60": resample(p5, "60min")}
    if p1 is not None and len(p1) > 30:
        frames["1"] = p1
    d = frames.get(tf) if frames.get(tf) is not None and len(frames.get(tf)) >= 40 else p5
    tfm = int(tf) if tf in ("1", "5", "15") and d is frames.get(tf) else 5
    # drop the forming candle for signals (still drawn)
    sig_d = d
    if market_open and len(d) and d.index[-1] + pd.Timedelta(minutes=tfm) > now:
        sig_d = d.iloc[:-1]
    warn, reasons = [], []
    if not market_open:
        data_state = "MARKET CLOSED — HISTORICAL ANALYSIS ONLY"
    elif (now - d.index[-1]).total_seconds() > (tfm * 2 + 5) * 60:
        data_state = "STALE DATA — SIGNAL DISABLED"
    else:
        data_state = "LIVE"
    signals_on = data_state == "LIVE"
    atr = _atr(sig_d)
    rv = _rvol(sig_d)
    vw = _vwap(sig_d)
    P = pivots(sig_d, CFG["k"] if tfm >= 5 else 4)
    lctx = level_ctx(sig_d)
    dhl = lctx["dhl"]
    # previous week high / low + unfilled gap + round numbers + FVG edges as extra candidate levels
    extra = []
    wk = sig_d.resample("W-FRI").agg({"high": "max", "low": "min"}).dropna()
    if len(wk) >= 2:
        extra += [(float(wk["high"].iloc[-2]), "PWH", len(sig_d) - 1), (float(wk["low"].iloc[-2]), "PWL", len(sig_d) - 1)]
    days = sorted(dhl)
    if len(days) >= 2:
        pc, to = dhl[days[-2]][2], dhl[days[-1]][3]
        tday = sig_d[sig_d.index.date == days[-1]]
        if abs(to - pc) / pc > 0.03 and not ((tday["low"] <= pc).any() if to > pc else (tday["high"] >= pc).any()):
            extra.append((pc, "GAP", len(sig_d) - 1))
    px = float(sig_d["close"].iloc[-1])
    st_ = _step(px)
    a_now = float(atr.iloc[-1]) if pd.notna(atr.iloc[-1]) else px * 0.02
    for m in range(-3, 4):
        v = (math.floor(px / st_) + m) * st_
        if v > 0 and abs(v - px) <= 3 * a_now:
            extra.append((float(v), "PSY", len(sig_d) - 1))
    fv = fvgs(sig_d)
    for f in fv:
        extra.append(((f["top"] + f["bot"]) / 2, "FVG", len(sig_d) - 1))
    Zs = [zones_at(sig_d, i, P, atr, lctx) for i in range(len(sig_d))]
    i = len(sig_d) - 1
    Z, a = zones_at(sig_d, i, P, atr, lctx, extra)
    Z = rank_levels(sig_d, Z, a, i, {"15m": frames["15"], "1h": frames["60"]})
    res = sorted([z for z in Z if z["lo"] > px], key=lambda z: z["lo"])
    sup = sorted([z for z in Z if z["hi"] < px], key=lambda z: -z["hi"])
    inside = [z for z in Z if z["lo"] <= px <= z["hi"]]
    # show only actionable: nearest 3 each side, majors first, plus PDH / PDL if close
    show = res[:2] + sup[:2] + inside[:1]
    show += [z for z in (res[2:5] + sup[2:5]) if z["major"] and abs(z["mid"] - px) <= 3 * a][:2]      # only important + actionable
    st = structure(sig_d, atr)
    uv = underlying_view(u5, side)
    um = ul_mask(sig_d, u5, side)
    q = quote or {}
    spread = None
    if q.get("bid") and q.get("ask") and q["ask"] >= q["bid"] > 0:
        spread = round((q["ask"] - q["bid"]) / ((q["ask"] + q["bid"]) / 2) * 100, 2)
    oi_state = None
    if oi_first and q.get("oi") and oi_first.get("oi"):
        och = (float(q["oi"]) / float(oi_first["oi"]) - 1) * 100
        pch = (px / float(oi_first["ltp"]) - 1) * 100 if oi_first.get("ltp") else 0
        oi_state = {"oi_chg": round(och, 1), "prem_chg": round(pch, 1), "since": oi_first.get("t"),
                    "read": "buyers adding (OI ↑ premium ↑)" if och >= 3 and pch > 0 else "sellers exiting (OI ↓ premium ↑)" if och <= -3 and pch > 0
                    else "writers adding (OI ↑ premium ↓)" if och >= 3 and pch < 0 else "longs exiting (OI ↓ premium ↓)" if och <= -3 else "no clear OI change"}
    # MTF on the premium
    mtf = {"1M": _trend(frames.get("1")) if frames.get("1") is not None else None, "5M": _trend(p5), "15M": _trend(frames["15"]), "1H": _trend(frames["60"])}
    vals = [v for v in (mtf["5M"], mtf["15M"], mtf["1H"]) if v]
    overall = "Bullish" if vals.count("Bullish") >= 2 else "Bearish" if vals.count("Bearish") >= 2 else "Neutral"
    conflict = bool(mtf["15M"] and mtf["1H"] and {mtf["15M"], mtf["1H"]} == {"Bullish", "Bearish"})
    if conflict:
        warn.append("15M and 1H disagree — setup downgraded")
    if uv and uv["against"]:
        warn.append(f"underlying 1H trend is against a long {side}")
    # ── breakout / support engine on the last closed bars
    C, O, H, L = (sig_d[c].values for c in ("close", "open", "high", "low"))
    rvl = float(rv.iloc[-1]) if rv is not None and pd.notna(rv.iloc[-1]) else None
    sigs = breakout_signals(sig_d, atr, Zs, rv, um)
    today_ = sig_d.index[i].date()
    recent = []
    for s in reversed(sigs):                         # today's latest breakout that still holds (no close back below, no SL)
        if sig_d.index[s["i"]].date() != today_:
            break
        if not (C[s["i"] + 1:i + 1] < s["lo"]).any() and not (L[s["i"] + 1:i + 1] <= s["sl"]).any():
            recent = [s]
        break
    brk = None
    state = "WATCHING"
    if recent:
        s = recent[-1]
        j = s["i"]
        rng = H[j] - L[j]
        checks = {"close above level": True, "body ≥ 50 % of range": s["body"] >= CFG["body"],
                  "close in top 35 %": rng > 0 and (C[j] - L[j]) / rng >= 0.65, "volume ≥ 1.3×": None if s["rvol"] is None else s["rvol"] >= CFG["rvol_brk"],
                  "momentum (3-bar move ≥ 0.8 ATR)": (C[j] - C[max(0, j - 3)]) >= 0.8 * a,
                  "underlying agrees": None if not uv else bool(uv["aligned"]), "above VWAP": bool(C[j] > float(vw.iloc[j])),
                  "1H premium trend up": None if not mtf["1H"] else mtf["1H"] == "Bullish",
                  "OI confirms": None if not oi_state else oi_state["read"].startswith(("buyers", "sellers exiting")),
                  "spread ≤ 3 %": None if spread is None else spread <= CFG["spread_max"]}
        opt = [checks[k] for k in ("momentum (3-bar move ≥ 0.8 ATR)", "underlying agrees", "above VWAP", "1H premium trend up", "OI confirms") if checks[k] is not None]
        confirmed = checks["body ≥ 50 % of range"] and checks["volume ≥ 1.3×"] is not False and sum(opt) >= 2
        strength = "Very Strong" if confirmed and sum(opt) >= 4 and (s["rvol"] or 0) >= 2 else "Strong" if confirmed else "Weak"
        brk = {"level": s["level"], "lo": s["lo"], "t": sig_d.index[j].strftime("%Y-%m-%d %H:%M"), "checks": checks, "confirmed": confirmed,
               "strength": strength, "rvol": s["rvol"], "age_bars": int(i - j)}
        state = "BREAKOUT CONFIRMED" if confirmed else "CAUTION — WEAK BREAKOUT"
        (reasons if confirmed else warn).append(f"{'confirmed' if confirmed else 'weak'} close above ₹{s['level']:g} at {brk['t'][-5:]} "
                                               f"({sum(opt)}/{len(opt)} extra checks)")
    near_r, near_s = (res[0] if res else None), (sup[0] if sup else None)
    sup_state = None
    if near_s:
        if C[-1] < near_s["lo"] - 0.05 * a and C[-2] >= near_s["lo"] and abs(C[-1] - O[-1]) >= 0.5 * (H[-1] - L[-1]):
            sup_state = "SUPPORT BREAKDOWN CONFIRMED"
        elif L[-3:].min() <= near_s["hi"] + 0.1 * a and C[-1] > near_s["hi"] and C[-1] > O[-1] and \
                ((min(O[-1], C[-1]) - L[-1]) >= abs(C[-1] - O[-1]) or C[-1] > H[-2]):
            sup_state = "SUPPORT REVERSAL CONFIRMED"
        elif px - near_s["hi"] <= CFG["test_atr"] * a:
            sup_state = "SUPPORT TESTING"
    # a recent breakdown below the nearest support that was just lost
    lost = next((z for z in sorted(Z, key=lambda z: z["lo"]) if C[-2] >= z["lo"] > C[-1] + 0.05 * a), None)
    if lost and abs(C[-1] - O[-1]) >= 0.5 * (H[-1] - L[-1]) and C[-1] < O[-1]:
        sup_state = "SUPPORT BREAKDOWN CONFIRMED"
        near_s = lost
    if state == "WATCHING" and near_r and near_r["lo"] - px <= CFG["test_atr"] * a:
        state = "RESISTANCE TESTING"
    if sup_state == "SUPPORT BREAKDOWN CONFIRMED":
        state = "BREAKDOWN CONFIRMED"
        warn.append("premium broke support — avoid buying / exit longs (a falling premium is not a buy signal for CE/PE buyers)")
    elif sup_state == "SUPPORT REVERSAL CONFIRMED" and state == "WATCHING":
        state = "SUPPORT REVERSAL CONFIRMED"
        reasons.append(f"support ₹{near_s['mid']:g} held with a reversal candle")
    elif sup_state == "SUPPORT TESTING" and state == "WATCHING":
        state = "SUPPORT TESTING"
    # ── traps / warnings (last ~8 bars)
    traps = []
    for s in sigs:
        if s["i"] >= i - 8 and s["i"] < i:
            later = C[s["i"] + 1:i + 1]
            if (later < s["lo"]).any():
                traps.append("BULL TRAP DETECTED" if (later < s["lo"] - 0.3 * s["a"]).any() else "FALSE BREAKOUT")
            elif any(L[k] <= s["level"] + 0.2 * s["a"] and C[k] < s["level"] for k in range(s["i"] + 1, i + 1)):
                traps.append("FAILED RETEST")
    for e in st["events"]:
        if e["i"] >= i - 3 and e["kind"] in ("BSL SWEEP", "SSL SWEEP"):
            traps.append(f"LIQUIDITY GRAB ({e['kind'].split()[0]} at ₹{e['p']:g})")
    if len(C) > 4 and C[-1] > C[-2] > C[-3] and abs(C[-1] - O[-1]) < abs(C[-2] - O[-2]) < abs(C[-3] - O[-3]) and near_r and near_r["lo"] - px <= a:
        if rv is None or (sig_d["volume"].iloc[-1] < sig_d["volume"].iloc[-2] < sig_d["volume"].iloc[-3]):
            traps.append("MOMENTUM EXHAUSTION near resistance")
    ph = P[0]
    if len(ph) >= 2 and rv is not None and ph[-1][1] > ph[-2][1] and float(sig_d["volume"].iloc[ph[-1][0]]) < 0.7 * float(sig_d["volume"].iloc[ph[-2][0]]):
        traps.append("VOLUME DIVERGENCE (new high on weaker volume)")
    if len(C) > 4 and C[-4] - C[-1] >= 1.5 * a and uv and abs(uv.get("chg6") or 0) < 0.15:
        traps.append("SUDDEN PREMIUM DECAY — underlying flat (IV / theta)")
    if spread is not None and spread > 5:
        traps.append(f"ABNORMAL SPREAD {spread}%")
    if uv and len(C) > 7 and C[-1] - C[-7] >= a and ((side == "CE" and (uv.get("chg6") or 0) <= 0) or (side == "PE" and (uv.get("chg6") or 0) >= 0)):
        warn.append("premium rising without the underlying — likely IV expansion (divergence)")
    traps = list(dict.fromkeys(traps))
    if traps and state == "BREAKOUT CONFIRMED":
        state = "CAUTION — WEAK BREAKOUT"
    # ── rejection probabilities (historical tests on this strike)
    LT = level_tests(sig_d, atr, Zs, CFG["test_win"])
    rej = {}
    if near_r:
        x = _tri(LT["R"]["strong" if near_r["strong"] else "weak"])
        rej["R"] = {"level": near_r["mid"], **({"breakout": x["a"], "rejection": x["b"], "unresolved": x["u"]} if x["ok"] else {}), "n": x["n"], "ok": x["ok"]}
        if x["ok"] and x["b"] >= 50 and near_r["lo"] - px <= a:
            traps.append("HIGH REJECTION RISK")
    if near_s:
        x = _tri(LT["S"]["strong" if near_s["strong"] else "weak"])
        rej["S"] = {"level": near_s["mid"], **({"bounce": x["a"], "break": x["b"], "unresolved": x["u"]} if x["ok"] else {}), "n": x["n"], "ok": x["ok"]}
    rej["window"] = f"{CFG['test_win']} bars ({CFG['test_win'] * tfm} min)"
    # ── structure plan (only after a confirmation) + target probabilities
    hm = now.strftime("%H:%M")
    mins_left = max(0, (pd.Timestamp(f"{now.date()} {close_hm}") - pd.Timestamp(f"{now.date()} {hm}")).total_seconds() / 60) if market_open else CFG["horizon_min"]
    hz = min(CFG["horizon_min"], mins_left) if market_open else CFG["horizon_min"]
    Hb = int(hz // tfm)
    plan, tps, dn = None, [], []
    bt = backtest(sig_d, atr, Zs, rv, um)
    cond_mask = None
    if state in ("BREAKOUT CONFIRMED", "CAUTION — WEAK BREAKOUT") and brk:
        idx = [s["i"] for s in bt["signals"] if s["i"] < i - Hb]
        if len(idx) >= CFG["min_n"]:
            cond_mask = np.zeros(len(sig_d), bool)
            cond_mask[idx] = True
        lvl = brk["level"]
        e_lo, e_hi = round(lvl, 2), round(lvl + 0.3 * a, 2)
        sl, why_sl = tech_sl(brk["lo"], sup, a, e_hi)
        tz = [z for z in res if z["lo"] > e_hi][:3]
        if tz:
            plan = {"type": "BREAKOUT", "entry_zone": [e_lo, e_hi], "sl": sl, "basis": f"failed breakout = back below ₹{brk['lo']:g} · {why_sl}"}
    elif state == "SUPPORT REVERSAL CONFIRMED" and near_s:
        e_lo, e_hi = round(near_s["hi"], 2), round(near_s["hi"] + 0.3 * a, 2)
        sl, why_sl = tech_sl(near_s["lo"], [z for z in sup if z is not near_s], a, e_hi)
        tz = [z for z in res if z["lo"] > e_hi][:3]
        if tz:
            plan = {"type": "SUPPORT REVERSAL", "entry_zone": [e_lo, e_hi], "sl": sl, "basis": f"support ₹{near_s['mid']:g} must hold · {why_sl}"}
    if plan:
        ref = plan["entry_zone"][1] if px <= plan["entry_zone"][1] + 0.2 * a else px
        plan["p_from"] = f"from the entry-zone top ₹{ref:g}" if ref != px else f"from the current premium ₹{px:g} (already above the entry zone)"
        used_cond = False
        for k_, z in enumerate(tz):
            up_m, dn_m = (z["mid"] - ref) / a, (ref - plan["sl"]) / a
            p_, n_ = (None, 0)
            if Hb >= 2:
                if cond_mask is not None:
                    p_, n_ = first_passage(sig_d, atr, max(0.05, up_m), max(0.05, dn_m), Hb, cond_mask)
                    used_cond = n_ >= CFG["min_n"]
                if not used_cond:                        # not enough past breakouts → base rate over all past bars (said so)
                    p_, n_ = first_passage(sig_d, atr, max(0.05, up_m), max(0.05, dn_m), Hb, None)
            if n_ < CFG["min_n"]:
                p_ = None
            tps.append({"n": f"T{k_ + 1}", "v": z["mid"], "zone": [z["lo"], z["hi"]], "major": z["major"], "p": None if p_ is None else round(p_ * 100),
                        "samples": n_})
        for k_ in range(1, len(tps)):                    # T1 ≥ T2 ≥ T3
            if tps[k_]["p"] is not None and tps[k_ - 1]["p"] is not None:
                tps[k_]["p"] = min(tps[k_]["p"], tps[k_ - 1]["p"])
        if calib and calib.get("ok"):
            for t in tps:
                if t["p"] is not None:
                    t["p_cal"] = calib_apply(calib, t["p"])
        e_ref = plan["entry_zone"][1]
        R_ = e_ref - plan["sl"]
        L_ = float(lot or 0)
        cost = CFG["cost_fixed"] + (CFG["cost_pct"] + CFG["slip_pct"]) * (e_ref + plan["sl"]) * L_ if L_ else None
        risk = round(R_ * L_ + cost) if L_ and R_ > 0 else None
        plan.update(targets=tps, risk_lot=risk, costs=round(cost) if cost else None, ref_entry=e_ref,
                    rr=[round((t["v"] - e_ref) / R_, 2) for t in tps] if R_ > 0 else None, horizon=f"next {int(hz)} min" + (" (till close)" if hz < CFG["horizon_min"] else ""),
                    p_basis=("conditioned on past breakouts of this strike" if used_cond else "base rate over all past bars of this strike (too few past breakouts)")
                    + f" · same session · {tfm}m bars")
        if risk is not None and risk > CFG["risk"]:
            plan["skip"] = "SKIP — RISK LIMIT EXCEEDED"
        if px > e_hi + 0.2 * a:
            plan["chase"] = f"premium ₹{px:g} is above the entry zone — wait for a retest, don't chase"
    if state == "BREAKDOWN CONFIRMED" and near_s:
        for k_, z in enumerate([z for z in sup if z["hi"] < px][:3]):
            dn.append({"n": f"S{k_ + 1}", "v": z["mid"], "major": z["major"]})
    # ── setup quality (only on data that exists)
    parts, mx = {}, {}
    sb = 0
    if st["trend"] == "bull":
        sb += 8
    last_ev = next((e for e in reversed(st["events"]) if e["kind"] in ("BOS", "CHOCH", "MSS")), None)
    if last_ev and last_ev["dir"] == "bull":
        sb += 6
    if not (last_ev and last_ev["dir"] == "bear" and last_ev["i"] >= i - 6):
        sb += 6
    parts["structure"], mx["structure"] = sb, 20
    ss = 0
    if brk and brk["confirmed"]:
        bz = next((z for z in Z if z["lo"] <= brk["level"] <= z["hi"] + 0.01), None)
        ss += 6 if bz and bz["strong"] else 3
        ss += 4 if bz and bz["major"] else 0
        if plan and plan.get("rr") and plan["rr"][0] >= 1:
            ss += 5
    elif state == "SUPPORT REVERSAL CONFIRMED" and near_s:
        ss += (6 if near_s["strong"] else 3) + (4 if near_s["major"] else 0) + (5 if plan and plan.get("rr") and plan["rr"][0] >= 1 else 0)
    parts["sr"], mx["sr"] = ss, 15
    if rvl is not None:
        parts["volume"], mx["volume"] = (15 if rvl >= 2 else 11 if rvl >= 1.5 else 7 if rvl >= 1.2 else 3), 15
    if oi_state:
        r_ = oi_state["read"]
        parts["oi"], mx["oi"] = (15 if r_.startswith("buyers") else 9 if r_.startswith("sellers") else 0 if r_.startswith(("writers", "longs")) else 5), 15
    if uv:
        want = "Bullish" if side == "CE" else "Bearish"
        parts["underlying"], mx["underlying"] = (6 if uv["t15"] == want else 0) + (5 if (uv["above_vwap"] if side == "CE" else not uv["above_vwap"]) else 0) \
            + (4 if uv["t60"] == want else 0), 15
    vwv = float(vw.iloc[-1])
    parts["vwap"], mx["vwap"] = (7 if px > vwv else 0) + (3 if len(vw) > 6 and vwv > float(vw.iloc[-6]) else 0), 10
    rs = _rsi(sig_d["close"]).iloc[-1]
    parts["momentum"], mx["momentum"] = (5 if 55 <= rs <= 75 else 2 if rs > 75 else 0) if pd.notna(rs) else 0, 5
    if spread is not None:
        parts["spread"], mx["spread"] = (5 if spread <= 1 else 4 if spread <= 2 else 2 if spread <= 3 else 0), 5
    raw, possible = sum(parts.values()), sum(mx.values())
    score = round(raw * 100 / possible) if possible else 0
    if conflict:
        score = max(0, score - 10)
    cls = "JACKPOT SETUP" if score >= 90 else "HIGH QUALITY SETUP" if score >= 80 else "GOOD SETUP" if score >= 70 else \
          "WAIT FOR CONFIRMATION" if score >= 50 else "AVOID TRADE"
    # ── greeks (model)
    gk = {}
    try:
        if uv and strike and expiry:
            from .command import _greeks
            gk = _greeks(px, uv["px"], float(strike), expiry, side, now.to_pydatetime()) or {}
            if gk.get("theta") is not None:
                gk["theta_pct"] = round(abs(gk["theta"]) / px * 100, 1)
    except Exception:
        gk = {}
    # ── jackpot (mandatory conditions — a high score alone never triggers it)
    room = None
    if plan and plan.get("targets"):
        nxt_major = next((t for t in plan["targets"] if t["major"]), plan["targets"][-1])
        R_ = plan["ref_entry"] - plan["sl"]
        room = round((nxt_major["v"] - plan["ref_entry"]) / R_, 2) if R_ > 0 else None
    mand = {"breakout confirmed": bool(brk and brk["confirmed"] and state == "BREAKOUT CONFIRMED"),
            "volume ≥ 1.5×": rvl is not None and (brk or {}).get("rvol") is not None and brk["rvol"] >= CFG["rvol_jp"],
            "underlying aligned": bool(uv and uv["aligned"]), "risk ≤ ₹2,500": bool(plan and plan.get("risk_lot") is not None and plan["risk_lot"] <= CFG["risk"]),
            "spread ≤ 3 % (live quote)": spread is not None and spread <= CFG["spread_max"], "room ≥ 1.5R to next major level": bool(room and room >= 1.5),
            "no trap warning": not traps, "timeframes not conflicting": not conflict, "live data": signals_on,
            "theta ≤ 6 %/day (proposed)": gk.get("theta_pct") is None or gk["theta_pct"] <= CFG["theta_max"] * 100}
    jp_ok = all(mand.values()) and score >= CFG["jp_score"]
    early = {"volatility compression": False, "rising volume": False, "repeated resistance tests": False, "support accumulation": False,
             "underlying momentum": bool(uv and uv["aligned"]), "liquidity OK": spread is None or spread <= CFG["spread_max"]}
    if len(sig_d) > 40:
        r12 = float(sig_d["high"].iloc[-12:].max() - sig_d["low"].iloc[-12:].min())
        early["volatility compression"] = r12 <= 2.5 * a
        if rv is not None:
            early["rising volume"] = float(sig_d["volume"].iloc[-6:].mean()) > 1.2 * float(sig_d["volume"].iloc[-18:-6].mean() or 1)
        if near_r:
            early["repeated resistance tests"] = sum(1 for k in range(max(0, i - 19), i + 1) if H[k] >= near_r["lo"] - 0.3 * a) >= 2
        if near_s:
            lows = [L[k] for k in range(max(0, i - 19), i + 1) if L[k] <= near_s["hi"] + 0.3 * a]
            early["support accumulation"] = len(lows) >= 2 and lows[-1] >= lows[0]
    en = sum(1 for v in early.values() if v)
    # ladder WATCH → DEVELOPING → CONFIRMED → ACTIVE → TARGET HIT / WEAKENING / INVALIDATED (today's latest breakout)
    ladder = None
    today = sig_d.index[-1].date()
    tsig = [s for s in sigs if sig_d.index[s["i"]].date() == today]
    if jp_ok:
        ladder = "CONFIRMED"
    elif tsig and tsig[-1]["i"] < i - 2:
        s = tsig[-1]
        after_h = H[s["i"] + 1:i + 1]
        after_c = C[s["i"] + 1:i + 1]
        if (L[s["i"] + 1:i + 1] <= s["sl"]).any():
            ladder = "INVALIDATED"
        elif s["targets"] and (after_h >= s["targets"][0]).any():
            ladder = "TARGET HIT"
        elif after_c[-1] < s["level"]:
            ladder = "WEAKENING"
        else:
            ladder = "ACTIVE"
    elif en >= 3 and state == "RESISTANCE TESTING":
        ladder = "DEVELOPING"
    elif en >= 2:
        ladder = "WATCH"
    if not signals_on and ladder in ("CONFIRMED", "DEVELOPING"):
        ladder = "WATCH"
    # ── original call plan: status timeline + trailing (never rewritten)
    cp = None
    if call and call.get("entry"):
        try:
            cp = call_track(d, call, a)
            # probabilities for the CALL's own targets vs the CALL's own SL (same method as the structure plan)
            if cp.get("sl") and cp.get("targets") and Hb >= 2:
                ref_ = px
                pr = []
                for k_, tv in enumerate(cp["targets"]):
                    if tv <= ref_ or cp["sl"] >= ref_:
                        pr.append({"n": f"T{k_ + 1}", "v": round(tv, 2), "p": 100 if tv <= ref_ else None, "samples": 0, "done": tv <= ref_})
                        continue
                    p_, n_ = first_passage(sig_d, atr, (tv - ref_) / a, (ref_ - cp["sl"]) / a, Hb, None)
                    pr.append({"n": f"T{k_ + 1}", "v": round(tv, 2), "p": round(p_ * 100) if p_ is not None and n_ >= CFG["min_n"] else None, "samples": n_})
                for k_ in range(1, len(pr)):
                    if pr[k_]["p"] is not None and pr[k_ - 1]["p"] is not None:
                        pr[k_]["p"] = min(pr[k_]["p"], pr[k_ - 1]["p"])
                cp["probs"] = pr
                L_ = float(lot or 0)
                if L_ and cp["entry"] > cp["sl"]:
                    cost_ = CFG["cost_fixed"] + (CFG["cost_pct"] + CFG["slip_pct"]) * (cp["entry"] + cp["sl"]) * L_
                    cp["risk_lot"] = round((cp["entry"] - cp["sl"]) * L_ + cost_)
        except Exception as e:
            cp = {"status": "INSUFFICIENT DATA", "events": [], "err": str(e)[:80]}
    if traps and state not in ("BREAKDOWN CONFIRMED",):
        warn.append("AVOID FRESH ENTRY" if any(t.startswith(("BULL TRAP", "FALSE", "FAILED", "HIGH REJECTION")) for t in traps) else "CAUTION")
    status = data_state if not signals_on else ("JACKPOT DETECTED" if jp_ok else state)
    if plan and plan.get("skip") and signals_on:
        status = "SKIP"
    zones_out = [{"lo": z["lo"], "hi": z["hi"], "mid": z["mid"], "kind": "R" if z["lo"] > px else "S" if z["hi"] < px else "IN",
                  "major": z["major"], "touches": z["touches"], "score": z["score"], "tags": sorted(t for t in z["tags"] if t not in ("H", "L")),
                  "tfs": z["tfs"], "rej": z["rej"], "eq": z["eq"]} for z in show]
    decision = None
    if inside:
        decision = {"lo": inside[0]["lo"], "hi": inside[0]["hi"]}
    elif near_r and near_r["lo"] - px <= CFG["test_atr"] * a:
        decision = {"lo": near_r["lo"], "hi": near_r["hi"]}
    elif near_s and px - near_s["hi"] <= CFG["test_atr"] * a:
        decision = {"lo": near_s["lo"], "hi": near_s["hi"]}
    if plan and Hb < 2:
        plan["horizon"] = "too close to the close"
    fib = fibonacci(sig_d, P, a)
    tl = trendlines(sig_d, P, a)
    up_v = (plan["targets"][0]["v"] if plan and plan.get("targets") else (near_r["mid"] if near_r else px + a))
    dn_v = (plan["sl"] if plan else (near_s["mid"] if near_s else px - a))
    if cp and cp.get("sl") and cp.get("targets"):            # chart opened for a call → the path uses the CALL's next target and SL
        nxt = next((t for t in cp["targets"] if t > px), None)
        if nxt and cp["sl"] < px:
            up_v, dn_v = nxt, cp["sl"]
    pu, pd_, pn, pnn = passage3(sig_d, atr, max(0.05, (up_v - px) / a), max(0.05, (px - dn_v) / a), max(2, Hb if Hb >= 2 else int(CFG["horizon_min"] // tfm)))
    proj = {"up": round(up_v, 2), "dn": round(dn_v, 2), "p_up": pu if pnn >= CFG["min_n"] else None, "p_dn": pd_ if pnn >= CFG["min_n"] else None,
            "p_none": pn if pnn >= CFG["min_n"] else None, "n": pnn, "horizon": f"{int(hz)} min", "from": round(px, 2)}
    if proj["p_up"] is not None:
        proj["bias"] = "UP" if pu - pd_ >= 10 else "DOWN" if pd_ - pu >= 10 else "SIDEWAYS"
    return clean({"ok": True, "version": VERSION, "status": status, "fib": fib, "trend": tl, "proj": proj, "state": state, "data_state": data_state, "signals_on": signals_on,
            "atr": round(a, 2), "px": round(px, 2), "zones": zones_out, "decision": decision, "breakout": brk, "support_state": sup_state,
            "plan": plan, "down": dn, "rejection": rej, "traps": traps, "warn": list(dict.fromkeys(warn)), "reasons": reasons,
            "structure": {"labels": st["labels"], "events": st["events"], "trend": st["trend"], "obs": st["obs"], "fvg": fv},
            "mtf": {**mtf, "overall": overall, "conflict": conflict}, "underlying": uv, "oi": oi_state, "spread": spread, "greeks": gk,
            "quality": {"score": score, "class": cls, "parts": parts, "max": mx, "raw": raw, "possible": possible},
            "jackpot": {"ok": jp_ok, "mandatory": mand, "early": early, "ladder": ladder, "room_r": room},
            "backtest": {k: v for k, v in bt.items() if k != "signals"}, "rvol": None if rvl is None else round(rvl, 2),
            "vwap": [[sig_d.index[k].strftime("%Y-%m-%d %H:%M"), round(float(vw.iloc[k]), 2)] for k in range(max(0, len(sig_d) - 400), len(sig_d))],
            "call": cp, "horizon_min": int(hz), "tf_used": tfm,
            "rvol_note": "volume vs the average of the previous 20 candles of this strike"})


def clean(o):
    """numpy → plain python (JSON-safe, no "False" strings)."""
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, set)):
        return [clean(v) for v in o]
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, float) and not math.isfinite(o):
        return None
    return o


def call_track(d, call, a):
    """Original call plan → status changes with timestamps + trailing-SL suggestion (the original plan is never changed)."""
    E, S = float(call["entry"]), float(call.get("sl") or 0) or None
    T = [float(x) for x in (call.get("targets") or []) if float(x) > E][:3]
    t0 = str(call.get("time") or "").strip()
    K = d[d.index >= pd.Timestamp(t0)] if t0 else d.iloc[-1:]
    ev, inn, got, hi = [], None, 0, None
    zone_hi = E * 1.03
    trail = {"original_sl": S, "suggested_sl": None, "why": None}
    for ts, r in K.iterrows():
        t = ts.strftime("%Y-%m-%d %H:%M")
        if inn is None:
            if r["low"] <= zone_hi and r["high"] >= E * 0.97:
                inn = t
                ev.append({"t": t, "s": "ENTRY TRIGGERED", "why": f"traded in the entry zone ₹{E:g}–₹{zone_hi:.2f}"})
            continue
        n_hit = sum(1 for x in T if r["high"] >= x)
        if S and r["low"] <= S:
            amb = n_hit > got
            ev.append({"t": t, "s": "SL HIT", "why": f"low ₹{r['low']:g} ≤ SL ₹{S:g}" + (" · same candle touched a target (ambiguous — counted SL)" if amb else "")})
            break
        if n_hit > got:
            for k in range(got, n_hit):
                ev.append({"t": t, "s": f"T{k + 1} HIT", "why": f"high ₹{r['high']:g} ≥ T{k + 1} ₹{T[k]:g}"})
            got = n_hit
        hi = max(hi or 0, r["high"])
    st = ev[-1]["s"] if ev else ("WAITING FOR ENTRY" if not (len(K) and K["close"].iloc[-1] > zone_hi) else "MISSED — premium above the zone")
    if ev and ev[-1]["s"] == "ENTRY TRIGGERED":
        st = "TRADE ACTIVE"
    if got >= 1 and st != "SL HIT":
        after = K[K.index >= pd.Timestamp(next(e["t"] for e in ev if e["s"] == "T1 HIT"))]
        hl = pivots(after, 2)[1] if len(after) > 6 else []
        if got >= 2 and hl:
            sw = max(p for _, p, _ in hl)
            trail.update(suggested_sl=round(sw - 0.1 * a, 2), why=f"T2 hit → trail below the last confirmed swing low ₹{sw:g}")
        elif hl and min(p for _, p, _ in hl) > E:
            trail.update(suggested_sl=round(E, 2), why="T1 hit and a higher low formed above entry → cost-to-cost is justified")
        else:
            trail.update(why="T1 hit — no confirmed higher low above entry yet, keep the original SL")
        if got >= 3:
            trail["why"] = "T3 hit — final target completed"
        st = "TRAILING SL ACTIVE" if trail["suggested_sl"] and got < 3 else st
    return {"status": st, "events": ev, "entry": E, "sl": S, "targets": T, "trail": trail, "best": hi}


# ───────────────────────── 23 · calibration from logged predictions ─────────────────────────
def calib_table(log):
    rows = [x for x in log if x.get("done")]
    B = {}
    for x in rows:
        for t in x.get("targets") or []:
            if t.get("p") is None:
                continue
            b = min(4, int(t["p"] // 20))
            a = B.setdefault(b, [0, 0])
            a[0] += 1
            a[1] += bool(t.get("hit"))
    out = [{"bucket": f"{b * 20}–{b * 20 + 20}%", "n": v[0], "actual": round(v[1] / v[0] * 100)} for b, v in sorted(B.items())]
    return {"ok": sum(v[0] for v in B.values()) >= 50, "rows": out, "n": sum(v[0] for v in B.values()), "version": VERSION}


def calib_apply(cal, p):
    b = min(4, int(p // 20))
    r = next((x for x in cal["rows"] if x["bucket"].startswith(f"{b * 20}–")), None)
    if not r or r["n"] < 10:
        return p
    return round(0.5 * p + 0.5 * r["actual"])
