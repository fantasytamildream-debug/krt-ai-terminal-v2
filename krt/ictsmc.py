"""🧠 v235 KRT AI MARKET INTELLIGENCE — ICT / Smart-Money execution engine (deterministic, read-only, no orders).

Works only on CONFIRMED candles (the caller passes closed 5-min bars; 15-min / 1-hour are resampled from them).
Live ticks are used only for the two "approaching" alerts. Nothing here looks at a future candle, and a step that was
confirmed on a closed candle keeps its timestamp (no repaint).

Pieces
  • liquidity pools   — BSL (swing highs, equal highs, PDH, PWH, session / opening-range high) and SSL (the lows).
                        external = at / beyond the 1-hour dealing-range extremes or a previous-day / week level; internal = inside.
                        swept = a later candle traded through it.
  • fair value gaps   — 3-candle imbalance (15-min and 5-min), with consequent encroachment (50 %), filled / retested flags.
  • order blocks      — last opposite candle before a displacement leg that broke the previous swing.
  • displacement      — body ≥ 1.2 × ATR and body ≥ 60 % of the range (or a 2-candle run ≥ 1.8 × ATR).
  • observation zones — buying zones (FVG / OB / SSL clusters in discount, below price) and selling zones (above price),
                        primary / secondary / deeper with exact prices; reaction zone = the one price is inside.
  • execution chain   — per side, on 5-min closed candles, 13 steps:
        1 HTF bias · 2 liquidity identified · 3 observation zone · 4 liquidity sweep · 5 reclaim / rejection · 6 displacement ·
        7 market structure shift (+ CISD) · 8 FVG formed · 9 FVG retest · 10 execution confirmation · 11 structural stop ·
        12 draw-on-liquidity targets · 13 invalidation
     entry = the FVG (zone lo–hi, price = its 50 % CE) · stop = beyond the swept extreme · targets = REAL liquidity pools only
     (no R-multiple filler: if there is no opposing liquidity there is no setup).
  • status            — WAITING · ZONE APPROACHING · IN ZONE · SWEPT · MSS · FVG READY · RETEST · ENTRY CONFIRMED ·
                        TARGET n HIT · MISSED (T1 reached before the entry — don't chase) · INVALIDATED · EXPIRED
"""
import numpy as np
import pandas as pd

CFG = {"k5": 2, "k15": 3, "k1h": 3, "eq_tol": 0.12, "disp_body": 1.2, "disp_ratio": 0.6, "disp_run": 1.8,
       "look5": 60, "sl_buf": 0.10, "approach_zone": 0.5, "approach_fvg": 0.35, "min_rr": 1.5, "max_targets": 4}

STEP_NAMES = ["Higher timeframe bias", "Liquidity identified", "Observation zone", "Liquidity sweep", "Reclaim / rejection",
              "Displacement", "Market structure shift", "Fair value gap formed", "FVG retest", "Execution confirmation",
              "Structural stop-loss", "Draw-on-liquidity targets", "Setup invalidation"]


def _atr(df, n=14):
    if df is None or len(df) < 2:
        return 0.0
    pc = df["close"].shift()
    tr = pd.concat([df["high"] - df["low"], (df["high"] - pc).abs(), (df["low"] - pc).abs()], axis=1).max(axis=1)
    return float(tr.tail(n).mean())


def _sw(df, k):
    H, L = df["high"].values, df["low"].values
    sh = [i for i in range(k, len(df) - k) if H[i] == H[i - k:i + k + 1].max()]
    sl = [i for i in range(k, len(df) - k) if L[i] == L[i - k:i + k + 1].min()]
    return sh, sl


def _t(df, i):
    return str(df.index[i])[:16]


def _r(x):
    return None if x is None else round(float(x), 2)


# ───────────────────────── liquidity ─────────────────────────
def liquidity(m15, h1, d5, levels, atr15):
    """→ pools list + dealing range. levels: dict of named prices (PDH, PDL, PWH, PWL, ORH, ORL, SH (session high), SL)."""
    pools = []
    rng = {"hi": None, "lo": None, "src": "—"}
    if h1 is not None and len(h1) > 2 * CFG["k1h"] + 2:
        sh, sl = _sw(h1, CFG["k1h"])
        if sh and sl:
            rng = {"hi": float(h1["high"].iloc[sh[-1]]), "lo": float(h1["low"].iloc[sl[-1]]), "src": "1H swings"}
    if rng["hi"] is None and len(m15):
        w = m15.tail(40)
        rng = {"hi": float(w["high"].max()), "lo": float(w["low"].min()), "src": "15M last 40 bars"}
    if rng["hi"] is not None and rng["hi"] < rng["lo"]:
        rng["hi"], rng["lo"] = rng["lo"], rng["hi"]
    tol = CFG["eq_tol"] * (atr15 or 1)

    def add(side, price, src, t, ext=None):
        if price is None or not np.isfinite(price):
            return
        kind = ext if ext is not None else ("external" if rng["hi"] is not None and ((side == "BSL" and price >= rng["hi"] - tol) or (side == "SSL" and price <= rng["lo"] + tol)) else "internal")
        pools.append({"side": side, "price": round(float(price), 2), "src": src, "t": t, "kind": kind})

    if len(m15) > 2 * CFG["k15"] + 2:
        sh, sl = _sw(m15, CFG["k15"])
        H, L = m15["high"].values, m15["low"].values
        for i in sh[-8:]:
            add("BSL", H[i], "15M swing high", _t(m15, i))
        for i in sl[-8:]:
            add("SSL", L[i], "15M swing low", _t(m15, i))
        hs, ls = sh[-8:], sl[-8:]
        for a in range(len(hs)):
            for b in range(a + 1, len(hs)):
                if abs(H[hs[a]] - H[hs[b]]) <= tol:
                    add("BSL", max(H[hs[a]], H[hs[b]]), "Equal highs (EQH)", _t(m15, hs[b]))
        for a in range(len(ls)):
            for b in range(a + 1, len(ls)):
                if abs(L[ls[a]] - L[ls[b]]) <= tol:
                    add("SSL", min(L[ls[a]], L[ls[b]]), "Equal lows (EQL)", _t(m15, ls[b]))
    if h1 is not None and len(h1) > 2 * CFG["k1h"] + 2:
        sh, sl = _sw(h1, CFG["k1h"])
        for i in sh[-4:]:
            add("BSL", float(h1["high"].iloc[i]), "1H swing high", _t(h1, i))
        for i in sl[-4:]:
            add("SSL", float(h1["low"].iloc[i]), "1H swing low", _t(h1, i))
    for name, side, ext in (("PDH", "BSL", "external"), ("PWH", "BSL", "external"), ("PDL", "SSL", "external"), ("PWL", "SSL", "external"),
                            ("ORH", "BSL", None), ("ORL", "SSL", None), ("SESH", "BSL", None), ("SESL", "SSL", None)):
        if levels.get(name):
            add(side, levels[name], {"PDH": "Previous day high", "PWH": "Previous week high", "PDL": "Previous day low", "PWL": "Previous week low",
                                     "ORH": "Opening range high", "ORL": "Opening range low", "SESH": "Session high", "SESL": "Session low"}[name], None, ext)
    # merge duplicates (same side within tol) — keep the more important source, and remember all sources
    pools.sort(key=lambda p: (p["side"], p["price"]))
    merged = []
    for p in pools:
        if merged and merged[-1]["side"] == p["side"] and abs(merged[-1]["price"] - p["price"]) <= tol:
            m = merged[-1]
            m["src"] = m["src"] if p["src"] in m["src"] else m["src"] + " + " + p["src"]
            if p["kind"] == "external":
                m["kind"] = "external"
            m["t"] = m["t"] or p["t"]
            continue
        merged.append(dict(p))
    # swept? — a 5-min candle after the pool formed traded through it (and when)
    for p in merged:
        x = d5 if p["t"] is None else d5[d5.index > pd.Timestamp(p["t"]) + pd.Timedelta(minutes=15)]
        if not len(x):
            p["swept"] = False
            continue
        hit = (x["high"] > p["price"]) if p["side"] == "BSL" else (x["low"] < p["price"])
        if p["t"] is None:                          # day-level pools: only today's session can sweep them
            day = d5.index[-1].normalize()
            hit = hit & (x.index.normalize() == day)
        p["swept"] = bool(hit.any())
        p["swept_t"] = str(x.index[int(np.argmax(hit.values))])[:16] if p["swept"] else None
    return merged, rng


