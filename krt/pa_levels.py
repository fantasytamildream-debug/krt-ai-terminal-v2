"""📏 v172 PRICE-ACTION LEVELS — Support / Resistance + Rejection + Breakout / Retest (the "1st / 2nd / 3rd Rejection · Trend decide zone ·
1st / 2nd / 3rd Support" lines people draw on TradingView), built ONLY from the market's own past reactions:

  levels     · 15-min swing highs / lows + 1-hour swing points (HTF) + previous day high / low / close + today's open, clustered into
               ZONES (a level is a band, never one exact price). Above price → 1st / 2nd / 3rd Rejection, below → 1st / 2nd / 3rd Support.
  decide     · Trend decide zone = previous day pivot (H+L+C)/3, snapped to a real reaction zone when one is close.
  events     · per zone on closed 15-min candles: BREAKOUT (close above) · RETEST HOLD · FAILED BREAKOUT · FALSE BREAKOUT / LIQUIDITY
               SWEEP (wick through, close back) · REJECTION (long upper wick, bearish close) · SUPPORT HOLD · BREAKDOWN · RETEST FAIL.
  setup      · the doc's scoring: HTF level +2 · repeated reaction +2 · volume +1 · VWAP +1 · market structure +2 · sweep / rejection +1 ·
               breakout + retest +2 · risk-reward +1 → A ≥ 8 · B 5–7 · C < 5 (skip). Entry / invalidation SL / T1 (half-way) · T2 (next
               level) · T3 (the one after).
  backtest   · the SAME rules replayed walk-forward on the candles we have (levels from data BEFORE each bar only) → how often T1 came
               before SL per grade. Line touch ≠ entry, line break ≠ guaranteed move — this is a base rate, not a promise.
"""
import numpy as np
import pandas as pd

CFG = {"w15": 3, "w60": 2, "tol_pct": 0.06, "tol_atr": 0.25, "gap_pct": 0.12, "n_side": 3, "recent": 8, "vol_x": 1.3,
       "wick": 0.5, "a": 8, "b": 5, "rr": 1.5}


def _rs(d, rule):
    agg = {"open": "first", "high": "max", "low": "min", "close": "last"}
    if "volume" in d.columns:
        agg["volume"] = "sum"
    r = d.resample(rule, label="left", closed="left", origin="start_day", offset="15min").agg(agg).dropna(subset=["close"])
    last = d.index[-1] + pd.Timedelta(minutes=5)
    return r[r.index + pd.Timedelta(rule) <= last]


def _atr(f, n=14):
    h, l, c = f["high"].values, f["low"].values, f["close"].values
    if len(c) < 2:
        return float(h[-1] - l[-1]) if len(c) else 0.0
    tr = np.maximum(h[1:] - l[1:], np.maximum(abs(h[1:] - c[:-1]), abs(l[1:] - c[:-1])))
    return float(tr[-n:].mean())


def _piv(f, w):
    h, l = f["high"].values, f["low"].values
    out = []
    for i in range(w, len(h) - w):
        if h[i] == h[i - w:i + w + 1].max():
            out.append((float(h[i]), "H", f.index[i]))
        if l[i] == l[i - w:i + w + 1].min():
            out.append((float(l[i]), "L", f.index[i]))
    return out


def _vwap(d):
    day = d[d.index.date == d.index[-1].date()]
    tp = (day["high"] + day["low"] + day["close"]) / 3
    v = day["volume"] if "volume" in day.columns else None
    if v is None or float(v.sum() or 0) <= 0:
        return float(tp.mean()), False                 # index spot has no volume → plain average of typical price ("VWAP≈")
    return float((tp * v).sum() / v.sum()), True


