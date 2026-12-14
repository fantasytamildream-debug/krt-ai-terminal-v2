"""🟡 v197 GOLD ZONE ENGINE — Fibonacci golden zone (50 %–61.8 % retracement of the last swing) with a HISTORY CHECK.

Swing  = highest high and lowest low of the last `look` CLOSED candles (5-min: 75 ≈ one session).
         low before high → UP swing (zone = BUY / CE) · high before low → DOWN swing (zone = SELL / PE).
Rules (same rule live and in the history test — nothing looks ahead):
  IN ZONE        a candle after the swing extreme traded into the zone
  STRONG BUY     after touching the zone, a GREEN candle CLOSES ABOVE the zone top  (crossing out of the zone = "STRONG BUY")
  STRONG SELL    DOWN swing mirror: touched the zone, a RED candle CLOSES BELOW the zone bottom
  FAILED         a close beyond the 78.6 % level → the setup is dead
Plan: entry = the crossing close · SL = 78.6 % − 5 % of the swing · T1 = the swing extreme (0 %) · T2 = 1.272 ext · T3 = 1.618 ext.
History: every past STRONG signal on this chart (one per swing) → which came first in the next `hz` candles: SL or T1 / T2 / T3.
Recommendation: STRONG BUY / STRONG SELL only when history agrees (≥ 5 past signals and T1 hit ≥ 55 %); JACKPOT when T1 ≥ 65 % on ≥ 8
signals, R:R (T1) ≥ 1.2 and volume ≥ 1.2× when the chart has volume. Fewer samples → plain BUY / SELL with a LOW SAMPLE warning. Not a promise.
"""
import numpy as np
import pandas as pd


def _swing(H, L, i, look):
    s = max(0, i - look + 1)
    ih = s + int(np.argmax(H[s:i + 1]))
    il = s + int(np.argmin(L[s:i + 1]))
    return ih, il, float(H[ih]), float(L[il])


def levels(hi, lo, up):
    r = hi - lo
    at = (lambda f: hi - r * f) if up else (lambda f: lo + r * f)
    z = sorted([at(0.5), at(0.618)])
    ext = (lambda f: hi + r * f) if up else (lambda f: lo - r * f)
    sl = at(0.786) + (-0.05 * r if up else 0.05 * r)
    return {"zone": z, "f0": at(0), "f236": at(0.236), "f382": at(0.382), "f50": at(0.5), "f618": at(0.618), "f786": at(0.786), "f100": at(1),
            "sl": sl, "t1": hi if up else lo, "t2": ext(0.272), "t3": ext(0.618), "r": r}


def signal_at(O, H, L, C, i, look=75, touch_w=8):
    """state of candle i (closed): (kind, info). kind ∈ STRONG BUY / STRONG SELL / IN ZONE / FAILED / WAIT / None."""
    if i < 20:
        return None, None
    ih, il, hi, lo = _swing(H, L, i, look)
    r = hi - lo
    if r <= 0:
        return None, None
    up = il < ih
    ext_i = ih if up else il
    if i - ext_i < 3:                      # the swing extreme is the newest candle — no pullback yet
        return "WAIT", None
    lv = levels(hi, lo, up)
    zlo, zhi = lv["zone"]
    j0 = max(ext_i + 1, i - touch_w)
    seg_l, seg_h = L[j0:i], H[j0:i]
    info = {"up": up, "hi": hi, "lo": lo, "ih": ih, "il": il, **lv}
    if up:
        if C[i] < lv["f786"]:
            return "FAILED", info
        touched = len(seg_l) and seg_l.min() <= zhi
        if touched and C[i] > zhi and C[i] > O[i] and C[i - 1] <= zhi + 0.05 * r:
            return "STRONG BUY", info
        if zlo - 0.02 * r <= C[i] <= zhi + 0.02 * r or L[i] <= zhi:
            return "IN ZONE", info
    else:
        if C[i] > lv["f786"]:
            return "FAILED", info
        touched = len(seg_h) and seg_h.max() >= zlo
        if touched and C[i] < zlo and C[i] < O[i] and C[i - 1] >= zlo - 0.05 * r:
            return "STRONG SELL", info
        if zlo - 0.02 * r <= C[i] <= zhi + 0.02 * r or H[i] >= zlo:
            return "IN ZONE", info
    return "WAIT", info