# ───────────────────────── FVG / OB / displacement ─────────────────────────
def fvgs(df, tf, atr_):
    out = []
    if df is None or len(df) < 3:
        return out
    H, L, C = df["high"].values, df["low"].values, df["close"].values
    for j in range(2, len(df)):
        if L[j] > H[j - 2] and (L[j] - H[j - 2]) >= 0.05 * (atr_ or 0):
            lo, hi, d = H[j - 2], L[j], "UP"
        elif H[j] < L[j - 2] and (L[j - 2] - H[j]) >= 0.05 * (atr_ or 0):
            lo, hi, d = H[j], L[j - 2], "DOWN"
        else:
            continue
        after = df.iloc[j + 1:]
        if d == "UP":
            filled = bool((after["low"] <= lo).any())
            tested = bool((after["low"] <= hi).any())
        else:
            filled = bool((after["high"] >= hi).any())
            tested = bool((after["high"] >= lo).any())
        out.append({"dir": d, "lo": _r(lo), "hi": _r(hi), "ce": _r((lo + hi) / 2), "t": _t(df, j - 1), "i": j, "tf": tf,
                    "filled": filled, "retested": tested})
    return out


def is_disp(o, h, l, c, a):
    body, rng = abs(c - o), (h - l) or 1e-9
    return a > 0 and body >= CFG["disp_body"] * a and body / rng >= CFG["disp_ratio"]


def order_blocks(df, tf, a):
    """Last opposite candle before a displacement candle that closed beyond the previous 3-bar extreme."""
    out = []
    if df is None or len(df) < 6:
        return out
    O, H, L, C = (df[k].values for k in ("open", "high", "low", "close"))
    for j in range(4, len(df)):
        if not is_disp(O[j], H[j], L[j], C[j], a):
            continue
        up = C[j] > O[j]
        if up and C[j] <= H[j - 4:j].max():
            continue
        if not up and C[j] >= L[j - 4:j].min():
            continue
        k = next((i for i in range(j - 1, max(j - 6, 0), -1) if (C[i] < O[i]) == up), None)
        if k is None:
            continue
        after = df.iloc[j + 1:]
        mit = bool((after["low"] <= H[k]).any()) if up else bool((after["high"] >= L[k]).any())
        out.append({"dir": "UP" if up else "DOWN", "lo": _r(L[k]), "hi": _r(H[k]), "t": _t(df, k), "tf": tf, "mitigated": mit})
    return out


# ───────────────────────── observation zones ─────────────────────────
def obs_zones(c, f15, f1h, ob15, confl, rng, a15):
    """Buying zones below price, selling zones above → primary / secondary / deeper (exact prices) + reaction zone (price inside)."""
    cand = []
    for f in f15 + f1h:
        if not f["filled"]:
            cand.append({"lo": f["lo"], "hi": f["hi"], "dir": f["dir"], "src": f"{f['tf']} {'bullish' if f['dir'] == 'UP' else 'bearish'} FVG", "t": f["t"]})
    for o in ob15:
        if not o["mitigated"]:
            cand.append({"lo": o["lo"], "hi": o["hi"], "dir": o["dir"], "src": f"{o['tf']} {'bullish' if o['dir'] == 'UP' else 'bearish'} order block", "t": o["t"]})
    for z in confl or []:
        cand.append({"lo": z["lo"], "hi": z["hi"], "dir": "UP" if z["hi"] < c else "DOWN" if z["lo"] > c else "MID",
                     "src": "Confluence: " + ", ".join(z.get("reasons", [])[:3]), "t": None})
    eq = (rng["hi"] + rng["lo"]) / 2 if rng.get("hi") is not None else None
    lim = max(8 * (a15 or 0), c * 0.03)
    buy = sorted([z for z in cand if z["hi"] < c and c - z["hi"] <= lim and z["dir"] in ("UP", "MID")], key=lambda z: -z["hi"])
    sell = sorted([z for z in cand if z["lo"] > c and z["lo"] - c <= lim and z["dir"] in ("DOWN", "MID")], key=lambda z: z["lo"])

    def pick(L, up):
        out = []
        for z in sorted(L, key=lambda z: (-z["hi"] if up else z["lo"], z["hi"] - z["lo"])):
            ov = next((o for o in out if not (z["hi"] < o["lo"] or z["lo"] > o["hi"])), None)
            if ov is not None:                       # overlapping → same zone; remember the extra reason, keep the tighter prices
                if z["src"] not in ov["src"] and len(ov["src"]) < 120:
                    ov["src"] += " · " + z["src"]
                continue
            out.append(dict(z))
            if len(out) == 3:
                break
        for k, z in enumerate(out):
            z["rank"] = ["primary", "secondary", "deeper"][k]
            z["pd"] = None if eq is None else ("discount" if z["hi"] <= eq else "premium" if z["lo"] >= eq else "equilibrium")
            z["lo"], z["hi"] = _r(z["lo"]), _r(z["hi"])
        return out
    react = next((dict(z, rank="reaction") for z in cand if z["lo"] <= c <= z["hi"]), None)
    return {"buy": pick(buy, True), "sell": pick(sell, False), "react": react, "eq": _r(eq)}