def zones(d5):
    """d5: 5-min OHLC(V) of the underlying (≥ 2 days). → dict with px, tol, zones (all), R (above, nearest first), S (below), decide."""
    d5 = d5[~d5.index.duplicated()].sort_index()
    m15, h1 = _rs(d5, "15min"), _rs(d5, "60min")
    if len(m15) < 10:
        return None
    px = float(d5["close"].iloc[-1])
    atr15 = _atr(m15) or px * 0.002
    tol = max(px * CFG["tol_pct"] / 100, atr15 * CFG["tol_atr"])
    pts = [(p, k, False, "15m swing") for p, k, _ in _piv(m15, CFG["w15"])] + [(p, k, True, "1H swing") for p, k, _ in _piv(h1, CFG["w60"])]
    days = sorted(set(d5.index.date))
    pdh = pdl = pdc = None
    if len(days) >= 2:
        pv = d5[d5.index.date == days[-2]]
        pdh, pdl, pdc = float(pv["high"].max()), float(pv["low"].min()), float(pv["close"].iloc[-1])
        pts += [(pdh, "H", True, "prev-day high"), (pdl, "L", True, "prev-day low"), (pdc, "C", True, "prev-day close")]
        tod = d5[d5.index.date == days[-1]]
        if len(tod):
            pts.append((float(tod["open"].iloc[0]), "O", True, "today open / gap zone"))
    pts.sort(key=lambda x: x[0])
    cl = []
    for p in pts:
        if cl and p[0] - np.mean([q[0] for q in cl[-1]]) <= tol:
            cl[-1].append(p)
        else:
            cl.append([p])
    Z = []
    for c in cl:
        ps = [q[0] for q in c]
        mid = float(np.mean(ps))
        lo, hi = min(ps), max(ps)
        if hi - lo < tol:
            lo, hi = mid - tol / 2, mid + tol / 2
        n = sum(1 for q in c if q[3] in ("15m swing", "1H swing"))
        Z.append({"mid": round(mid, 2), "lo": round(lo, 2), "hi": round(hi, 2), "n": n, "htf": any(q[2] for q in c),
                  "src": sorted(set(q[3] for q in c)), "strength": n + (2 if any(q[2] for q in c) else 0)})
    strong = [z for z in Z if z["n"] >= 2 or z["htf"]]

    def pick(cands):
        out = []
        for z in cands:
            if out and abs(z["mid"] - out[-1]["mid"]) < px * CFG["gap_pct"] / 100:
                if z["strength"] > out[-1]["strength"]:
                    out[-1] = z
                continue
            out.append(z)
            if len(out) >= CFG["n_side"] + 1:
                break
        return out
    R = pick(sorted([z for z in strong if z["mid"] > px], key=lambda z: z["mid"]))
    S = pick(sorted([z for z in strong if z["mid"] <= px], key=lambda z: -z["mid"]))
    dec = None
    if pdh is not None:
        P = (pdh + pdl + pdc) / 3
        near = sorted([z for z in strong if abs(z["mid"] - P) <= 2 * tol], key=lambda z: abs(z["mid"] - P))
        dec = {"mid": near[0]["mid"] if near else round(P, 2), "pivot": round(P, 2), "snapped": bool(near)}
    vw, real = _vwap(d5)
    return {"px": px, "tol": round(tol, 2), "atr15": round(atr15, 2), "zones": Z, "R": R, "S": S, "decide": dec, "m15": m15,
            "vwap": round(vw, 2), "vwap_real": real, "pdh": pdh, "pdl": pdl}


def events(z, m15, tol):
    """events on the last CFG['recent'] closed 15-min candles for one zone → list of (time, code, text)."""
    f = m15.tail(CFG["recent"] + 1)
    o, h, l, c = (f[k].values for k in ("open", "high", "low", "close"))
    ev, state = [], None
    for i in range(1, len(f)):
        rng = max(h[i] - l[i], 1e-9)
        t = f.index[i].strftime("%Y-%m-%d %H:%M")
        up_w, dn_w = (h[i] - max(o[i], c[i])) / rng, (min(o[i], c[i]) - l[i]) / rng
        if c[i - 1] <= z["hi"] < c[i]:
            ev.append((t, "BO", "BREAKOUT — 15m close above")); state = "BO"
        elif c[i - 1] >= z["lo"] > c[i]:
            ev.append((t, "BD", "BREAKDOWN — 15m close below")); state = "BD"
        elif state == "BO" and l[i] <= z["hi"] + tol * 0.3 and c[i] > z["hi"]:
            ev.append((t, "RH", "RETEST HOLD — came back, held above")); state = "RH"
        elif state in ("BO", "RH") and c[i] < z["lo"]:
            ev.append((t, "FB", "FAILED BREAKOUT — back below")); state = None
        elif state == "BD" and h[i] >= z["lo"] - tol * 0.3 and c[i] < z["lo"]:
            ev.append((t, "RF", "RETEST FAIL — came back, rejected below")); state = "RF"
        elif h[i] > z["hi"] and c[i] <= z["hi"] and c[i - 1] < z["hi"]:
            ev.append((t, "SWH", "FALSE BREAKOUT / LIQUIDITY SWEEP — wick above, close back")); state = None
        elif l[i] < z["lo"] and c[i] >= z["lo"] and c[i - 1] > z["lo"]:
            ev.append((t, "SWL", "FALSE BREAKDOWN / LIQUIDITY SWEEP — wick below, close back")); state = None
        elif h[i] >= z["lo"] and c[i] < z["lo"] and up_w >= CFG["wick"] and c[i] < o[i]:
            ev.append((t, "REJ", "REJECTION — long upper wick, bearish close")); state = None
        elif l[i] <= z["hi"] and c[i] > z["hi"] and dn_w >= CFG["wick"] and c[i] > o[i]:
            ev.append((t, "SH", "SUPPORT HOLD — long lower wick, bullish close")); state = None
    return ev


