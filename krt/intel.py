"""🧠 KRT AI INTELLIGENCE (v213) — Indian Market Intelligence, deterministic.

Every number here is computed from candles the terminal already has (Angel): 5-min intraday (≈ 5–9 sessions) and daily (≈ 5 years for NSE,
current futures contract for MCX). Nothing is guessed:
  • 1-minute data is not loaded → 1M items are GREY (not applicable)
  • volume-at-price is not available → volume profiles are built from 5-min candles (volume spread across each candle's range) = ESTIMATED
  • spot indices have no volume → the index FUTURES 5-min candles are the volume proxy, shifted by the live basis (labelled)
  • quarter / kill-zone behaviour is a HYPOTHESIS — Q2 is only called a sweep when price actually swept the previous quarter
  • exchange holiday calendar is not loaded → weekends only
AI (if used) only explains these numbers; it never makes them.
"""
import math

import numpy as np
import pandas as pd

CFG = {
    "va": 0.70, "bins": 32, "k_swing": 3,
    "nse_q": [("Q1", "09:15", "10:45", "Opening range · accumulation watch"), ("Q2", "10:45", "12:15", "Liquidity sweep · manipulation watch"),
              ("Q3", "12:15", "13:45", "Distribution · trend development"), ("Q4", "13:45", "15:15", "Continuation · reversal watch"),
              ("CLOSE", "15:15", "15:30", "Closing phase")],
    "nse_windows": [("09:15", "09:30", "Opening volatility"), ("09:30", "10:30", "Breakout watch"), ("10:45", "11:45", "Reversal watch"),
                    ("12:00", "13:30", "Consolidation watch"), ("13:30", "14:30", "Momentum watch"), ("14:30", "15:15", "Closing breakout watch")],
    "pd": {"deep_premium": 80, "premium": 50, "discount": 20},
    "zone_tol_atr": 0.35, "min_rr": 1.5,
}
IDX = ("NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX", "MIDCPNIFTY")
MCX = ("GOLD", "SILVER", "CRUDEOIL", "NATURALGAS", "GOLDM", "SILVERM", "CRUDEOILM", "NATGASMINI", "COPPER", "ZINC", "ALUMINIUM", "LEAD", "NICKEL")


def _hm(t):
    return t.strftime("%H:%M")


def us_dst(day):
    """US daylight saving: 2nd Sunday of March → 1st Sunday of November (drives the MCX close and US-session kill zone)."""
    y = day.year
    mar = pd.Timestamp(f"{y}-03-01")
    start = mar + pd.Timedelta(days=(6 - mar.weekday()) % 7 + 7)
    nov = pd.Timestamp(f"{y}-11-01")
    end = nov + pd.Timedelta(days=(6 - nov.weekday()) % 7)
    return start <= pd.Timestamp(day).normalize() < end


def mcx_session(day):
    close = "23:30" if us_dst(day) else "23:55"
    t0 = pd.Timestamp(f"{pd.Timestamp(day).date()} 09:00")
    t1 = pd.Timestamp(f"{pd.Timestamp(day).date()} {close}")
    step = (t1 - t0) / 4
    q = [(f"Q{i + 1}", _hm(t0 + step * i), _hm(t0 + step * (i + 1)), d) for i, d in
         enumerate(["Asia / India open", "Europe open build-up", "US pre-open", "US session"])]
    us = ("18:30", "20:30") if us_dst(day) else ("19:30", "21:30")
    windows = [("09:00", "10:00", "MCX open volatility"), ("13:30", "15:00", "Europe open watch"), (us[0], us[1], "US open / data watch"),
               (_hm(t1 - pd.Timedelta(minutes=45)), close, "Closing watch")]
    return {"open": "09:00", "close": close, "quarters": q, "windows": windows, "kill": us, "dst": us_dst(day)}


# ───────────────────────── timeframes ─────────────────────────
def resample(d5, rule, mcx=False):
    agg = {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}
    off = "9h" if mcx else "9h15min"
    r = d5.resample(rule, origin="start_day", offset=off, label="left", closed="left").agg(agg).dropna(subset=["close"])
    return r


def swings(df, k=3):
    H, L = df["high"].values, df["low"].values
    sh = [i for i in range(k, len(df) - k) if H[i] == H[i - k:i + k + 1].max()]
    sl = [i for i in range(k, len(df) - k) if L[i] == L[i - k:i + k + 1].min()]
    return sh, sl


def atr(df, n=14):
    pc = df["close"].shift()
    tr = pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()], axis=1).max(axis=1)
    return float(tr.tail(n).mean()) if len(tr) else 0.0


def structure(df, name, k=3, incomplete=False):
    """HH / HL / LH / LL from CONFIRMED swings (k bars each side) + BOS / CHoCH / MSS on the last close + state."""
    if df is None or len(df) < 2 * k + 6:
        return {"tf": name, "label": "INSUFFICIENT DATA", "color": "grey", "points": [], "bars": 0 if df is None else len(df)}
    sh, sl = swings(df, k)
    H, L, C = df["high"].values, df["low"].values, df["close"].values
    a = atr(df)
    pts = sorted([(i, float(H[i]), "H") for i in sh] + [(i, float(L[i]), "L") for i in sl])
    # alternate H / L (keep the extreme of consecutive same-type points)
    alt = []
    for p in pts:
        if alt and alt[-1][2] == p[2]:
            if (p[2] == "H" and p[1] >= alt[-1][1]) or (p[2] == "L" and p[1] <= alt[-1][1]):
                alt[-1] = p
        else:
            alt.append(p)
    hs = [p for p in alt if p[2] == "H"]
    ls = [p for p in alt if p[2] == "L"]
    labels = []
    for seq, kind in ((hs, "H"), (ls, "L")):
        for j in range(1, len(seq)):
            up = seq[j][1] > seq[j - 1][1]
            labels.append((seq[j][0], ("HH" if up else "LH") if kind == "H" else ("HL" if up else "LL")))
    lab = dict(labels)
    hh = len(hs) >= 2 and hs[-1][1] > hs[-2][1]
    hl = len(ls) >= 2 and ls[-1][1] > ls[-2][1]
    lh = len(hs) >= 2 and hs[-1][1] < hs[-2][1]
    ll = len(ls) >= 2 and ls[-1][1] < ls[-2][1]
    trend = "BULL" if hh and hl else "BEAR" if lh and ll else "SIDE"
    c = float(C[-1])
    ev = None
    if hs and c > hs[-1][1]:
        ev = "BOS ↑" if trend == "BULL" else "CHoCH ↑ (MSS)"
    elif ls and c < ls[-1][1]:
        ev = "BOS ↓" if trend == "BEAR" else "CHoCH ↓ (MSS)"
    rng12 = float(df["high"].tail(12).max() - df["low"].tail(12).min())
    last_rng = float(H[-1] - L[-1])
    if a and last_rng > 2.2 * a:
        state = "Expansion"
    elif a and rng12 < 1.4 * a * 3 / 2:
        state = "Consolidation"
    elif trend == "BULL" and c < float(df["close"].iloc[-4]) and ls and c > ls[-1][1]:
        state = "Retracement"
    elif trend == "BEAR" and c > float(df["close"].iloc[-4]) and hs and c < hs[-1][1]:
        state = "Recovery"
    elif ev and "CHoCH" in ev:
        state = "Trend reversal watch"
    else:
        state = "Continuation" if trend != "SIDE" else "Range"
    label = {"BULL": "Bullish", "BEAR": "Bearish", "SIDE": "Sideways"}[trend]
    if trend == "BULL" and state == "Retracement":
        label = "Bullish · retracement"
    if trend == "BEAR" and state == "Recovery":
        label = "Bearish · recovery"
    if state == "Consolidation":
        label = "Consolidation"
    tail = alt[-7:]
    lo_, hi_ = (min(p[1] for p in tail), max(p[1] for p in tail)) if tail else (0, 1)
    pts_n = [[round((p[0] - tail[0][0]) / max(1, tail[-1][0] - tail[0][0]), 3), round((p[1] - lo_) / max(1e-9, hi_ - lo_), 3),
              lab.get(p[0], p[2]), round(p[1], 2)] for p in tail]
    return {"tf": name, "label": label, "trend": trend, "state": state, "event": ev, "color": "green" if trend == "BULL" else "red" if trend == "BEAR" else "yellow",
            "points": pts_n, "last_high": round(hs[-1][1], 2) if hs else None, "last_low": round(ls[-1][1], 2) if ls else None,
            "close": round(c, 2), "bars": len(df), "incomplete": bool(incomplete), "atr": round(a, 2)}