# ───────────────────────── execution chain ─────────────────────────
def chain(side, d5, a5, a15, htf, pools, zone, last_px, ses_live, day):
    """Walk the 13 steps on today's CLOSED 5-min candles. Returns the setup dict (status, steps with times, entry / stop / targets)."""
    up = side == "BULL"
    S = [{"n": i + 1, "name": n, "status": "pend", "t": None, "value": ""} for i, n in enumerate(STEP_NAMES)]

    def ok(n, t=None, v="", st="ok"):
        S[n - 1].update(status=st, t=t, value=v)
    out = {"side": side, "steps": S, "status": "WAITING", "stage": 0, "entry": None, "entry_px": None, "sl": None, "targets": [], "rr": None,
           "id": None, "zone": zone, "why": "", "next": "", "invalid": ""}
    # 1 HTF
    al = (htf == "BULL") == up and htf != "SIDE"
    if htf == "SIDE":
        ok(1, v="Mixed (Daily / 4H / 1H) — grade B, 1 lot only", st="pend")
    elif al:
        ok(1, v=f"HTF {htf.lower()} — with this side")
    else:
        ok(1, v=f"HTF {htf.lower()} — against this side", st="fail")
    # 2 liquidity
    mine = [p for p in pools if p["side"] == ("SSL" if up else "BSL")]
    opp = [p for p in pools if p["side"] == ("BSL" if up else "SSL")]
    ok(2, v=f"{len(mine)} {'sell' if up else 'buy'}-side pools to sweep · {len(opp)} {'buy' if up else 'sell'}-side pools to target",
       st="ok" if mine and opp else "fail")
    # 3 observation zone
    if zone:
        ok(3, v=f"{zone['rank']} {'buying' if up else 'selling'} zone ₹{zone['lo']:,.2f}–₹{zone['hi']:,.2f} ({zone['src'][:60]})")
    else:
        ok(3, v="no zone within reach", st="pend")
    today = d5[d5.index.normalize() == pd.Timestamp(day).normalize()]
    if len(today) < 3:
        out.update(status="WAITING", why="இன்றைய 5-min candles போதாது", next="session ஆரம்பிக்கட்டும்")
        return out
    off = len(d5) - len(today)
    O, H, L, C = (d5[k].values for k in ("open", "high", "low", "close"))
    lo_i = max(off, len(d5) - CFG["look5"])
    # 4 sweep — latest 5-min candle that traded through an un-swept-before pool and closed back (or reclaimed within 2 bars)
    sw = None
    for i in range(len(d5) - 1, lo_i - 1, -1):
        for p in sorted(mine, key=lambda p: -p["price"] if up else p["price"]):
            lv = p["price"]
            if p["t"] is not None and pd.Timestamp(p["t"]) >= d5.index[i] - pd.Timedelta(minutes=15):
                continue
            pierced = L[i] < lv if up else H[i] > lv
            if not pierced:
                continue
            prev_ok = (L[max(off, i - 6):i] >= lv).all() if up else (H[max(off, i - 6):i] <= lv).all()
            if not prev_ok:
                continue
            rec = next((j for j in range(i, min(i + 3, len(d5))) if (C[j] > lv if up else C[j] < lv)), None)
            if zone and not ((L[i] <= zone["hi"] + CFG["approach_zone"] * a15) if up else (H[i] >= zone["lo"] - CFG["approach_zone"] * a15)) and p["kind"] != "external":
                continue
            sw = {"i": i, "level": lv, "src": p["src"], "kind": p["kind"], "rec": rec}
            break
        if sw:
            break
    if zone:
        near = (last_px <= zone["hi"] + CFG["approach_zone"] * a15) if up else (last_px >= zone["lo"] - CFG["approach_zone"] * a15)
        inside = zone["lo"] <= last_px <= zone["hi"]
        out["status"] = "IN ZONE" if inside else "ZONE APPROACHING" if near else "WAITING"
    if not sw:
        out.update(why="liquidity sweep இன்னும் வரல", next=f"{'sell' if up else 'buy'}-side liquidity sweep + close back {'above' if up else 'below'}")
        return out
    i = sw["i"]
    out["id"] = f"{side}|{_t(d5, i)}"
    ok(4, _t(d5, i), f"{sw['src']} ₹{sw['level']:,.2f} swept ({sw['kind']}) · {'low' if up else 'high'} ₹{(L[i] if up else H[i]):,.2f}")
    out.update(stage=4, status="SWEPT")
    if sw["rec"] is None:
        out.update(why="sweep ஆச்சு — close back இன்னும் வரல", next=f"5-min close {'above' if up else 'below'} ₹{sw['level']:,.2f}")
        return out
    ok(5, _t(d5, sw["rec"]), f"5-min close {'above' if up else 'below'} ₹{sw['level']:,.2f} (reclaim)")
    ext_i = i + int(np.argmin(L[i:sw["rec"] + 1]) if up else np.argmax(H[i:sw["rec"] + 1]))
    # 6 displacement + 7 MSS
    pre = list(range(max(off, i - 12), i))
    sh, sl_ = _sw(d5.iloc[max(0, i - 14):i + 1], CFG["k5"])
    base = max(0, i - 14)
    refs = [base + k for k in (sh if up else sl_)]
    ref = (float(H[refs[-1]]) if refs else (float(H[pre].max()) if pre else None)) if up else \
          (float(L[refs[-1]]) if refs else (float(L[pre].min()) if pre else None))
    disp_i = mss_i = None
    for j in range(i, len(d5)):
        ext_i = ext_i if (L[ext_i] <= L[j] if up else H[ext_i] >= H[j]) or j > (mss_i if mss_i is not None else 10 ** 9) else j
        if disp_i is None and ((C[j] > O[j]) == up) and (is_disp(O[j], H[j], L[j], C[j], a5) or
                                                         (j > i and (C[j - 1] > O[j - 1]) == up and abs(C[j] - O[j - 1]) >= CFG["disp_run"] * a5)):
            disp_i = j
        if ref is not None and mss_i is None and ((C[j] > ref) if up else (C[j] < ref)):
            mss_i = j
        if disp_i is not None and mss_i is not None:
            break
    # CISD: close beyond the open of the last opposite-delivery run before the sweep extreme
    k = ext_i
    while k - 1 >= off and ((C[k - 1] < O[k - 1]) if up else (C[k - 1] > O[k - 1])):
        k -= 1
    cisd_lv = float(O[k]) if k < ext_i or ((C[ext_i] < O[ext_i]) == up) else None
    cisd_i = next((j for j in range(ext_i + 1, len(d5)) if cisd_lv is not None and ((C[j] > cisd_lv) if up else (C[j] < cisd_lv))), None)
    stop = float(L[ext_i] - CFG["sl_buf"] * a5) if up else float(H[ext_i] + CFG["sl_buf"] * a5)
    out["sl"] = _r(stop)
    out["sweep"] = {"level": sw["level"], "t": _t(d5, i), "extreme": _r(L[ext_i] if up else H[ext_i]), "src": sw["src"]}
    if disp_i is None:
        out.update(stage=5, status="SWEPT", why="sweep + reclaim ஆச்சு — displacement இன்னும் வரல",
                   next=f"strong {'green' if up else 'red'} 5-min candle (body ≥ {CFG['disp_body']} ATR)")
        _invalid(out, d5, ext_i, up, stop, ok)
        return out
    ok(6, _t(d5, disp_i), f"{'bullish' if up else 'bearish'} displacement · body {abs(C[disp_i] - O[disp_i]):,.2f} (ATR5 {a5:,.2f})")
    if mss_i is None:
        out.update(stage=6, status="SWEPT", why="displacement ஆச்சு — MSS இன்னும் வரல",
                   next=f"5-min close {'above' if up else 'below'} ₹{ref:,.2f}" if ref is not None else "structure break")
        _invalid(out, d5, ext_i, up, stop, ok)
        return out
    ok(7, _t(d5, mss_i), f"MSS: close {'above' if up else 'below'} ₹{ref:,.2f}" + (f" · CISD ₹{cisd_lv:,.2f} at {_t(d5, cisd_i)[11:]}" if cisd_i is not None else ""))
    out["mss"] = {"t": _t(d5, mss_i), "ref": _r(ref), "cisd": _r(cisd_lv) if cisd_i is not None else None}
    out.update(stage=7, status="MSS")
    # 8 FVG in the displacement leg (sweep → MSS + 2)
    leg = [f for f in fvgs(d5.iloc[max(0, i - 2):min(len(d5), mss_i + 3)], "5M", a5) if f["dir"] == ("UP" if up else "DOWN")]
    if not leg:
        out.update(why="MSS ஆச்சு — displacement leg-ல FVG இல்லை", next="FVG இல்லாத MSS-ல entry இல்லை — அடுத்த setup")
        _invalid(out, d5, ext_i, up, stop, ok)
        return out
    f = max(leg, key=lambda f: f["hi"] - f["lo"])
    fi = max(0, i - 2) + f["i"]
    ok(8, _t(d5, fi - 1), f"FVG ₹{f['lo']:,.2f}–₹{f['hi']:,.2f} · CE ₹{f['ce']:,.2f}")
    out["fvg"] = {"lo": f["lo"], "hi": f["hi"], "ce": f["ce"], "t": _t(d5, fi - 1)}
    out.update(stage=8, status="FVG READY", entry=[f["lo"], f["hi"]], entry_px=f["ce"])
    # 11 stop · 12 targets
    ok(11, out["sweep"]["t"], f"₹{stop:,.2f} — beyond the swept {'low' if up else 'high'} ₹{out['sweep']['extreme']:,.2f}")
    mss_t = _t(d5, mss_i)
    live_opp = [p for p in opp if not p.get("swept") or (p.get("swept_t") or "") >= mss_t]      # liquidity still resting at MSS time
    T = sorted({p["price"] for p in live_opp if (p["price"] > f["ce"] if up else p["price"] < f["ce"])}, reverse=not up)
    risk = abs(f["ce"] - stop)
    T2 = []
    for t in T:
        if abs(t - f["ce"]) >= 0.5 * risk and (not T2 or abs(t - T2[-1]) >= 0.25 * risk):
            T2.append(t)
    T = T2[:CFG["max_targets"]]
    if not T:
        ok(12, v="opposing liquidity இல்லை — target கணக்கு போட முடியாது", st="fail")
        out.update(status="NO TARGET", why="draw on liquidity இல்லை → setup இல்லை", next="புது liquidity உருவாகணும்")
        _invalid(out, d5, ext_i, up, stop, ok)
        return out
    src = {p["price"]: p for p in opp}
    out["targets"] = [_r(t) for t in T]
    out["target_src"] = [f"{src[t]['src']} ({src[t]['kind']})" if t in src else "" for t in T]
    out["rr"] = round(abs(T[0] - f["ce"]) / max(risk, 1e-9), 2)
    out["rr_dol"] = round(abs(T[-1] - f["ce"]) / max(risk, 1e-9), 2)          # to the final draw on liquidity
    ok(12, v=" · ".join(f"T{n + 1} ₹{t:,.2f}" for n, t in enumerate(T)) + f" · R:R T1 {out['rr']} · DOL {out['rr_dol']}",
       st="ok" if out["rr_dol"] >= CFG["min_rr"] else "fail")
    # 9 retest · 10 confirmation  (only candles AFTER the FVG finished forming)
    ret_i = conf_i = None
    for j in range(fi + 1, len(d5)):
        if (L[j] <= f["hi"]) if up else (H[j] >= f["lo"]):
            ret_i = j if ret_i is None else ret_i
            if ((C[j] > O[j]) if up else (C[j] < O[j])) and ((C[j] >= f["ce"]) if up else (C[j] <= f["ce"])):
                conf_i = j
                break
        if ret_i is not None and conf_i is None and ((C[j] > O[j]) if up else (C[j] < O[j])) and ((L[j] <= f["hi"]) if up else (H[j] >= f["lo"])):
            conf_i = j
            break
    # MISSED: T1 traded before any retest
    hit_T1_pre = next((j for j in range(fi + 1, (ret_i if ret_i is not None else len(d5))) if ((H[j] >= T[0]) if up else (L[j] <= T[0]))), None)
    if hit_T1_pre is not None:
        out.update(status="MISSED", why=f"FVG retest வராமலே T1 ₹{T[0]:,.2f} தொட்டுடுச்சு ({_t(d5, hit_T1_pre)[11:]}) — துரத்த வேண்டாம்",
                   next="புது sweep / FVG-க்கு காத்திருங்க")
        ok(9, v="retest வரல — price ஓடிடுச்சு", st="fail")
        _invalid(out, d5, ext_i, up, stop, ok)
        return out
    if ret_i is None:
        out.update(why="FVG ready — retest-க்கு காத்திருக்கு", next=f"price ₹{f['lo']:,.2f}–₹{f['hi']:,.2f}-க்கு திரும்ப வரணும் (CE ₹{f['ce']:,.2f})")
        _invalid(out, d5, ext_i, up, stop, ok)
        return out
    ok(9, _t(d5, ret_i), f"price FVG-க்குள்ள வந்தது ({'low' if up else 'high'} ₹{(L[ret_i] if up else H[ret_i]):,.2f})")
    out.update(stage=9, status="RETEST")
    if conf_i is None:
        out.update(why="FVG retest ஆச்சு — confirmation candle வரல", next=f"FVG-ல இருந்து {'green' if up else 'red'} 5-min close")
        _invalid(out, d5, ext_i, up, stop, ok)
        return out
    ok(10, _t(d5, conf_i), f"{'green' if up else 'red'} 5-min close ₹{C[conf_i]:,.2f} from the FVG")
    out.update(stage=10, status="ENTRY CONFIRMED", confirm_t=_t(d5, conf_i), why=f"sweep → MSS → FVG retest → confirmation ({_t(d5, conf_i)[11:]})",
               next="entry FVG-க்குள்ள மட்டும் · stop கட்டாயம் · T1-ல பாதி book")
    # outcome after confirmation
    for j in range(conf_i + 1, len(d5)):
        if (C[j] < stop) if up else (C[j] > stop):
            out.update(status="INVALIDATED", outcome="SL", outcome_t=_t(d5, j), why=f"entry-க்கு அப்புறம் 5-min close stop ₹{stop:,.2f}-ஐ தாண்டிடுச்சு")
            ok(13, _t(d5, j), "stop hit — setup failed", st="fail")
            return out
        hit = [n for n, t in enumerate(T) if ((H[j] >= t) if up else (L[j] <= t))]
        if hit:
            n = max(hit)
            if n + 1 > int(out.get("hit") or 0):
                ht = out.setdefault("hit_t", [])
                ht += [_t(d5, j)] * (n + 1 - len(ht))
                out.update(hit=n + 1, status=f"TARGET {n + 1} HIT", outcome=f"T{n + 1}", outcome_t=_t(d5, j))
    if out.get("hit"):
        out["why"] = f"T{out['hit']} ₹{T[out['hit'] - 1]:,.2f} தொட்டுடுச்சு — SL entry-க்கு (cost) நகர்த்துங்க"
        out["next"] = "மீதியை அடுத்த target / trail" if out["hit"] < len(T) else "எல்லா target-உம் முடிஞ்சது"
    ok(13, v=f"5-min close {'below' if up else 'above'} ₹{stop:,.2f} = invalid", st="pend")
    out["invalid"] = f"5-min close {'below' if up else 'above'} ₹{stop:,.2f}"
    return out