def history(df, look=75, hz=40, max_events=400):
    """every past STRONG signal (one per swing) and what happened next. → (events newest first, stats)."""
    O, H, L, C = (df[k].values.astype(float) for k in ("open", "high", "low", "close"))
    n = len(C)
    ev, seen = [], set()
    for i in range(look, n - 1):
        k, inf = signal_at(O, H, L, C, i, look)
        if k not in ("STRONG BUY", "STRONG SELL"):
            continue
        key = (inf["ih"], inf["il"])
        if key in seen:
            continue
        seen.add(key)
        up = k == "STRONG BUY"
        e = float(C[i])
        res, mfe, j_end = "OPEN", 0.0, min(n - 1, i + hz)
        tg = [inf["t1"], inf["t2"], inf["t3"]]
        hit = 0
        for j in range(i + 1, j_end + 1):
            if (up and L[j] <= inf["sl"]) or (not up and H[j] >= inf["sl"]):
                res = f"T{hit} then SL" if hit else "SL"
                break
            fav = (H[j] - e) if up else (e - L[j])
            mfe = max(mfe, fav)
            while hit < 3 and ((up and H[j] >= tg[hit]) or (not up and L[j] <= tg[hit])):
                hit += 1
            if hit == 3:
                res = "T3"
                break
        if res == "OPEN":
            res = f"T{hit}" if hit else ("OPEN" if j_end >= n - 1 else "TIME")
        ev.append({"i": int(i), "t": str(df.index[i])[:16], "side": "CE" if up else "PE", "zone": [round(x, 2) for x in inf["zone"]],
                   "entry": round(e, 2), "sl": round(inf["sl"], 2), "t1": round(inf["t1"], 2), "t2": round(inf["t2"], 2), "t3": round(inf["t3"], 2),
                   "result": res, "best": hit, "move": round(float(mfe), 2), "move_pct": round(float(mfe) / e * 100, 2)})
    ev = ev[-max_events:]
    done = [x for x in ev if x["result"] not in ("OPEN",)]
    nn = len(done)

    def rate(f):
        return round(sum(1 for x in done if f(x)) / nn * 100) if nn else None
    st = {"n": nn, "t1": rate(lambda x: x["best"] >= 1), "t2": rate(lambda x: x["best"] >= 2), "t3": rate(lambda x: x["best"] >= 3),
          "sl": rate(lambda x: x["best"] == 0 and "SL" in x["result"]), "avg_move": round(float(np.mean([x["move"] for x in done])), 2) if nn else None,
          "ce": sum(1 for x in done if x["side"] == "CE"), "pe": sum(1 for x in done if x["side"] == "PE"),
          "span": f"{str(df.index[0])[:10]} → {str(df.index[-1])[:10]}", "candles": int(n)}
    for sd in ("CE", "PE"):
        d2 = [x for x in done if x["side"] == sd]
        st[sd] = {"n": len(d2), "t1": round(sum(1 for x in d2 if x["best"] >= 1) / len(d2) * 100) if d2 else None}
    return list(reversed(ev)), st