def _structure(m15):
    p = _piv(m15.tail(60), 2)
    H = [x[0] for x in p if x[1] == "H"][-2:]
    L = [x[0] for x in p if x[1] == "L"][-2:]
    if len(H) == 2 and len(L) == 2:
        if H[1] > H[0] and L[1] > L[0]:
            return "UP", "HH + HL"
        if H[1] < H[0] and L[1] < L[0]:
            return "DOWN", "LH + LL"
    return "MIXED", "no clean HH-HL / LH-LL"


BULL = {"RH": ("Breakout + retest hold", True), "BO": ("Breakout — wait for retest", False), "SWL": ("Liquidity sweep below support", False),
        "SH": ("Support hold", False)}
BEAR = {"RF": ("Breakdown + retest fail", True), "BD": ("Breakdown — wait for retest", False), "SWH": ("Liquidity sweep above resistance", False),
        "REJ": ("Resistance rejection", False)}


def analyze(d5, with_bt=False):
    """→ levels for the chart + the current best setup (grade A / B / C) + scenarios. All prices are the UNDERLYING's."""
    try:
        Zr = zones(d5)
    except Exception:
        Zr = None
    if not Zr:
        return None
    m15, px, tol = Zr["m15"], Zr["px"], Zr["tol"]
    st, st_txt = _structure(m15)
    vavg = float(m15["volume"].tail(20).mean()) if "volume" in m15.columns else 0
    allz = sorted({z["mid"]: z for z in Zr["R"] + Zr["S"]}.values(), key=lambda z: z["mid"])
    lines, best = [], None
    for z in allz:
        ev = events(z, m15, tol)
        z["events"] = [{"t": t[11:], "ts": t, "code": k, "txt": x} for t, k, x in ev]
        z["state"] = z["events"][-1] if z["events"] else None
    for i, z in enumerate(Zr["R"][:CFG["n_side"]]):
        lines.append({**_pub(z), "kind": "R", "rank": i + 1, "label": f"{_ord(i + 1)} Rejection"})
    for i, z in enumerate(Zr["S"][:CFG["n_side"]]):
        lines.append({**_pub(z), "kind": "S", "rank": i + 1, "label": f"{_ord(i + 1)} Support"})
    dmid = (Zr["decide"] or {}).get("mid")
    same = [x for x in lines if dmid is not None and abs(x["mid"] - dmid) <= tol]
    if same:                                             # decide zone = an existing level → one line, two names (no overlapping labels)
        same[0]["label"] += " + Trend decide"
    elif Zr["decide"]:
        lines.append({"mid": Zr["decide"]["mid"], "lo": Zr["decide"]["mid"] - tol / 2, "hi": Zr["decide"]["mid"] + tol / 2, "kind": "D",
                      "label": "Trend decide zone", "rank": 0, "n": 0, "htf": True, "src": ["prev-day pivot"], "state": None})
    # current setup: the freshest event (last 4 closed 15-min bars) on any zone
    last_t = m15.index[-4].strftime("%Y-%m-%d %H:%M") if len(m15) >= 4 else ""
    cands = []
    for z in allz:
        s = z.get("state")
        if not s or s["ts"] < last_t:
            continue
        # price must still be AT the level (≤ 2 zone-widths / 0.6 ATR from it) — a setup that already ran away is a chase, not an entry
        if min(abs(px - z["lo"]), abs(px - z["hi"])) > max(2 * tol, 0.6 * Zr["atr15"]) and not (z["lo"] <= px <= z["hi"]):
            continue
        if s["code"] in BULL:
            cands.append(("CE",) + BULL[s["code"]] + (z, s))
        elif s["code"] in BEAR:
            cands.append(("PE",) + BEAR[s["code"]] + (z, s))
    for side, name, br, z, s in cands:
        sc = _score(side, name, br, z, s, Zr, st, m15, vavg)
        if sc and (best is None or sc["score"] > best["score"]):
            best = sc
    up = Zr["R"][0]["mid"] if Zr["R"] else None
    dn = Zr["S"][0]["mid"] if Zr["S"] else None
    dec = (Zr["decide"] or {}).get("mid")
    scen = {"bull": (f"15-min close ABOVE {up:,.2f} + retest hold → next {Zr['R'][1]['mid']:,.2f}" if up and len(Zr["R"]) > 1 else
                     f"15-min close above {up:,.2f} + retest hold" if up else "no resistance above in range"),
            "bear": (f"15-min close BELOW {dn:,.2f} → next {Zr['S'][1]['mid']:,.2f}" if dn and len(Zr["S"]) > 1 else
                     f"15-min close below {dn:,.2f}" if dn else "no support below in range"),
            "decide": (f"above {dec:,.2f} = buyers' side · below = sellers' side" if dec else None)}
    out = {"px": px, "tol": tol, "lines": lines, "setup": best, "structure": {"side": st, "txt": st_txt}, "scenario": scen,
           "vwap": Zr["vwap"], "vwap_real": Zr["vwap_real"], "time": m15.index[-1].strftime("%Y-%m-%d %H:%M"),
           "rule": "Line touch = entry இல்லை · line break = guaranteed move இல்லை · only A-grade (8+) is a trade"}
    if with_bt:
        out["bt"] = backtest(d5)
    return out