def _invalid(out, d5, ext_i, up, stop, ok):
    C = d5["close"].values
    out["invalid"] = f"5-min close {'below' if up else 'above'} ₹{stop:,.2f}"
    for j in range(ext_i + 1, len(d5)):
        if (C[j] < stop) if up else (C[j] > stop):
            out.update(status="INVALIDATED", why=f"5-min close stop ₹{stop:,.2f}-ஐ தாண்டிடுச்சு ({_t(d5, j)[11:]})", next="setup cancel — புது sweep-க்கு காத்திருங்க",
                       outcome=out.get("outcome") or "CANCELLED", outcome_t=_t(d5, j))
            ok(13, _t(d5, j), "invalidated before entry" if out["stage"] < 10 else "stop hit", st="fail")
            return
    ok(13, v=out["invalid"], st="pend")


# ───────────────────────── main ─────────────────────────
def engine(d5, m15, h1, dd, htf, ltf, ses, confl, last_px=None, live=False):
    """d5 = CLOSED 5-min candles (index naive IST). Returns everything the dashboard / alerts / chart need."""
    if d5 is None or len(d5) < 30:
        return {"ok": False, "why": "5-min candles குறைவு"}
    c = float(d5["close"].iloc[-1])
    px = float(last_px or c)
    a5, a15 = _atr(d5), _atr(m15) or _atr(d5) * 2
    day = d5.index[-1].normalize()
    lv = {}
    if dd is not None and len(dd) > 6:
        prev = dd[dd.index.normalize() < day]
        if len(prev):
            lv["PDH"], lv["PDL"] = float(prev["high"].iloc[-1]), float(prev["low"].iloc[-1])
            wk = prev[prev.index < day - pd.Timedelta(days=day.weekday())].tail(5)
            if len(wk):
                lv["PWH"], lv["PWL"] = float(wk["high"].max()), float(wk["low"].min())
    if ses.get("or_high"):
        lv["ORH"], lv["ORL"] = ses["or_high"], ses["or_low"]
    today = d5[d5.index.normalize() == day]
    if len(today) > 6:
        lv["SESH"], lv["SESL"] = float(today["high"].iloc[:-3].max()), float(today["low"].iloc[:-3].min())
    pools, rng = liquidity(m15, h1, d5, lv, a15)
    f15 = fvgs(m15.tail(120), "15M", a15)
    f1h = fvgs(h1.tail(80), "1H", _atr(h1)) if h1 is not None else []
    f5 = fvgs(d5.tail(90), "5M", a5)
    ob15 = order_blocks(m15.tail(120), "15M", a15)
    Z = obs_zones(c, f15, f1h, ob15, confl, rng, a15)
    S = {}
    for side in ("BULL", "BEAR"):
        zl = Z["buy"] if side == "BULL" else Z["sell"]
        zone = zl[0] if zl else (Z["react"] if Z["react"] else None)
        S[side] = chain(side, d5, a5, a15, htf, pools, zone, px, live, day)
    # draw on liquidity (nearest un-swept external pool in each direction)
    up_ext = sorted([p for p in pools if p["side"] == "BSL" and not p.get("swept") and p["price"] > c], key=lambda p: (p["kind"] != "external", p["price"]))
    dn_ext = sorted([p for p in pools if p["side"] == "SSL" and not p.get("swept") and p["price"] < c], key=lambda p: (p["kind"] != "external", -p["price"]))
    dol = {"BULL": up_ext[0] if up_ext else None, "BEAR": dn_ext[0] if dn_ext else None}
    if htf == "BULL" and dol["BULL"]:
        dol["main"] = dict(dol["BULL"], dir="UP")
    elif htf == "BEAR" and dol["BEAR"]:
        dol["main"] = dict(dol["BEAR"], dir="DOWN")
    else:
        near = [x for x in (dol["BULL"], dol["BEAR"]) if x]
        dol["main"] = dict(min(near, key=lambda p: abs(p["price"] - c)), dir="UP" if near and min(near, key=lambda p: abs(p["price"] - c))["side"] == "BSL" else "DOWN") if near else None
    # conditional projections (hypothetical — drawn to the right of NOW only)
    proj = {}
    for side in ("BULL", "BEAR"):
        s = S[side]
        up = side == "BULL"
        pts = [px]
        if s.get("entry") and s["status"] not in ("INVALIDATED", "MISSED", "NO TARGET") and not str(s["status"]).startswith("TARGET"):
            if (px > s["entry"][1]) if up else (px < s["entry"][0]):
                pts.append(s["entry_px"])
            pts += s["targets"][:3]
        else:
            z = (Z["buy"][0] if up and Z["buy"] else Z["sell"][0] if (not up and Z["sell"]) else None)
            if z:
                pts.append(z["hi"] if up else z["lo"])
            d = dol["BULL"] if up else dol["BEAR"]
            if d:
                pts.append(d["price"])
        proj[side] = [_r(p) for p in pts]
    # timeline of today's 5-min events (confirmed candles)
    ev = []
    for side in ("BULL", "BEAR"):
        for st in S[side]["steps"]:
            if st["t"] and st["status"] in ("ok", "fail") and str(st["t"])[:10] == str(day)[:10]:
                ev.append({"t": st["t"], "side": side, "step": st["name"], "text": st["value"]})
    ev.sort(key=lambda e: e["t"])
    return {"ok": True, "atr5": _r(a5), "atr15": _r(a15), "range": {k: (_r(v) if k != "src" else v) for k, v in rng.items()}, "pools": pools,
            "fvg": [f for f in f15 + f1h + f5 if not f["filled"]][-24:], "ob": [o for o in ob15 if not o["mitigated"]][-8:],
            "zones": Z, "setups": S, "dol": dol, "proj": proj, "events": ev[-30:], "price": _r(c), "levels": {k: _r(v) for k, v in lv.items()}}