# ───────────────────────── volume profile (estimated) ─────────────────────────
def profile(d5, lo, hi, bins=None, va=None, shift=0.0):
    """Fixed-range profile from 5-min candles: each candle's volume is spread evenly over the price bins its high–low touches
    (ESTIMATED — no tick volume-at-price). Up volume = green candles, down = red. shift = futures → spot basis correction."""
    bins = bins or CFG["bins"]
    va = va or CFG["va"]
    if d5 is None or not len(d5) or hi <= lo:
        return None
    edges = np.linspace(lo, hi, bins + 1)
    up = np.zeros(bins)
    dn = np.zeros(bins)
    for o, h, l, c, v in d5[["open", "high", "low", "close", "volume"]].itertuples(index=False):
        h, l = h - shift, l - shift
        if not (v > 0) or h < lo or l > hi:          # v235: NaN volume never poisons the profile
            continue
        a = max(l, lo)
        b = min(h, hi)
        i0 = int(np.clip(np.searchsorted(edges, a, side="right") - 1, 0, bins - 1))
        i1 = int(np.clip(np.searchsorted(edges, b, side="right") - 1, 0, bins - 1))
        share = v / (i1 - i0 + 1)
        if (c - shift) >= (o - shift):
            up[i0:i1 + 1] += share
        else:
            dn[i0:i1 + 1] += share
    tot = up + dn
    T = float(tot.sum())
    if T <= 0:
        return None
    poc = int(tot.argmax())
    inc = {poc}
    s = tot[poc]
    a_, b_ = poc, poc
    while s < va * T and (a_ > 0 or b_ < bins - 1):
        na = tot[a_ - 1] if a_ > 0 else -1
        nb = tot[b_ + 1] if b_ < bins - 1 else -1
        if nb >= na:
            b_ += 1
            s += tot[b_]
        else:
            a_ -= 1
            s += tot[a_]
    mid = (edges[:-1] + edges[1:]) / 2
    order = np.argsort(-tot)
    hvn = [round(float(mid[i]), 2) for i in order[:6] if i != poc][:3]
    lvn = [round(float(mid[i]), 2) for i in range(a_, b_ + 1) if tot[i] < 0.35 * tot[poc]]
    return {"lo": round(float(lo), 2), "hi": round(float(hi), 2), "poc": round(float(mid[poc]), 2), "vah": round(float(edges[b_ + 1]), 2),
            "val": round(float(edges[a_]), 2), "hvn": hvn, "lvn": lvn[:6], "total": round(T), "up": round(float(up.sum())), "dn": round(float(dn.sum())),
            "imbalance": round(float((up.sum() - dn.sum()) / T * 100), 1), "bins": [[round(float(mid[i]), 2), round(float(up[i])), round(float(dn[i]))] for i in range(bins)],
            "estimated": True}


def vp_class(p, tf_df, c):
    """position vs the value area + POC / VA events on the last 6 closed bars of that timeframe."""
    if not p:
        return {"pos": "INSUFFICIENT DATA", "events": []}
    pos = "Above value area" if c > p["vah"] else "Below value area" if c < p["val"] else "Inside value area"
    ev = []
    cl = tf_df["close"].values[-6:] if tf_df is not None and len(tf_df) >= 6 else []
    hi_ = tf_df["high"].values[-6:] if len(cl) else []
    lo_ = tf_df["low"].values[-6:] if len(cl) else []
    if len(cl):
        if (lo_ <= p["poc"]).any() and cl[-1] > p["poc"] and cl[0] < p["poc"]:
            ev.append("POC reclaim")
        if (hi_ >= p["poc"]).any() and cl[-1] < p["poc"] and cl[0] > p["poc"]:
            ev.append("POC reclaim (down)")
        if (hi_ > p["vah"]).any() and cl[-1] < p["vah"] and cl[-1] > p["val"]:
            ev.append("Value-area rejection (top)")
        if (lo_ < p["val"]).any() and cl[-1] > p["val"] and cl[-1] < p["vah"]:
            ev.append("Value-area rejection (bottom)")
        if len(cl) >= 2 and (cl[-2:] > p["vah"]).all():
            ev.append("Value-area acceptance above")
        if len(cl) >= 2 and (cl[-2:] < p["val"]).all():
            ev.append("Value-area acceptance below")
        if (hi_ >= p["poc"]).any() and (lo_ <= p["poc"]).any() and abs(cl[-1] - p["poc"]) > 0.15 * (p["vah"] - p["val"] or 1):
            ev.append("POC rejection" if (cl[-1] - p["poc"]) * (cl[0] - p["poc"]) > 0 else "POC crossed")
    return {"pos": pos, "events": ev[:4], "d_poc": round(c - p["poc"], 2), "d_vah": round(c - p["vah"], 2), "d_val": round(c - p["val"], 2)}


def frvp(tf, d5vol, c, shift, name, k=3):
    """latest major swing high + swing low on this timeframe → profile between them (from the earlier of the two to now)."""
    if tf is None or len(tf) < 2 * k + 5:
        return None
    sh, sl = swings(tf, k)
    if not sh or not sl:
        return None
    ih, il = sh[-1], sl[-1]
    start = tf.index[min(ih, il)]
    hi, lo = float(tf["high"].iloc[ih]), float(tf["low"].iloc[il])
    hi = max(hi, float(tf["high"].iloc[min(ih, il):].max()))
    lo = min(lo, float(tf["low"].iloc[min(ih, il):].min()))
    p = profile(d5vol[d5vol.index >= start] if d5vol is not None else None, lo, hi, shift=shift)
    if not p:
        return None
    p.update(tf=name, swing_high=round(hi, 2), swing_low=round(lo, 2), start=str(start)[:16], cls=vp_class(p, tf, c), price=round(c, 2))
    return p