def analyse(df, sym=None, look=75, hz=40, active_bars=3):
    """live state on the last CLOSED candle + the history check → one recommendation."""
    if df is None or len(df) < look + 10:
        return None
    df = df[~df.index.duplicated()].sort_index()
    if "volume" not in df.columns:
        df = df.assign(volume=0.0)
    O, H, L, C, V = (df[k].values.astype(float) for k in ("open", "high", "low", "close", "volume"))
    n = len(C)
    ev, st = history(df, look, hz)
    kind, inf, at = None, None, None
    for i in range(n - 1, max(look, n - 1 - active_bars), -1):        # a STRONG cross in the last 3 candles is still live
        k, f = signal_at(O, H, L, C, i, look)
        if k in ("STRONG BUY", "STRONG SELL"):
            kind, inf, at = k, f, i
            break
    if kind is None:
        kind, inf = signal_at(O, H, L, C, n - 1, look)
        at = n - 1
    if inf is None:
        return {"sym": sym, "state": kind or "WAIT", "rec": "WAIT", "history": ev[:12], "stats": st}
    side = "CE" if inf["up"] else "PE"
    s2 = st.get(side) or {}
    va = float(V[-21:-1].mean()) if V[-30:].sum() > 0 else 0
    vx = float(V[at] / va) if va > 0 else None
    entry = float(C[at])
    risk = abs(entry - inf["sl"]) or 1e-9
    rr = round(abs(inf["t1"] - entry) / risk, 2)
    chase = abs(C[-1] - entry) > 0.25 * inf["r"]
    rec, jack, why = "WAIT", False, ""
    if kind in ("STRONG BUY", "STRONG SELL"):
        good = (s2.get("n") or 0) >= 5 and (s2.get("t1") or 0) >= 55
        jack = (s2.get("n") or 0) >= 8 and (s2.get("t1") or 0) >= 65 and (vx is None or vx >= 1.2) and rr >= 1.2
        if chase:
            rec, why = "MISSED — chase வேண்டாம்", f"entry ₹{entry:,.2f}-ல இருந்து ரொம்ப தூரம் போயாச்சு — அடுத்த gold zone-க்கு காத்திருங்க"
        elif good:
            rec = ("STRONG BUY (CE)" if side == "CE" else "STRONG SELL (PE)")
            why = f"இதே chart-ல இதே rule {s2['n']} முறை — T1 {s2['t1']}% அடிச்சது"
        else:
            rec = ("BUY (CE)" if side == "CE" else "SELL (PE)")
            why = (f"history-ல {s2.get('n') or 0} முறை தான் (LOW SAMPLE)" if (s2.get("n") or 0) < 5 else f"history T1 {s2.get('t1')}% மட்டும் — size குறைங்க")
    elif kind == "IN ZONE":
        rec = "GET READY — " + ("CE" if side == "CE" else "PE")
        why = (f"price gold zone-க்குள்ள — {'பச்சை' if side == 'CE' else 'சிவப்பு'} candle zone-ஐ தாண்டி close ஆனா "
               f"{'STRONG BUY' if side == 'CE' else 'STRONG SELL'}")
    elif kind == "FAILED":
        rec, why = "NO TRADE — setup fail", "78.6% தாண்டி close ஆச்சு"
    else:
        rec, why = "WAIT", f"gold zone ₹{inf['zone'][0]:,.2f}–₹{inf['zone'][1]:,.2f}-க்கு price வரல"
    return {"sym": sym, "state": kind, "rec": rec, "why": why, "jackpot": bool(jack and rec.startswith("STRONG")), "side": side,
            "at": str(df.index[at])[:16], "entry": round(entry, 2), "sl": round(inf["sl"], 2), "t1": round(inf["t1"], 2), "t2": round(inf["t2"], 2),
            "t3": round(inf["t3"], 2), "rr": rr, "vol_x": round(vx, 2) if vx else None, "zone": [round(x, 2) for x in inf["zone"]],
            "hi": round(inf["hi"], 2), "lo": round(inf["lo"], 2), "up": inf["up"],
            "fib": {k: round(inf[k], 2) for k in ("f0", "f236", "f382", "f50", "f618", "f786", "f100")},
            "history": ev[:12], "stats": st, "asof": str(df.index[-1])[:16], "look": look, "hz": hz}