def to_scenario(s, a15):
    """Old-style scenario dict (zone / entry / sl / targets / status / why / confirm) so the live call card, the option plan,
    Telegram text and the checklist keep working — but every number now comes from the ICT chain."""
    up = s["side"] == "BULL"
    st = s["status"]
    m = {"ENTRY CONFIRMED": "CONFIRMED", "INVALIDATED": "INVALIDATED", "MISSED": "MISSED", "NO TARGET": "NO TRADE",
         "IN ZONE": "ZONE TOUCHED", "ZONE APPROACHING": "PRICE APPROACHING", "SWEPT": "CONFIRMATION PENDING", "MSS": "CONFIRMATION PENDING",
         "FVG READY": "CONFIRMATION PENDING", "RETEST": "CONFIRMATION PENDING", "WAITING": "WAITING"}
    status = "TARGET HIT" if st.startswith("TARGET") else m.get(st, "WAITING")
    if not s.get("entry") or not s.get("targets"):
        z = s.get("zone")
        return {"side": s["side"], "status": "NO TRADE" if status not in ("INVALIDATED", "MISSED") else status, "zone": None,
                "why": s.get("why") or "ICT chain FVG / target வரை வரல", "ict": s, "next": s.get("next"),
                "watch_zone": [z["lo"], z["hi"]] if z else None}
    lo, hi = s["entry"]
    return {"side": s["side"], "zone": {"lo": lo, "hi": hi, "mid": s["entry_px"], "reasons": ["5M FVG after sweep + MSS"]},
            "activation": hi if up else lo, "entry": [lo, hi], "sl": s["sl"], "targets": s["targets"], "rr": s["rr"], "status": status,
            "why": s["why"], "confirm": s["next"], "invalid": s["invalid"], "ok": (s.get("rr_dol") or s["rr"] or 0) >= CFG["min_rr"], "rr_dol": s.get("rr_dol"), "ict": s}