def premium_discount(hi, lo, c, name):
    if hi is None or lo is None:
        return {"tf": name, "zone": "INSUFFICIENT DATA"}
    if hi - lo <= 1e-9:
        return {"tf": name, "zone": "ZERO-WIDTH RANGE", "hi": hi, "lo": lo}
    pos = (c - lo) / (hi - lo) * 100
    z = CFG["pd"]
    zone = ("Above range" if pos > 100 else "Below range" if pos < 0 else "Deep premium" if pos >= z["deep_premium"] else
            "Premium" if pos > z["premium"] + 2 else "Equilibrium" if pos >= z["premium"] - 2 else "Discount" if pos >= z["discount"] else "Deep discount")
    return {"tf": name, "hi": round(hi, 2), "lo": round(lo, 2), "eq": round((hi + lo) / 2, 2), "price": round(c, 2), "pos": round(pos, 1), "zone": zone}


# ───────────────────────── session / quarters ─────────────────────────
def sessions(d5, now, mcx=False):
    day = d5[d5.index.normalize() == d5.index[-1].normalize()]
    model = mcx_session(now) if mcx else {"open": "09:15", "close": "15:30", "quarters": CFG["nse_q"], "windows": CFG["nse_windows"], "kill": None}
    hm = _hm(now)
    cur = next((q for q in model["quarters"] if q[1] <= hm < q[2]), None)
    live = model["open"] <= hm < model["close"] and now.weekday() < 5
    out = {"model": "MCX (exchange-aware, US DST " + ("ON" if model.get("dst") else "OFF") + ")" if mcx else "NSE", "open": model["open"], "close": model["close"],
           "quarters": [{"q": q[0], "from": q[1], "to": q[2], "desc": q[3]} for q in model["quarters"]],
           "windows": [{"from": w[0], "to": w[1], "desc": w[2]} for w in model["windows"]], "now": hm, "live": bool(live),
           "current": cur[0] if (cur and live) else "CLOSED", "kill": None, "next_in": None}
    if live:
        nxt = next((q for q in model["quarters"] if q[1] > hm), None)
        if nxt:
            out["next_in"] = int((pd.Timestamp(f"{now.date()} {nxt[1]}") - pd.Timestamp(now).tz_localize(None).floor("min")).total_seconds() // 60)
            out["next_q"] = nxt[0]
        act = [w for w in model["windows"] if w[0] <= hm < w[1]]
        out["kill"] = act[0][2] if act else None
    if not len(day):
        return out
    dt = day.index
    qstat = []
    for q in model["quarters"]:
        m = (dt.strftime("%H:%M") >= q[1]) & (dt.strftime("%H:%M") < q[2])
        x = day[m]
        if len(x):
            qstat.append({"q": q[0], "open": round(float(x["open"].iloc[0]), 2), "high": round(float(x["high"].max()), 2),
                          "low": round(float(x["low"].min()), 2), "close": round(float(x["close"].iloc[-1]), 2),
                          "dir": "UP" if x["close"].iloc[-1] >= x["open"].iloc[0] else "DOWN"})
    out["qstat"] = qstat
    orb = day.iloc[:3]
    out["or_high"], out["or_low"] = round(float(orb["high"].max()), 2), round(float(orb["low"].min()), 2)
    v = day["volume"]
    tp = (day["high"] + day["low"] + day["close"]) / 3
    out["vwap"] = round(float((tp * v).sum() / v.sum()), 2) if float(v.sum()) > 0 else round(float(tp.mean()), 2)
    out["session_dir"] = "UP" if day["close"].iloc[-1] >= day["open"].iloc[0] else "DOWN"
    if len(qstat) >= 2:
        p, c_ = qstat[-2], qstat[-1]
        sw = None
        tol = 0.25 * atr(d5)                         # a real sweep goes clearly beyond the level, not by a paisa
        if c_["high"] > p["high"] + tol and c_["close"] < p["high"]:
            sw = f"{c_['q']} took {p['q']} high ₹{p['high']:,.2f} and closed back below — buy-side sweep"
        elif c_["low"] < p["low"] - tol and c_["close"] > p["low"]:
            sw = f"{c_['q']} took {p['q']} low ₹{p['low']:,.2f} and closed back above — sell-side sweep"
        out["prev_q"], out["cur_q"], out["q_sweep"] = p, c_, sw
    # observation-window history on the sessions we have (small sample — shown as such)
    stats = []
    # v237: time-of-day strings + day keys computed ONCE (was re-formatting every candle ~1,450 times → 40 s on 120 days of 5-min data)
    hmv = np.asarray(d5.index.strftime("%H:%M"))
    dkey = np.asarray(d5.index.normalize())
    for w in model["windows"]:
        mv = []
        m_ = (hmv >= w[0]) & (hmv < w[1])
        if not m_.any():
            continue
        x_ = d5[m_]
        for _, x in x_.groupby(dkey[m_], sort=True):
            if len(x) >= 2:
                mv.append((float(x["close"].iloc[-1]) / float(x["open"].iloc[0]) - 1) * 100)
        if mv:
            stats.append({"window": w[2], "n": len(mv), "up": sum(1 for m in mv if m > 0), "avg_abs": round(float(np.mean(np.abs(mv))), 2)})
    out["window_stats"] = stats
    return out


# ───────────────────────── confluence zones ─────────────────────────
def zones(levels, c, a, tol_k=None):
    """levels: list of (price, family, reason). Cluster within tol = k × ATR; score = DISTINCT families (correlated items count once)."""
    tol = (tol_k or CFG["zone_tol_atr"]) * a if a else c * 0.002
    L = sorted([x for x in levels if x[0] and x[0] > 0], key=lambda x: x[0])
    cl = []
    for p, fam, why in L:
        if cl and abs(p - np.mean([q[0] for q in cl[-1]])) <= tol:
            cl[-1].append((p, fam, why))
        else:
            cl.append([(p, fam, why)])
    out = []
    for g in cl:
        lo, hi = min(q[0] for q in g), max(q[0] for q in g)
        pad = 0.1 * a if a else 0
        fams = sorted({q[1] for q in g})
        out.append({"lo": round(lo - pad, 2), "hi": round(hi + pad, 2), "mid": round((lo + hi) / 2, 2), "score": len(fams), "families": fams,
                    "reasons": [q[2] for q in g][:8], "dist": round((lo + hi) / 2 - c, 2), "dist_pct": round(((lo + hi) / 2 / c - 1) * 100, 2)})
    return out


def touches(z, tf):
    if tf is None or not len(tf):
        return 0
    m = (tf["low"] <= z["hi"]) & (tf["high"] >= z["lo"])
    # count separate visits
    return int((m & ~m.shift(fill_value=False)).sum())


# ───────────────────────── scenarios ─────────────────────────
def _targets_from(c_levels, entry, sl, up):
    R = abs(entry - sl)
    cand = sorted({round(x, 2) for x in c_levels if (x > entry + 0.8 * R if up else x < entry - 0.8 * R)}, reverse=not up)
    T = cand[:3]
    while len(T) < 3:
        k = len(T) + 1
        T.append(round(entry + (k + 1) * R if up else entry - (k + 1) * R, 2))
    return sorted(T, reverse=not up)


def scenario(side, zone, c, a5, a15, d5, tgt_levels, now_hm, last_hm, close_hm):
    up = side == "BULL"
    if not zone:
        return {"side": side, "status": "NO TRADE", "why": "இந்த பக்கம் confluence zone இல்லை"}
    entry_lo, entry_hi = zone["lo"], zone["hi"]
    sl = round(entry_lo - 0.25 * a15, 2) if up else round(entry_hi + 0.25 * a15, 2)
    entry = (entry_lo + entry_hi) / 2
    T = _targets_from(tgt_levels, entry, sl, up)
    rr = round(abs(T[0] - entry) / max(abs(entry - sl), 1e-9), 2)
    # live status on 5-min closed bars
    w = d5.tail(18)
    touched = ((w["low"] <= entry_hi) & (w["high"] >= entry_lo)).values
    status, why = "WAITING", "price zone-லிருந்து தூரம்"
    if (up and float(w["close"].iloc[-1]) < sl) or (not up and float(w["close"].iloc[-1]) > sl):
        status, why = "INVALIDATED", f"5-min close {'below' if up else 'above'} stop ₹{sl:,.2f}"
    elif touched.any():
        i0 = int(np.argmax(touched))
        after = w.iloc[i0:]
        sh, sl_ = swings(w.iloc[:i0 + 1], 2) if i0 >= 5 else ([], [])
        ref = (float(w["high"].iloc[:i0 + 1].tail(6).max()) if up else float(w["low"].iloc[:i0 + 1].tail(6).min()))
        mss = (after["close"] > ref).any() if up else (after["close"] < ref).any()
        swept = (after["low"] < entry_lo).any() if up else (after["high"] > entry_hi).any()
        if mss and ((up and float(w["close"].iloc[-1]) > entry_lo) or (not up and float(w["close"].iloc[-1]) < entry_hi)):
            status, why = "CONFIRMED", f"zone touch{' + sweep' if swept else ''} → 5-min MSS (close {'above' if up else 'below'} ₹{ref:,.2f})"
        else:
            status, why = ("ZONE TOUCHED" if touched[-1] else "CONFIRMATION PENDING"), f"zone தொட்டது — 5-min MSS ({'above' if up else 'below'} ₹{ref:,.2f}) இன்னும் வரல"
    elif abs(c - (entry_hi if up else entry_lo)) <= a15:
        status, why = "PRICE APPROACHING", "zone-க்கு 1 ATR (15m)-க்குள்"
    if close_hm and now_hm >= close_hm and status not in ("INVALIDATED",):
        status, why = "EXPIRED", "session முடிஞ்சது"
    return {"side": side, "zone": zone, "activation": round(entry_hi if up else entry_lo, 2), "entry": [round(entry_lo, 2), round(entry_hi, 2)],
            "sl": sl, "targets": T, "rr": rr, "status": status, "why": why,
            "confirm": ("zone-ல sell-side sweep / rejection → 5-min bullish MSS → 15-min close zone மேல" if up
                        else "zone-ல buy-side sweep / rejection → 5-min bearish MSS → 15-min close zone கீழ"),
            "invalid": f"5-min close {'below' if up else 'above'} ₹{sl:,.2f}", "ok": rr >= CFG["min_rr"]}


# ───────────────────────── main ─────────────────────────
def analyse(sym, d5, dd, now, vol5=None, basis=0.0, oi=None, smc_fn=None, trend_fn=None, kind=None):
    """d5: closed 5-min OHLCV of the instrument (spot for indices) · dd: daily · vol5: 5-min frame whose VOLUME builds the profiles
    (futures for indices, else d5) · basis: vol5 price − d5 price (subtracted from vol5 prices) · oi: {"support","resistance","pcr"}"""
    kind = kind or ("INDEX" if sym in IDX else "MCX" if sym in MCX else "STOCK")
    mcx = kind == "MCX"
    if d5 is None or len(d5) < 40:
        return {"ok": False, "symbol": sym, "status": "INSUFFICIENT DATA", "msg": "5-min candles குறைவு / கிடைக்கல"}
    if "volume" not in d5.columns:
        d5 = d5.assign(volume=0.0)
    vsrc = None
    if vol5 is None or not len(vol5) or "volume" not in vol5.columns or float(vol5["volume"].sum()) <= 0:
        vol5, basis = d5, 0.0
    if float(vol5["volume"].sum()) <= 0:                  # no volume anywhere → time-at-price (TPO) profile, labelled
        vol5 = d5.assign(volume=1.0)
        vsrc = "NO VOLUME — time-at-price (TPO) profile, not volume"
    c = float(d5["close"].iloc[-1])
    last_t = d5.index[-1]
    m15, m30, h1, h4 = (resample(d5, r, mcx) for r in ("15min", "30min", "60min", "240min"))
    nowx = pd.Timestamp(now).tz_localize(None) if getattr(now, "tzinfo", None) else pd.Timestamp(now)
    inc = lambda tf, mins: bool(len(tf) and tf.index[-1] + pd.Timedelta(minutes=mins) > last_t + pd.Timedelta(minutes=5))
    mtf = []
    if dd is not None and len(dd) > 30:
        agg = {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}
        mtf.append(structure(dd.resample("ME").agg(agg).dropna(), "Monthly", 2))
        mtf.append(structure(dd.resample("W").agg(agg).dropna(), "Weekly", 2))
        mtf.append(structure(dd, "Daily", 3))
    else:
        mtf += [{"tf": t, "label": "INSUFFICIENT DATA", "color": "grey", "points": []} for t in ("Monthly", "Weekly", "Daily")]
    mtf += [structure(h4, "4 Hour", 2, inc(h4, 240)), structure(h1, "1 Hour", 3, inc(h1, 60)), structure(m30, "30 Minutes", 3, inc(m30, 30)),
            structure(m15, "15 Minutes", 3, inc(m15, 15)), structure(d5, "5 Minutes", 3), {"tf": "1 Minute", "label": "N/A — 1-min data இந்த module-ல இல்லை", "color": "grey", "points": []}]
    T = {x["tf"]: x for x in mtf}
    htf_votes = [T[k].get("trend") for k in ("Daily", "4 Hour", "1 Hour") if T.get(k, {}).get("trend")]
    htf = "BULL" if htf_votes.count("BULL") >= 2 else "BEAR" if htf_votes.count("BEAR") >= 2 else "SIDE"
    ltf = T["15 Minutes"].get("trend") or "SIDE"
    # ── volume profiles ──
    v1 = frvp(h1, vol5, c, basis, "1H", 3)
    v15 = frvp(m15, vol5, c, basis, "15M", 3)
    days = sorted(set(vol5.index.normalize()))
    prev = cur = None
    if len(days) >= 2:
        pdf = vol5[vol5.index.normalize() == days[-2]]
        if len(pdf):
            prev = profile(pdf, float(pdf["low"].min()) - basis, float(pdf["high"].max()) - basis, shift=basis)
        tdf = vol5[vol5.index.normalize() == days[-1]]
        if len(tdf) >= 3:
            cur = profile(tdf, float(tdf["low"].min()) - basis, float(tdf["high"].max()) - basis, shift=basis)
    extra = []
    if v15:
        m = m15.tail(8)
        va = vol5.groupby(vol5.index.floor("15min"))["volume"].sum()
        rv = float(va.iloc[-1] / va.tail(30).mean()) if len(va) > 5 and va.tail(30).mean() > 0 and not vsrc else None
        if m["close"].iloc[-1] > v15["vah"] and (rv or 0) >= 1.5:
            extra.append("Volume breakout (15M close above VAH, RVOL %.1f×)" % rv)
        if m["close"].iloc[-1] < v15["val"] and (rv or 0) >= 1.5:
            extra.append("Volume breakdown (15M close below VAL, RVOL %.1f×)" % rv)
        if (m["high"].iloc[-4:-1] > v15["vah"]).any() and m["close"].iloc[-1] < v15["vah"]:
            extra.append("Failed value-area breakout (top)")
        if (m["low"].iloc[-4:-1] < v15["val"]).any() and m["close"].iloc[-1] > v15["val"]:
            extra.append("Failed value-area breakdown (bottom)")
        if not vsrc and len(va) > 8 and va.tail(4).mean() < 0.6 * va.tail(30).mean():
            extra.append("Volume dry-up (last hour)")
        if rv and rv >= 2:
            extra.append(f"Relative volume expansion {rv:.1f}×")
        for z in v15["lvn"]:
            if (m["low"].iloc[-2:] <= z).any() and (m["high"].iloc[-2:] >= z).any() and abs(m["close"].iloc[-1] - z) > 0.3 * (v15["vah"] - v15["val"] or 1):
                extra.append(f"Low-volume rejection near ₹{z:,.2f}")
                break
        inside = (m["close"] <= v15["vah"]) & (m["close"] >= v15["val"])
        if inside.all():
            hl = (m["close"] - m["low"]) / (m["high"] - m["low"]).replace(0, np.nan)
            extra.append("Intraday accumulation (closes in upper half inside value)" if hl.mean() > 0.6 else
                         "Intraday distribution (closes in lower half inside value)" if hl.mean() < 0.4 else "Balance inside value")
        if prev and cur:
            mg = cur["poc"] - prev["poc"]
            extra.append(f"POC migration {'↑' if mg > 0 else '↓'} ₹{prev['poc']:,.2f} → ₹{cur['poc']:,.2f}")
    comp = None
    if v1 and v15:
        p1, p15 = v1["cls"]["pos"], v15["cls"]["pos"]
        if "Above" in p1 and "Above" in p15:
            comp = "Both timeframes bullish (price above both value areas)"
        elif "Below" in p1 and "Below" in p15:
            comp = "Both timeframes bearish (price below both value areas)"
        elif htf == "BULL" and ("Below" in p15 or "Inside" in p15):
            comp = "Higher timeframe bullish with lower timeframe pullback"
        elif htf == "BEAR" and ("Above" in p15 or "Inside" in p15):
            comp = "Higher timeframe bearish with lower timeframe recovery"
        else:
            comp = "Conflicting volume structure"
    happened = []
    for p in (v1, v15):
        if not p:
            continue
        happened.append(f"{p['tf']}: swing ₹{p['swing_low']:,.2f} → ₹{p['swing_high']:,.2f} · POC ₹{p['poc']:,.2f} · VA ₹{p['val']:,.2f}–₹{p['vah']:,.2f} · price {p['cls']['pos'].lower()}")
        happened += [f"{p['tf']}: {e}" for e in p["cls"]["events"]]
    happened += extra[:4]
    # ── premium / discount ──
    pd1 = premium_discount(v1["swing_high"] if v1 else None, v1["swing_low"] if v1 else None, c, "1H")
    pd15 = premium_discount(v15["swing_high"] if v15 else None, v15["swing_low"] if v15 else None, c, "15M")
    pd_note = None
    z1 = pd1.get("zone", "")
    if htf == "BULL" and "iscount" in z1:
        pd_note = "Bullish HTF + discount → CE retracement setup possible (confirmation வேணும்)"
    elif htf == "BEAR" and "remium" in z1:
        pd_note = "Bearish HTF + premium → PE retracement setup possible (confirmation வேணும்)"
    elif htf == "BULL" and z1 == "Deep premium":
        pd_note = "Bullish HTF + deep premium → இந்த strategy-ல துரத்த வேண்டாம்"
    elif htf == "BEAR" and z1 == "Deep discount":
        pd_note = "Bearish HTF + deep discount → இந்த strategy-ல துரத்த வேண்டாம்"
    # ── sessions ──
    ses = sessions(d5, nowx, mcx)
    # ── confluence ──
    a15 = atr(m15) or atr(d5) * 2
    a1 = atr(h1) or a15 * 2
    lv = []
    for p, tag in ((v1, "1H"), (v15, "15M")):
        if p:
            lv += [(p["poc"], "vp", f"{tag} POC"), (p["vah"], "vp", f"{tag} VAH"), (p["val"], "vp", f"{tag} VAL")]
            lv += [(h, "vp", f"{tag} HVN") for h in p["hvn"][:1]]
    if prev:
        lv += [(prev["poc"], "vp", "Prev session POC"), (prev["vah"], "vp", "Prev session VAH"), (prev["val"], "vp", "Prev session VAL")]
    if dd is not None and len(dd) > 6:
        dpr = dd.iloc[-2] if dd.index[-1].normalize() == last_t.normalize() else dd.iloc[-1]
        lv += [(float(dpr["high"]), "lvl", "Previous day high"), (float(dpr["low"]), "lvl", "Previous day low")]
        wk = dd[dd.index < last_t.normalize() - pd.Timedelta(days=last_t.weekday())].tail(5)
        if len(wk):
            lv += [(float(wk["high"].max()), "lvl", "Previous week high"), (float(wk["low"].min()), "lvl", "Previous week low")]
    if ses.get("or_high"):
        lv += [(ses["or_high"], "lvl", "Opening range high"), (ses["or_low"], "lvl", "Opening range low"), (ses["vwap"], "vwap", "Session VWAP")]
    if h1 is not None and len(h1) > 10:
        sh, sl = swings(h1, 3)
        lv += [(float(h1["high"].iloc[i]), "swing", "1H swing high") for i in sh[-3:]]
        lv += [(float(h1["low"].iloc[i]), "swing", "1H swing low") for i in sl[-3:]]
        sh2 = [float(h1["high"].iloc[i]) for i in sh]
        sl2 = [float(h1["low"].iloc[i]) for i in sl]
        hh_ = [x for x in sh2[-6:]]
        for i in range(len(hh_)):
            for j in range(i + 1, len(hh_)):
                if abs(hh_[i] - hh_[j]) <= 0.15 * a1:
                    lv.append(((hh_[i] + hh_[j]) / 2, "liq", "Equal highs (buy-side liquidity)"))
        ll_ = sl2[-6:]
        for i in range(len(ll_)):
            for j in range(i + 1, len(ll_)):
                if abs(ll_[i] - ll_[j]) <= 0.15 * a1:
                    lv.append(((ll_[i] + ll_[j]) / 2, "liq", "Equal lows (sell-side liquidity)"))
    if v1:
        r = v1["swing_high"] - v1["swing_low"]
        lv += [(v1["swing_high"] - 0.5 * r, "fib", "Fib 50 % (1H)"), (v1["swing_high"] - 0.618 * r, "fib", "Fib 61.8 % (1H)")]
    smc15 = None
    if smc_fn is not None:
        try:
            smc15 = smc_fn(m15)
            lv += [((z["lo"] + z["hi"]) / 2, "smc", f"{'Bullish' if z['side'] == 'UP' else 'Bearish'} order block (15M)") for z in smc15.get("obs", [])[:3]]
            lv += [((z["lo"] + z["hi"]) / 2, "smc", f"{'Bullish' if z['side'] == 'UP' else 'Bearish'} FVG (15M)") for z in smc15.get("fvg", [])[:3]]
        except Exception:
            smc15 = None
    if trend_fn is not None and h1 is not None and len(h1) > 20:
        try:
            tl = trend_fn(h1)
            if tl.get("res"):
                lv.append((tl["res"]["now"], "trend", "1H resistance trendline"))
            if tl.get("sup"):
                lv.append((tl["sup"]["now"], "trend", "1H support trendline"))
        except Exception:
            pass
    if oi:
        if oi.get("resistance"):
            lv.append((float(oi["resistance"]), "oi", "Max call OI (resistance)"))
        if oi.get("support"):
            lv.append((float(oi["support"]), "oi", "Max put OI (support)"))
    lim = max(10 * a15, c * 0.04)
    Zs = [z for z in zones(lv, c, a15) if abs(z["dist"]) <= lim]
    for z in Zs:
        z["touches"] = touches(z, m15.tail(80))
        z["fresh"] = z["touches"] <= 1
    above = [z for z in Zs if z["lo"] > c]
    below = [z for z in Zs if z["hi"] < c]
    red = max(above, key=lambda z: (z["score"], -z["dist"]), default=None)
    green = max(below, key=lambda z: (z["score"], z["dist"]), default=None)
    on = [z for z in Zs if z["lo"] <= c <= z["hi"]]
    near = sorted([z for z in Zs if z is not red and z is not green and z["score"] >= 2], key=lambda z: abs(z["dist"]))
    yellow = on[0] if on else (near[0] if near else None)
    # ── scenarios ──
    tg_up = [z["mid"] for z in above] + [x for x in ([v1["vah"], v1["swing_high"]] if v1 else []) if x > c]
    tg_dn = [z["mid"] for z in below] + [x for x in ([v1["val"], v1["swing_low"]] if v1 else []) if x < c]
    bull_zone = green or (yellow if yellow and yellow["hi"] < c else None)
    bear_zone = red or (yellow if yellow and yellow["lo"] > c else None)
    close_hm = ses["close"] if True else None
    a5 = atr(d5)
    bull = scenario("BULL", bull_zone, c, a5, a15, d5, tg_up + [bull_zone["hi"] + k * a15 for k in (2, 3, 4)] if bull_zone else [], ses["now"], _hm(last_t), close_hm if ses.get("live") else None)
    bear = scenario("BEAR", bear_zone, c, a5, a15, d5, tg_dn + [bear_zone["lo"] - k * a15 for k in (2, 3, 4)] if bear_zone else [], ses["now"], _hm(last_t), close_hm if ses.get("live") else None)
    # ── v235 ICT / SMC execution engine replaces the old zone scenarios: entry = 5M FVG after sweep + MSS, stop = beyond the swept
    #    extreme, targets = real liquidity pools only (no R-multiple filler). Old fields stay so the call card / option plan keep working.
    ict = None
    try:
        from . import ictsmc as ICT
        ict = ICT.engine(d5, m15, h1, dd, htf, ltf, ses, Zs, last_px=c, live=ses.get("live"))
        if ict.get("ok"):
            bull = ICT.to_scenario(ict["setups"]["BULL"], a15)
            bear = ICT.to_scenario(ict["setups"]["BEAR"], a15)
    except Exception as e:
        ict = {"ok": False, "why": f"ICT engine: {type(e).__name__} {str(e)[:120]}"}
    # ── freshness ──
    lag = (nowx - (last_t + pd.Timedelta(minutes=5))).total_seconds() / 60
    fresh = "LIVE" if ses["live"] and lag <= 12 else "STALE" if ses["live"] else "MARKET CLOSED — last closed candle " + str(last_t)[:16]
    # ── checklist ──
    v15c = (v15 or {}).get("cls", {})
    v1c = (v1 or {}).get("cls", {})
    want = "BULL" if htf == "BULL" else "BEAR" if htf == "BEAR" else None
    def st(ok, pend=False, na=False):
        return "na" if na else "ok" if ok else "pend" if pend else "fail"
    side_sc = bull if want == "BULL" else bear if want == "BEAR" else (bull if bull.get("ok") else bear)
    m5 = T["5 Minutes"]
    rvol = None
    try:
        va_ = vol5.groupby(vol5.index.floor("15min"))["volume"].sum()
        rvol = round(float(va_.iloc[-1] / va_.tail(30).mean()), 2) if va_.tail(30).mean() > 0 and not vsrc else None
    except Exception:
        pass
    sweep = bool(ses.get("q_sweep")) or any("sweep" in (r or "").lower() for r in [])
    _is = ((ict or {}).get("setups") or {}).get(side_sc.get("side") or "BULL") or {}
    _st = {x["n"]: x for x in _is.get("steps") or []}
    stp = lambda n: _st.get(n) or {"status": "pend", "value": "—"}
    ck = [
        ("Higher timeframe bias", st(htf != "SIDE"), {"BULL": "Bullish", "BEAR": "Bearish", "SIDE": "Mixed"}[htf], True),
        ("Daily market structure", st(T["Daily"].get("trend") == want, na=T["Daily"].get("color") == "grey"), T["Daily"]["label"], False),
        ("4H market structure", st(T["4 Hour"].get("trend") == want, na=T["4 Hour"].get("color") == "grey"), T["4 Hour"]["label"], False),
        ("1H market structure", st(T["1 Hour"].get("trend") == want or T["1 Hour"].get("state") in ("Retracement", "Recovery"), na=T["1 Hour"].get("color") == "grey"), T["1 Hour"]["label"], True),
        ("15M volume profile", st(bool(v15) and ((want == "BULL" and "Below" not in v15c.get("pos", "")) or (want == "BEAR" and "Above" not in v15c.get("pos", ""))), na=not v15), v15c.get("pos", "—"), False),
        ("1H volume profile", st(bool(v1) and ((want == "BULL" and "Below" not in v1c.get("pos", "")) or (want == "BEAR" and "Above" not in v1c.get("pos", ""))), na=not v1), v1c.get("pos", "—"), False),
        ("Premium / discount alignment", st((want == "BULL" and "iscount" in pd1.get("zone", "")) or (want == "BEAR" and "remium" in pd1.get("zone", "")), pend=True), pd1.get("zone", "—"), True),
        ("Active kill zone", st(bool(ses.get("kill")), pend=ses["live"], na=not ses["live"]), ses.get("kill") or ("closed" if not ses["live"] else "—"), False),
        ("Current quarter", "obs", ses.get("current"), False),
        ("Liquidity sweep (5M, ICT)", st(stp(4)["status"] == "ok", pend=True), stp(4)["value"] or ses.get("q_sweep") or "இல்லை", True),
        ("Displacement", st(stp(6)["status"] == "ok", pend=True), stp(6)["value"] or "—", False),
        ("Order block confirmation", st(bool(smc15 and smc15.get("obs")), pend=True), f"{len((smc15 or {}).get('obs', []))} un-mitigated (15M)", False),
        ("Fair value gap (5M, after MSS)", st(stp(8)["status"] == "ok", pend=True), stp(8)["value"] or "—", True),
        ("FVG retest", st(stp(9)["status"] == "ok", pend=True), stp(9)["value"] or "—", False),
        ("Breaker block", "na", "இந்த version-ல கணக்கு இல்லை", False),
        ("15M candle close", st(side_sc.get("status") == "CONFIRMED", pend=True), side_sc.get("status", "—"), True),
        ("5M market structure shift", st(stp(7)["status"] == "ok", pend=True), stp(7)["value"] or m5.get("event") or "இல்லை", True),
        ("1M precision entry", "na", "1-min data இல்லை", False),
        ("VWAP alignment", st(bool(ses.get("vwap")) and ((want == "BULL" and c > ses["vwap"]) or (want == "BEAR" and c < ses["vwap"])), na=not ses.get("vwap")), f"VWAP ₹{ses.get('vwap', 0):,.2f}" if ses.get("vwap") else "—", False),
        ("Relative volume", st((rvol or 0) >= 1.2, pend=True), f"{rvol}×" if rvol else "—", False),
        ("Option chain confirmation", st(bool(oi) and ((want == "BULL" and (oi.get("pcr") or 0) >= 1) or (want == "BEAR" and (oi.get("pcr") or 9) < 1)), na=not oi), f"PCR {oi.get('pcr')}" if oi else "chain இல்லை", False),
        ("Risk reward validation", st(bool(side_sc.get("ok"))), f"R:R {side_sc.get('rr', '—')}", True),
        ("Market data freshness", st(fresh == "LIVE", pend=not ses["live"]), fresh, True),
        ("Spread and liquidity", "pend", "option quote-ல check (கீழே)", False),
    ]
    checklist = [{"n": i + 1, "item": a, "status": b, "value": str(v), "mandatory": m} for i, (a, b, v, m) in enumerate(ck)]
    mand = [x for x in checklist if x["mandatory"]]
    if fresh.startswith("MARKET CLOSED") and not ses["live"]:
        pass
    # ── final ──
    sc_ = side_sc
    final, reason, nxt = "NO TRADE", "", ""
    if htf == "SIDE":
        final, reason, nxt = "NO TRADE", "Higher timeframes ஒத்துப்போகல (mixed)", "Daily / 4H / 1H-ல 2 ஒரே பக்கம் ஆகணும்"
    elif sc_.get("status") == "INVALIDATED":
        final, reason, nxt = "SETUP INVALIDATED", sc_.get("why", ""), "புது zone உருவாக காத்திருங்க"
    elif sc_.get("status") == "MISSED":
        final, reason, nxt = "NO TRADE — MISSED", sc_.get("why", ""), "துரத்த வேண்டாம் — புது sweep / FVG"
    elif sc_.get("status") == "TARGET HIT":
        final, reason, nxt = "SETUP DONE", sc_.get("why", ""), (sc_.get("ict") or {}).get("next") or "புது setup"
    elif not sc_.get("zone"):
        final, reason, nxt = "NO TRADE", sc_.get("why", "") or "ICT chain FVG வரை வரல", sc_.get("next") or "liquidity sweep + MSS + FVG"
    elif not sc_.get("ok"):
        final, reason, nxt = "NO TRADE", f"R:R {sc_.get('rr')} < {CFG['min_rr']} (target = அடுத்த liquidity)", "சிறந்த zone / target வரணும்"
    elif sc_.get("status") == "CONFIRMED":
        strong = all(x["status"] == "ok" for x in mand) and (rvol or 0) >= 1.2
        final = ("STRONG BULLISH SETUP" if strong else "BULLISH SETUP") if want == "BULL" else ("STRONG BEARISH SETUP" if strong else "BEARISH SETUP")
        reason, nxt = sc_["why"], "entry zone-க்குள்ள மட்டும் · stop கட்டாயம்"
    elif sc_.get("status") in ("ZONE TOUCHED", "CONFIRMATION PENDING"):
        final, reason, nxt = "WAIT FOR MSS", sc_["why"], sc_["confirm"]
    elif sc_.get("status") == "PRICE APPROACHING":
        final, reason, nxt = "WAIT FOR RETRACEMENT", f"price zone ₹{sc_['entry'][0]:,.2f}–₹{sc_['entry'][1]:,.2f}-ஐ நெருங்குது", "zone touch + MSS"
    elif sc_.get("status") == "EXPIRED":
        final, reason, nxt = "NO TRADE", "session முடிஞ்சது", "அடுத்த session"
    else:
        if want == "BULL" and v15 and c > v15["vah"]:
            final, reason, nxt = "WAIT FOR RETEST", "price value area-க்கு மேல — chase வேண்டாம்", f"₹{v15['vah']:,.2f} (15M VAH) retest"
        elif want == "BEAR" and v15 and c < v15["val"]:
            final, reason, nxt = "WAIT FOR RETEST", "price value area-க்கு கீழ — chase வேண்டாம்", f"₹{v15['val']:,.2f} (15M VAL) retest"
        else:
            final, reason, nxt = "WAIT FOR RETRACEMENT", "price entry zone-ல இல்லை", f"₹{sc_['entry'][0]:,.2f}–₹{sc_['entry'][1]:,.2f} zone"
    if fresh.startswith("STALE"):
        final, reason, nxt = "INSUFFICIENT DATA", "5-min data பழையது (stale)", "data refresh"
    bias_t = {"BULL": "ஏறுமுகம் (bullish)", "BEAR": "இறங்குமுகம் (bearish)", "SIDE": "தெளிவில்லை (mixed)"}[htf]
    zt = lambda z: f"₹{z['lo']:,.2f}–₹{z['hi']:,.2f}" if z else "—"
    concl = {
        "big_picture": {"ta": f"Daily / 4H / 1H சேர்ந்து: {bias_t}. Monthly {T['Monthly']['label']}, Weekly {T['Weekly']['label']}.",
                        "en": f"Higher timeframes: {htf.lower()} (Daily {T['Daily']['label']}, 4H {T['4 Hour']['label']}, 1H {T['1 Hour']['label']})."},
        "what_happened": {"ta": " · ".join(happened[:3]) or "—", "en": " · ".join(happened[:3]) or "—"},
        "condition": {"ta": f"Price ₹{c:,.2f} · 1H {pd1.get('zone', '—')} ({pd1.get('pos', '—')}%) · 15M {v15c.get('pos', '—')}",
                      "en": f"Price ₹{c:,.2f}, 1H dealing range {pd1.get('zone', '—')}, 15M {v15c.get('pos', '—')}."},
        "zones": {"ta": f"🔴 {zt(red)} · 🟡 {zt(yellow)} · 🟢 {zt(green)}", "en": f"Red {zt(red)} · Yellow {zt(yellow)} · Green {zt(green)}"},
        "wait_for": {"ta": nxt, "en": nxt},
        "bull": {"ta": f"{zt(bull.get('zone'))} zone-ல rejection + 5m MSS → T1 ₹{(bull.get('targets') or [0])[0]:,.2f}" if bull.get("zone") else "—",
                 "en": f"Pullback into {zt(bull.get('zone'))} + 5m bullish MSS → targets {bull.get('targets')}" if bull.get("zone") else "—"},
        "bear": {"ta": f"{zt(bear.get('zone'))} zone-ல rejection + 5m MSS → T1 ₹{(bear.get('targets') or [0])[0]:,.2f}" if bear.get("zone") else "—",
                 "en": f"Rally into {zt(bear.get('zone'))} + 5m bearish MSS → targets {bear.get('targets')}" if bear.get("zone") else "—"},
        "invalid": {"ta": f"CE: {bull.get('invalid', '—')} · PE: {bear.get('invalid', '—')}", "en": f"Bull: {bull.get('invalid', '—')} · Bear: {bear.get('invalid', '—')}"},
        "status": {"ta": f"{final} — {reason}", "en": f"{final} — {reason}"},
        "final": {"ta": ("Confirmation வந்தாச்சு — entry zone + stop-ஓட மட்டும்." if "SETUP" in final and "INVALID" not in final else
                         f"இப்போ entry இல்லை. {nxt} வரைக்கும் காத்திருங்க."),
                  "en": ("Confirmed — trade only inside the entry zone with the stop." if "SETUP" in final and "INVALID" not in final else f"No entry yet. Wait for: {nxt}.")},
    }
    hdr = {"symbol": sym, "kind": kind, "exchange": "MCX" if mcx else "NSE", "price": round(c, 2), "time": str(last_t)[:16], "session": ses["model"],
           "live": ses["live"], "htf": htf, "ltf": ltf, "vp1": v1c.get("pos", "—"), "vp15": v15c.get("pos", "—"), "pd": pd1.get("zone", "—"),
           "quarter": ses.get("current"), "kill": ses.get("kill"), "exec": final, "fresh": fresh,
           "volume_source": vsrc or ("index futures (proxy, basis-corrected)" if kind == "INDEX" and basis else "instrument 5-min volume")}
    k15 = [[str(t)[:16], round(float(r.open), 2), round(float(r.high), 2), round(float(r.low), 2), round(float(r.close), 2), round(float(r.volume))]
           for t, r in m15.tail(200).iterrows()]
    vsrc5 = vol5 if (vol5 is not None and len(vol5) and not vsrc) else None
    k5 = [[str(t)[:16], round(float(r.open), 2), round(float(r.high), 2), round(float(r.low), 2), round(float(r.close), 2),
           round(float(vsrc5["volume"].get(t, 0))) if vsrc5 is not None else round(float(r.volume))] for t, r in d5.tail(450).iterrows()]
    ns = len(set(d5.index.normalize()))
    bt = {"status": "DATA UNAVAILABLE", "why": f"இங்க {ns} session 5-min data மட்டும் இருக்கு — நம்பகமான backtest-க்கு குறைந்தது 60 session வேணும். win % கணக்கு போடல (கற்பனை எண் தர மாட்டோம்).", "sessions": ns}
    return {"ok": True, "header": hdr, "k15": k15, "k5": k5, "backtest": bt, "mtf": mtf, "vp1": v1, "vp15": v15, "vp_prev": prev, "vp_today": cur, "vp_extra": extra, "vp_compare": comp,
            "happened": happened, "pd": [pd1, pd15], "pd_note": pd_note, "session": ses, "zones": Zs[-30:], "red": red, "yellow": yellow, "green": green,
            "bull": bull, "bear": bear, "ict": ict, "checklist": checklist, "final": final, "reason": reason, "next": nxt, "conclusion": concl,
            "basis": round(basis, 2), "atr15": round(a15, 2), "notes": ["Volume profiles = ESTIMATED from 5-min candles (no tick volume-at-price)",
                                                                       "Quarter / kill-zone = hypothesis; Q2 'sweep' only when price actually swept",
                                                                       "Exchange holiday calendar not loaded (weekends only)", "1-min data not loaded → 1M items N/A"]}


def telegram_text(R):
    if not R.get("ok"):
        return f"{R.get('symbol')}: {R.get('status')}"
    h, b, s = R["header"], R["bull"], R["bear"]
    zt = lambda z: f"₹{z['lo']:,.2f}–₹{z['hi']:,.2f}" if z else "—"
    lines = [f"🧠 KRT AI INTELLIGENCE — {h['symbol']} ({h['exchange']})", f"Price ₹{h['price']:,.2f} · {h['time']} IST",
             f"HTF {h['htf']} · LTF {h['ltf']} · 1H VP {h['vp1']} · 15M VP {h['vp15']} · {h['pd']}",
             f"🔴 {zt(R['red'])}  🟡 {zt(R['yellow'])}  🟢 {zt(R['green'])}",
             f"🟢 Bull: entry {b.get('entry')} SL {b.get('sl')} T {b.get('targets')} R:R {b.get('rr')} · {b.get('status')}",
             f"🔴 Bear: entry {s.get('entry')} SL {s.get('sl')} T {s.get('targets')} R:R {s.get('rr')} · {s.get('status')}",
             f"➡ {R['final']} — {R['reason']}", f"Next: {R['next']}", "⚠ Deterministic analysis · paper first · not advice"]
    return "\n".join(lines)