def _ord(n):
    return {1: "1st", 2: "2nd", 3: "3rd"}.get(n, f"{n}th")


def _pub(z):
    return {k: z[k] for k in ("mid", "lo", "hi", "n", "htf", "src")} | {"state": z.get("state")}


def _score(side, name, br, z, s, Zr, st, m15, vavg):
    px, tol = Zr["px"], Zr["tol"]
    bull = side == "CE"
    bar = m15.loc[pd.Timestamp(s["ts"])]
    pts, why = 0, []

    def add(ok, p, t):
        nonlocal pts
        if ok:
            pts += p
        why.append(("✅ " if ok else "✗ ") + t + (f" +{p}" if ok else ""))
    add(z["htf"], 2, "higher-timeframe level (1H / prev-day)")
    add(z["n"] >= 2, 2, f"repeated reaction ({z['n']} swings)")
    vol_ok = bool(vavg) and float(bar.get("volume", 0) or 0) >= CFG["vol_x"] * vavg
    add(vol_ok, 1, "volume ≥ 1.3× (index spot has no volume)" if not vavg else "volume ≥ 1.3× avg")
    add(px > Zr["vwap"] if bull else px < Zr["vwap"], 1, ("above" if bull else "below") + (" VWAP" if Zr["vwap_real"] else " VWAP≈ (avg price)"))
    add(st == ("UP" if bull else "DOWN"), 2, "market structure " + ("HH-HL" if bull else "LH-LL"))
    add(s["code"] in ("SWL", "SWH", "REJ", "SH"), 1, "liquidity sweep / rejection wick")
    add(br, 2, "breakout + retest + hold" if bull else "breakdown + retest + fail")
    # plan on the underlying: invalidation = other side of the zone (or the sweep wick) · targets = next levels
    # invalidation = the OTHER side of the zone (chart invalidation, not a random fixed SL); a sweep / rejection uses its wick
    sweep = s["code"] in ("SWL", "SWH", "REJ", "SH")
    if bull:
        sl = (min(float(bar["low"]), z["lo"]) if sweep else z["lo"]) - 0.2 * tol
        nxt = [x["mid"] for x in Zr["R"] if x["mid"] > px + 0.2 * tol]
    else:
        sl = (max(float(bar["high"]), z["hi"]) if sweep else z["hi"]) + 0.2 * tol
        nxt = [x["mid"] for x in Zr["S"] if x["mid"] < px - 0.2 * tol]
    risk = abs(px - sl)
    if risk <= 0 or (bull and sl >= px) or (not bull and sl <= px):
        return None
    sg = 1 if bull else -1
    t2 = nxt[0] if nxt else px + sg * 2 * risk
    t3 = nxt[1] if len(nxt) > 1 else t2 + sg * risk
    t1 = px + sg * max(abs(t2 - px) / 2, risk)          # T1 never closer than 1R (a T1 nearer than the SL is a losing game)
    rr = abs(t2 - px) / risk
    add(rr >= CFG["rr"], 1, f"risk-reward {rr:.1f} to T2")
    g = "A" if pts >= CFG["a"] else "B" if pts >= CFG["b"] else "C"
    if rr < 1:                                           # next level is closer than the stop → no room → skip
        g = "C"
        why.append("⛔ next level closer than the stop — no room, skip")
    return {"side": side, "name": name, "level": z["mid"], "event": s, "score": pts, "max": 12, "grade": g, "why": why,
            "entry": round(px, 2), "sl": round(sl, 2), "t1": round(t1, 2), "t2": round(t2, 2), "t3": round(t3, 2), "rr": round(rr, 2),
            "verdict": "A-GRADE — tradeable with confirmation" if g == "A" else "B — average, wait / small" if g == "B" else "C — skip"}