# ───────────────────────── alert engine + setup memory ─────────────────────────
ALERT_TYPES = ["Observation Zone Approaching", "Liquidity Sweep Detected", "Market Structure Shift Confirmed", "FVG Formed",
               "FVG Retest Approaching", "Entry Confirmation", "Target Reached", "Setup Invalidated"]


def alerts_for(sym, ict, live_px, live_ok, stamp):
    """Alert candidates (deduped later by key). Structural alerts carry the CONFIRMED candle time; 'approaching' alerts use live ticks."""
    out = []
    if not ict or not ict.get("ok"):
        return out
    a15, a5 = ict.get("atr15") or 0, ict.get("atr5") or 0
    for side, s in ict["setups"].items():
        up = side == "BULL"
        lab = "CE" if up else "PE"
        z = s.get("zone")
        if z and live_ok and live_px and s["stage"] < 4 and s["status"] not in ("INVALIDATED",):
            near = (live_px <= z["hi"] + CFG["approach_zone"] * a15 and live_px >= z["lo"]) if up else (live_px >= z["lo"] - CFG["approach_zone"] * a15 and live_px <= z["hi"])
            if near:
                out.append({"key": f"{sym}|{side}|ZONE|{z['lo']}|{str(stamp)[:10]}", "type": ALERT_TYPES[0], "side": side, "t": stamp,
                            "text": f"{sym} {'buying' if up else 'selling'} zone ₹{z['lo']:,.2f}–₹{z['hi']:,.2f} அருகில் (₹{live_px:,.2f}) — sweep-க்கு காத்திருங்க, இன்னும் entry இல்லை"})
        sid = s.get("id")
        if not sid:
            continue
        st = {x["n"]: x for x in s["steps"]}
        if st[4]["status"] == "ok":
            out.append({"key": f"{sym}|{sid}|SWEEP", "type": ALERT_TYPES[1], "side": side, "t": st[4]["t"],
                        "text": f"{sym}: {st[4]['value']} → {lab} side watch · MSS வேணும்"})
        if st[7]["status"] == "ok":
            out.append({"key": f"{sym}|{sid}|MSS", "type": ALERT_TYPES[2], "side": side, "t": st[7]["t"], "text": f"{sym}: {st[7]['value']} → FVG பாருங்க"})
        if st[8]["status"] == "ok":
            out.append({"key": f"{sym}|{sid}|FVG", "type": ALERT_TYPES[3], "side": side, "t": st[8]["t"],
                        "text": f"{sym}: {lab} {st[8]['value']} · retest-க்கு காத்திருங்க · SL ₹{s['sl']:,.2f}" + (f" · T1 ₹{s['targets'][0]:,.2f}" if s.get("targets") else "")})
            f = s.get("fvg") or {}
            if live_ok and live_px and st[9]["status"] != "ok" and s["status"] == "FVG READY" and f:
                gap = (live_px - f["hi"]) if up else (f["lo"] - live_px)
                if 0 <= gap <= CFG["approach_fvg"] * max(a5, 1e-9):
                    out.append({"key": f"{sym}|{sid}|RETEST_NEAR", "type": ALERT_TYPES[4], "side": side, "t": stamp,
                                "text": f"{sym}: price ₹{live_px:,.2f} FVG ₹{f['lo']:,.2f}–₹{f['hi']:,.2f}-ஐ நெருங்குது — confirmation candle-க்கு ready"})
        if st[10]["status"] == "ok":
            out.append({"key": f"{sym}|{sid}|ENTRY", "type": ALERT_TYPES[5], "side": side, "t": st[10]["t"],
                        "text": f"{sym} {lab} ENTRY CONFIRMED · entry ₹{s['entry'][0]:,.2f}–₹{s['entry'][1]:,.2f} · SL ₹{s['sl']:,.2f} · " +
                                " · ".join(f"T{n + 1} ₹{t:,.2f}" for n, t in enumerate(s["targets"]))})
        if s.get("hit"):
            for n in range(1, s["hit"] + 1):
                out.append({"key": f"{sym}|{sid}|T{n}", "type": ALERT_TYPES[6], "side": side, "t": (s.get("hit_t") or [None] * n)[n - 1] or s.get("outcome_t"),
                            "text": f"{sym} {lab}: T{n} ₹{s['targets'][n - 1]:,.2f} reached ✅" + (" — SL-ஐ entry-க்கு நகர்த்துங்க" if n == 1 else "")})
        if s["status"] == "INVALIDATED":
            out.append({"key": f"{sym}|{sid}|INVALID", "type": ALERT_TYPES[7], "side": side, "t": s.get("outcome_t"),
                        "text": f"{sym} {lab} setup cancel ❌ — {s['why']}"})
    return out


class Memory:
    """Timestamped alert history + setup memory (successes and failures recorded equally). JSON on disk, last 600 alerts / 300 setups."""

    def __init__(self, path):
        self.path = path
        self.d = {"alerts": [], "setups": {}}
        try:
            import json
            with open(path, encoding="utf-8") as f:
                x = json.load(f)
            if isinstance(x, dict):
                self.d.update(x)
        except Exception:
            pass

    def save(self):
        import json
        import os
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.d, f, ensure_ascii=False)
            os.replace(tmp, self.path)
        except Exception:
            pass

    def ingest(self, sym, ict, alerts, now_s):
        """Add NEW alerts (dedupe by key) and update setup memory. Returns the list of new alerts."""
        seen = {a["key"] for a in self.d["alerts"]}
        new = []
        for a in alerts:
            if a["key"] in seen:
                continue
            seen.add(a["key"])
            a = dict(a, sym=sym, at=now_s)
            self.d["alerts"].append(a)
            new.append(a)
        self.d["alerts"] = self.d["alerts"][-600:]
        for side, s in ((ict or {}).get("setups") or {}).items():
            if not s.get("id"):
                continue
            k = f"{sym}|{s['id']}"
            m = self.d["setups"].get(k) or {"sym": sym, "side": side, "id": s["id"], "created": now_s, "history": []}
            if not m["history"] or m["history"][-1][1] != s["status"]:
                m["history"].append([now_s, s["status"]])
            m.update(status=s["status"], stage=s["stage"], entry=s.get("entry"), entry_px=s.get("entry_px"), sl=s.get("sl"), targets=s.get("targets"),
                     rr=s.get("rr"), sweep=s.get("sweep"), confirm_t=s.get("confirm_t"), outcome=s.get("outcome"), outcome_t=s.get("outcome_t"), updated=now_s)
            if s.get("entry_px") and s.get("confirm_t") and s.get("outcome"):
                up = side == "BULL"
                if s["outcome"] == "SL":
                    m["paper_pts"] = round((s["sl"] - s["entry_px"]) * (1 if up else -1), 2)
                elif str(s["outcome"]).startswith("T"):
                    n = int(str(s["outcome"])[1:])
                    m["paper_pts"] = round((s["targets"][n - 1] - s["entry_px"]) * (1 if up else -1), 2)
            self.d["setups"][k] = m
        if len(self.d["setups"]) > 300:
            for k in sorted(self.d["setups"], key=lambda k: self.d["setups"][k].get("updated") or "")[:len(self.d["setups"]) - 300]:
                self.d["setups"].pop(k, None)
        if new:
            self.save()
        return new

    def stats(self, sym=None):
        S = [s for s in self.d["setups"].values() if sym is None or s["sym"] == sym]
        ent = [s for s in S if s.get("confirm_t")]
        win = [s for s in ent if str(s.get("outcome") or "").startswith("T")]
        loss = [s for s in ent if s.get("outcome") == "SL"]
        return {"setups": len(S), "entries": len(ent), "wins": len(win), "losses": len(loss), "open": len(ent) - len(win) - len(loss),
                "missed": sum(1 for s in S if s.get("status") == "MISSED"), "cancelled": sum(1 for s in S if s.get("outcome") == "CANCELLED"),
                "paper_pts": round(sum(s.get("paper_pts") or 0 for s in ent), 2)}

    def recent(self, sym=None, n=40):
        A = [a for a in self.d["alerts"] if sym is None or a.get("sym") == sym]
        return A[-n:][::-1]

    def history(self, sym=None, n=60):
        S = [s for s in self.d["setups"].values() if sym is None or s["sym"] == sym]
        return sorted(S, key=lambda s: s.get("updated") or "", reverse=True)[:n]