# ───────────────────────── walk-forward backtest (honest base rate) ─────────────────────────
def backtest(d5, step=1):
    """replay: at every closed 15-min bar (after ≥ 2 days of history) rebuild levels from data up to that bar ONLY, take the setup if
    graded A or B, then walk the next 5-min candles of the same day: T1 before SL = win, SL first = loss, neither by day end = open."""
    d5 = d5[~d5.index.duplicated()].sort_index()
    days = sorted(set(d5.index.date))
    if len(days) < 3:
        return {"n": 0}
    start = pd.Timestamp(days[2])
    m15i = [t for t in _rs(d5, "15min").index if t >= start]
    res, busy = [], None
    for k, t in enumerate(m15i[::step]):
        cut = t + pd.Timedelta(minutes=15)
        if busy is not None and cut <= busy:
            continue
        past = d5[d5.index < cut]
        a = analyze(past)
        s = (a or {}).get("setup")
        if not s or s["grade"] == "C" or s["event"]["ts"] != t.strftime("%Y-%m-%d %H:%M"):
            continue
        fut = d5[(d5.index >= cut) & (d5.index.date == t.date())]
        out, when = "OPEN", None
        for i, r in fut.iterrows():
            hit_sl = r["low"] <= s["sl"] if s["side"] == "CE" else r["high"] >= s["sl"]
            hit_t1 = r["high"] >= s["t1"] if s["side"] == "CE" else r["low"] <= s["t1"]
            if hit_sl:
                out, when = "SL", i
                break
            if hit_t1:
                out, when = "T1", i
                break
        busy = when if when is not None else (fut.index[-1] if len(fut) else cut)
        rk = abs(s["entry"] - s["sl"]) or 1
        r_ = abs(s["t1"] - s["entry"]) / rk if out == "T1" else -1.0 if out == "SL" else \
            ((float(fut["close"].iloc[-1]) - s["entry"]) * (1 if s["side"] == "CE" else -1) / rk if len(fut) else 0.0)
        res.append({"t": t.strftime("%Y-%m-%d %H:%M"), "grade": s["grade"], "side": s["side"], "name": s["name"], "out": out, "r": round(r_, 2)})
    by = {}
    for g in ("A", "B"):
        r = [x for x in res if x["grade"] == g]
        done = [x for x in r if x["out"] != "OPEN"]
        by[g] = {"n": len(r), "t1": sum(1 for x in done if x["out"] == "T1"), "sl": sum(1 for x in done if x["out"] == "SL"),
                 "win": round(sum(1 for x in done if x["out"] == "T1") / len(done) * 100) if done else None,
                 "exp_r": round(sum(x["r"] for x in r) / len(r), 2) if r else None}
    return {"n": len(res), "by": by, "days": len(days) - 2, "rows": res[-12:], "rows_all": res}