def answer(q, R):
    """Conversational assistant — answers ONLY from the computed analysis (no invented numbers). Tamil + English keywords."""
    q = (q or "").lower()
    ict = R.get("ict") or {}
    S = ict.get("setups") or {}
    h = R.get("header") or {}
    sym = h.get("symbol", "")
    px = (R.get("live") or {}).get("price") or h.get("price")
    lines = []

    def setup_line(side):
        s = S.get(side) or {}
        lab = "CE (bullish)" if side == "BULL" else "PE (bearish)"
        done = [x for x in s.get("steps", []) if x["status"] == "ok" and x.get("t")]
        nxt = s.get("next") or "—"
        t = f"{lab}: {s.get('status', '—')} — {s.get('why', '')}"
        if done:
            t += f" · கடைசியா நடந்தது: {done[-1]['name']} ({(done[-1]['t'] or '')[11:]})"
        t += f" · அடுத்து வேண்டியது: {nxt}"
        if s.get("entry"):
            t += f" · entry ₹{s['entry'][0]:,.2f}–₹{s['entry'][1]:,.2f}, SL ₹{s['sl']:,.2f}, " + ", ".join(f"T{n + 1} ₹{x:,.2f}" for n, x in enumerate(s.get("targets") or []))
        return t
    asks_happened = any(w in q for w in ("happened", "நடந்த", "என்ன ஆச்சு", "what happen", "இதுவரை"))
    asks_now = any(w in q for w in ("now", "இப்போ", "current", "இப்ப"))
    asks_next = any(w in q for w in ("next", "அடுத்து", "என்ன நடக்க", "what could", "projection"))
    asks_confirm = any(w in q for w in ("confirm", "உறுதி", "entry", "எப்போ", "when", "எடுக்க"))
    asks_sl = any(w in q for w in ("sl", "stop", "invalid"))
    asks_tgt = any(w in q for w in ("target", "டார்கெட்", "liquidity", "dol"))
    asks_strike = any(w in q for w in ("strike", "ce", "pe", "option", "எந்த"))
    if asks_happened or not any((asks_now, asks_next, asks_confirm, asks_sl, asks_tgt, asks_strike)):
        ev = ict.get("events") or []
        lines.append("📜 இதுவரை (confirmed 5-min candles): " + (" → ".join(f"{e['t'][11:]} {e['side']} {e['step']}" for e in ev[-6:]) or "இன்னைக்கு sweep / MSS எதுவும் இல்லை"))
    if asks_now or not lines or asks_happened:
        z = ict.get("zones") or {}
        rz = z.get("react")
        lines.append(f"📍 இப்போ: {sym} ₹{px:,.2f} · HTF {h.get('htf')} · " + (f"price reaction zone ₹{rz['lo']:,.2f}–₹{rz['hi']:,.2f}-க்குள்ள" if rz else "எந்த zone-க்குள்ளயும் இல்லை") +
                     f" · dealing range ₹{(ict.get('range') or {}).get('lo') or 0:,.2f}–₹{(ict.get('range') or {}).get('hi') or 0:,.2f}")
    if asks_next or asks_tgt:
        d = (ict.get("dol") or {}).get("main")
        lines.append("🎯 Draw on liquidity: " + (f"{d['src']} ₹{d['price']:,.2f} ({d['kind']}, {'மேல' if d['dir'] == 'UP' else 'கீழ'})" if d else "தெளிவான liquidity target இல்லை"))
        P = ict.get("proj") or {}
        lines.append("🔮 Conditional (hypothetical): CE path " + " → ".join(f"₹{p:,.2f}" for p in P.get("BULL", [])) +
                     " | PE path " + " → ".join(f"₹{p:,.2f}" for p in P.get("BEAR", [])) + " — confirmation இல்லாம இது நடக்கும்னு சொல்லல")
    if asks_confirm or asks_next or asks_now or asks_strike:
        lines += ["✅ " + setup_line("BULL"), "✅ " + setup_line("BEAR")]
    if asks_sl:
        for side in ("BULL", "BEAR"):
            s = S.get(side) or {}
            if s.get("sl"):
                lines.append(f"🛑 {side}: structural stop ₹{s['sl']:,.2f} (swept {'low' if side == 'BULL' else 'high'} {((s.get('sweep') or {}).get('extreme') or 0):,.2f}) · {s.get('invalid')}")
    if asks_strike:
        for c in R.get("calls") or []:
            o = c.get("option") or {}
            if o.get("text"):
                lines.append(f"🎟 {c['side']}: {o['text']} ({o.get('money')}, {o.get('expiry')}) ₹{o['entry'][0]}–₹{o['entry'][1]} · SL ₹{o['sl']} · {c.get('verdict')}")
    g = R.get("guide") or {}
    if g.get("text"):
        lines.append("🧭 " + g["text"])
    lines.append("⚠ Deterministic analysis — confirmation இல்லாம entry இல்லை · score ≠ win % · paper trade first.")
    return "\n".join(lines)
