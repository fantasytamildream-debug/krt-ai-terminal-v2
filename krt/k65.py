"""v263 📘 KRT 65 — NIFTY + BANKNIFTY setups from the user's Tamil guide ("65 setups & filters · paper-trading guide").

Implemented (price rules that the terminal's data can check honestly):
  spot 5-min (index spot candles, several sessions):
    #01 15-min ORB · #02 First-hour (30m) · #03 5-min ORB · #04 PDH/PDL retest · #05 PWH/PWL retest (15m) · #06 Inside day (15m)
    #07 NR7 (15m) · #08 Donchian 20 · #10 Gap & Go · #11 Gap fill · #23 PD sweep + reclaim · #24 Failed opening breakout
    #25 20 EMA pullback · #26 Supertrend flip + hold (15m) · #31 15m trend + 5m break · #41 Narrow CPR · #43 Camarilla R3/S3
    #44 Camarilla R4/S4 · #45 Bollinger squeeze · #46 ATR expansion · #48 Open = Low / High · #53 Gap trap (prev close cross)
  index futures 5-min WITH volume (only when fresh futures candles are available, else listed as skipped):
    #28 VWAP reclaim / loss · #29 VWAP trend pullback · #30 VWAP ±2σ · #54 Lunch range + RVOL · #55 Afternoon continuation · #56 RVOL break
Not implemented (need data the terminal does not have or a definition that is not exact): volume-profile shapes (#12–16, #57–61),
option-chain / OI studies (#35–38, #62–65), patterns needing judgment (#09, #17–22, #27, #32–34, #39, #40, #42, #47), filters #49–52.

Every function looks only at CLOSED bars and fires only when its trigger is the LAST closed bar (no repaint, no late chase).
Signal = {sid, name, side CE/PE, entry (trigger close), stop (chart SL), target, R, why}. Index points. Paper only — rules to test,
not a win rate (the guide's /5 is ease of testing, not probability)."""
import math

import numpy as np
import pandas as pd

NAMES = {"01": "15-min ORB", "02": "First Hour Breakout", "03": "5-min ORB", "04": "PDH / PDL Retest", "05": "PWH / PWL Retest",
         "06": "Inside Day Breakout", "07": "NR7 Breakout", "08": "Donchian 20", "10": "Gap and Go", "11": "Gap Fill",
         "23": "PD Sweep + Reclaim", "24": "Failed Opening Breakout", "25": "20 EMA Pullback", "26": "Supertrend Flip + Hold",
         "28": "VWAP Reclaim / Loss", "29": "VWAP Trend Pullback", "30": "VWAP ±2σ Mean Reversion", "31": "15m Trend + 5m Break",
         "41": "Narrow CPR Breakout", "43": "Camarilla R3 / S3 Reversal", "44": "Camarilla R4 / S4 Breakout", "45": "Bollinger Squeeze",
         "46": "ATR Expansion", "48": "Open = Low / High", "53": "Gap Trap · Prev Close", "54": "Lunch Range Breakout",
         "55": "Afternoon Continuation", "56": "Same-time RVOL Break"}
RATING = {"01": 5, "02": 5, "03": 5, "04": 4, "05": 4, "06": 5, "07": 5, "08": 5, "10": 4, "11": 4, "23": 4, "24": 4, "25": 4, "26": 4,
          "28": 3, "29": 3, "30": 3, "31": 4, "41": 5, "43": 5, "44": 5, "45": 5, "46": 5, "48": 5, "53": 4, "54": 5, "55": 4, "56": 5}
SYMBOLS = ("NIFTY", "BANKNIFTY")
RULES = {"max_trades": 3, "stop_after_losses": 2, "last_entry": "15:10", "exit": "15:15"}


def _hm(ts):
    return ts.strftime("%H:%M")


def _close_hm(ts):
    """a 5-min bar that STARTS at ts closes at ts + 5 min."""
    return (ts + pd.Timedelta(minutes=5)).strftime("%H:%M")


def sessions(df):
    """df: closed 5-min bars (naive IST index, open/high/low/close[/volume]) → (today bars, list of previous session frames, daily OHLC)."""
    if df is None or not len(df):
        return None, [], None
    df = df.sort_index()
    df = df[~df.index.duplicated(keep="last")]
    df = df[(df.index.strftime("%H:%M") >= "09:15") & (df.index.strftime("%H:%M") <= "15:25")]
    if not len(df):
        return None, [], None
    days = sorted(set(df.index.date))
    by = {d: df[df.index.date == d] for d in days}
    T = by[days[-1]]
    prev = [by[d] for d in days[:-1]]
    daily = pd.DataFrame([{"date": d, "open": by[d]["open"].iloc[0], "high": by[d]["high"].max(), "low": by[d]["low"].min(),
                           "close": by[d]["close"].iloc[-1]} for d in days]).set_index("date")
    return T, prev, daily


def resample(T, minutes):
    """today's 5-min bars → `minutes` candles from 09:15 (only COMPLETE candles)."""
    if T is None or not len(T):
        return T
    o = (T.index - T.index.normalize() - pd.Timedelta(hours=9, minutes=15)) // pd.Timedelta(minutes=minutes)
    g = T.groupby(o)
    out = pd.DataFrame({"open": g["open"].first(), "high": g["high"].max(), "low": g["low"].min(), "close": g["close"].last(),
                        "n": g["close"].size(), "t0": g.apply(lambda x: x.index[0]), "t1": g.apply(lambda x: x.index[-1])})
    if "volume" in T:
        out["volume"] = g["volume"].sum()
    need = minutes // 5
    return out[out["n"] == need].set_index("t0")


def _just_closed(T, minutes):
    """True when the last 5-min bar completes a `minutes` candle (from 09:15)."""
    t = T.index[-1]
    m = (t.hour * 60 + t.minute + 5 - (9 * 60 + 15)) % minutes
    return m == 0


def _sig(sid, side, entry, stop, target=None, rr=2.0, why=""):
    entry, stop = float(entry), float(stop)
    R = abs(entry - stop)
    if R <= 0 or (side == "CE" and stop >= entry) or (side == "PE" and stop <= entry):
        return None                                      # SL on the wrong side → no entry (guide step 2)
    s = 1 if side == "CE" else -1
    tgt = float(target) if target is not None else entry + s * rr * R
    if s * (tgt - entry) <= 0:
        return None                                      # target already passed → skip (guide)
    return {"sid": sid, "name": NAMES[sid], "side": side, "entry": round(entry, 2), "stop": round(stop, 2), "target": round(tgt, 2),
            "R": round(R, 2), "rr": round(abs(tgt - entry) / R, 2), "why": why, "rating": RATING.get(sid)}


def _first_cross(closes, level, up):
    """index of the LAST bar if it is the FIRST close beyond level today (earlier closes all on the other side)."""
    c = list(closes)
    if not c:
        return False
    last = c[-1] > level if up else c[-1] < level
    before = any((x > level if up else x < level) for x in c[:-1])
    return last and not before


def _ema(s, n):
    return s.ewm(span=n, adjust=False).mean()


# ─────────────────────────────── opening setups ───────────────────────────────
def s01(T, prev, daily, ctx):
    if len(T) < 4:
        return None
    box = T.iloc[:3]
    if _hm(box.index[0]) != "09:15" or _hm(box.index[2]) != "09:25":
        return None
    H, L = box["high"].max(), box["low"].min()
    M = (H + L) / 2
    ch = _close_hm(T.index[-1])
    if not ("09:35" <= ch <= "11:00"):
        return None
    wid = [p.iloc[:3]["high"].max() - p.iloc[:3]["low"].min() for p in prev[-20:] if len(p) >= 3]
    if len(wid) >= 5 and (H - L) > 1.5 * float(np.median(wid)):
        return None                                      # box too wide vs 20-session median
    post = T.iloc[3:]["close"]
    if _first_cross(post, H, True):
        return _sig("01", "CE", T["close"].iloc[-1], M, rr=2, why=f"09:15–09:30 box {H:.1f}/{L:.1f} மேலே முதல் 5m close · SL box நடு {M:.1f}")
    if _first_cross(post, L, False):
        return _sig("01", "PE", T["close"].iloc[-1], M, rr=2, why=f"09:15–09:30 box {H:.1f}/{L:.1f} கீழே முதல் 5m close · SL box நடு {M:.1f}")
    return None


def s02(T, prev, daily, ctx):
    if not _just_closed(T, 30):
        return None
    C = resample(T, 30)
    if C is None or len(C) < 3 or _hm(C.index[0]) != "09:15":
        return None
    H, L = C.iloc[:2]["high"].max(), C.iloc[:2]["low"].min()
    post = C.iloc[2:]
    b = post.iloc[-1]
    if _first_cross(post["close"], H, True):
        return _sig("02", "CE", b["close"], b["low"], rr=1.5, why=f"முதல் மணி high {H:.1f} மேல் 30m close · SL break candle low")
    if _first_cross(post["close"], L, False):
        return _sig("02", "PE", b["close"], b["high"], rr=1.5, why=f"முதல் மணி low {L:.1f} கீழ் 30m close · SL break candle high")
    return None


def s03(T, prev, daily, ctx):
    if len(T) < 3 or _hm(T.index[0]) != "09:15":
        return None
    f = T.iloc[0]
    M = (f["high"] + f["low"]) / 2
    ch = _close_hm(T.index[-1])
    if not ("09:25" <= ch <= "10:30"):
        return None
    post = T.iloc[1:]["close"]
    if _first_cross(post, f["high"], True):
        return _sig("03", "CE", T["close"].iloc[-1], M, rr=1.5, why=f"முதல் 5m high {f['high']:.1f} மேல் close · SL நடு {M:.1f}")
    if _first_cross(post, f["low"], False):
        return _sig("03", "PE", T["close"].iloc[-1], M, rr=1.5, why=f"முதல் 5m low {f['low']:.1f} கீழ் close · SL நடு {M:.1f}")
    return None


def _retest(B, level, up, wait=3):
    """break → retest: first close beyond `level`, then within `wait` bars a bar that touches the level and closes beyond it again;
    that retest bar must be the LAST bar. Any close back on the other side in between cancels."""
    c = B["close"].values
    brk = next((i for i in range(len(c)) if (c[i] > level if up else c[i] < level)), None)
    if brk is None:
        return None
    last = len(B) - 1
    if not (brk < last <= brk + wait):
        return None
    for j in range(brk + 1, last):
        if (c[j] <= level if up else c[j] >= level):
            return None
    r = B.iloc[last]
    touch = r["low"] <= level if up else r["high"] >= level
    hold = r["close"] > level if up else r["close"] < level
    return r if touch and hold else None


def s04(T, prev, daily, ctx):
    if not prev:
        return None
    P = prev[-1]
    PDH, PDL = P["high"].max(), P["low"].min()
    r = _retest(T, PDH, True)
    if r is not None:
        return _sig("04", "CE", r["close"], r["low"], rr=2, why=f"PDH {PDH:.1f} மேல் close → retest hold · SL retest low")
    r = _retest(T, PDL, False)
    if r is not None:
        return _sig("04", "PE", r["close"], r["high"], rr=2, why=f"PDL {PDL:.1f} கீழ் close → retest reject · SL retest high")
    return None


def _prev_week(prev, today):
    """high / low of the last COMPLETE trading week before today's week."""
    wk0 = pd.Timestamp(today) - pd.Timedelta(days=pd.Timestamp(today).weekday())
    lastwk = [p for p in prev if wk0 - pd.Timedelta(days=7) <= pd.Timestamp(p.index[0].date()) < wk0]
    if not lastwk:
        return None
    return max(p["high"].max() for p in lastwk), min(p["low"].min() for p in lastwk)


def s05(T, prev, daily, ctx):
    if not _just_closed(T, 15):
        return None
    w = _prev_week(prev, T.index[-1].date())
    if not w:
        return None
    C = resample(T, 15)
    if C is None or len(C) < 2:
        return None
    r = _retest(C, w[0], True)
    if r is not None:
        return _sig("05", "CE", r["close"], r["low"], rr=2, why=f"PWH {w[0]:.1f} மேல் 15m close → retest hold")
    r = _retest(C, w[1], False)
    if r is not None:
        return _sig("05", "PE", r["close"], r["high"], rr=2, why=f"PWL {w[1]:.1f} கீழ் 15m close → retest reject")
    return None


def _first15_cross(T, level, up):
    if not _just_closed(T, 15):
        return None
    C = resample(T, 15)
    if C is None or not len(C):
        return None
    return C.iloc[-1] if _first_cross(C["close"], level, up) else None


def s06(T, prev, daily, ctx):
    if daily is None or len(daily) < 3:
        return None
    y, m = daily.iloc[-2], daily.iloc[-3]
    if not (y["high"] < m["high"] and y["low"] > m["low"]):
        return None
    b = _first15_cross(T, m["high"], True)
    if b is not None:
        return _sig("06", "CE", b["close"], b["low"], rr=2, why=f"Inside day · mother high {m['high']:.1f} மேல் 15m close")
    b = _first15_cross(T, m["low"], False)
    if b is not None:
        return _sig("06", "PE", b["close"], b["high"], rr=2, why=f"Inside day · mother low {m['low']:.1f} கீழ் 15m close")
    return None


def s07(T, prev, daily, ctx):
    if daily is None or len(daily) < 8:
        return None
    rng = (daily["high"] - daily["low"]).iloc[-8:-1]            # last 7 completed sessions (yesterday = last)
    if not (rng.iloc[-1] < rng.iloc[:-1].min()):
        return None
    y = daily.iloc[-2]
    before = T.iloc[:-1]
    if len(before) and before["high"].max() > y["high"] and before["low"].min() < y["low"]:
        return None                                       # both sides swept before the break
    b = _first15_cross(T, y["high"], True)
    if b is not None:
        return _sig("07", "CE", b["close"], b["low"], rr=2, why=f"NR7 நேற்று · high {y['high']:.1f} மேல் முதல் 15m close")
    b = _first15_cross(T, y["low"], False)
    if b is not None:
        return _sig("07", "PE", b["close"], b["high"], rr=2, why=f"NR7 நேற்று · low {y['low']:.1f} கீழ் முதல் 15m close")
    return None


def s08(T, prev, daily, ctx):
    if len(T) < 21:
        return None
    ch_hi, ch_lo = T["high"].iloc[-21:-1].max(), T["low"].iloc[-21:-1].min()
    b = T.iloc[-1]
    pc = T["close"].iloc[-2]
    if b["close"] > ch_hi and pc <= T["high"].iloc[-22:-2].max():
        return _sig("08", "CE", b["close"], b["low"], rr=2, why=f"20-bar high {ch_hi:.1f} மேல் close")
    if b["close"] < ch_lo and pc >= T["low"].iloc[-22:-2].min():
        return _sig("08", "PE", b["close"], b["high"], rr=2, why=f"20-bar low {ch_lo:.1f} கீழ் close")
    return None


def s10(T, prev, daily, ctx):
    if not prev or len(T) < 4:
        return None
    P = prev[-1]
    PDH, PDL = P["high"].max(), P["low"].min()
    O = T["open"].iloc[0]
    f15h, f15l = T.iloc[:3]["high"].max(), T.iloc[:3]["low"].min()
    post = T.iloc[3:]
    b = T.iloc[-1]
    if O > PDH and (T.iloc[:3]["close"] > PDH).all() and _first_cross(post["close"], f15h, True):
        return _sig("10", "CE", b["close"], b["low"], rr=1.5, why=f"Gap up (open {O:.1f} > PDH {PDH:.1f}) · முதல் 15m high மேல் close")
    if O < PDL and (T.iloc[:3]["close"] < PDL).all() and _first_cross(post["close"], f15l, False):
        return _sig("10", "PE", b["close"], b["high"], rr=1.5, why=f"Gap down (open {O:.1f} < PDL {PDL:.1f}) · முதல் 15m low கீழ் close")
    return None


def s11(T, prev, daily, ctx):
    if not prev or len(T) < 2:
        return None
    P = prev[-1]
    PDH, PDL, PC = P["high"].max(), P["low"].min(), P["close"].iloc[-1]
    O = T["open"].iloc[0]
    first30 = T[T.index.strftime("%H:%M") <= "09:40"]
    if O > PDH:                                       # gap up → back inside → PE to prev close
        rej = next((i for i in range(len(first30)) if first30["close"].iloc[i] < PDH), None)
        if rej is None or len(T) - 1 != rej + 1:
            return None
        if T["low"].iloc[:-1].min() <= PC:
            return None                                   # prev close already touched today
        b, r = T.iloc[-1], T.iloc[rej]
        if b["close"] < r["low"] and b["close"] < PDH:
            return _sig("11", "PE", b["close"], T["high"].max(), target=PC, why=f"Gap up fail · PDH {PDH:.1f} கீழ் வந்து low உடைப்பு · target நேற்றைய close {PC:.1f}")
    if O < PDL:
        rec = next((i for i in range(len(first30)) if first30["close"].iloc[i] > PDL), None)
        if rec is None or len(T) - 1 != rec + 1:
            return None
        if T["high"].iloc[:-1].max() >= PC:
            return None
        b, r = T.iloc[-1], T.iloc[rec]
        if b["close"] > r["high"] and b["close"] > PDL:
            return _sig("11", "CE", b["close"], T["low"].min(), target=PC, why=f"Gap down fail · PDL {PDL:.1f} மேல் வந்து high உடைப்பு · target நேற்றைய close {PC:.1f}")
    return None


def s23(T, prev, daily, ctx):
    if not prev or len(T) < 2:
        return None
    P = prev[-1]
    PDH, PDL = P["high"].max(), P["low"].min()
    s, b = T.iloc[-2], T.iloc[-1]
    if s["high"] > PDH and s["close"] < PDH and b["close"] < s["low"]:
        return _sig("23", "PE", b["close"], s["high"], rr=2, why=f"PDH {PDH:.1f} மேல் wick மட்டும் → sweep low கீழ் close")
    if s["low"] < PDL and s["close"] > PDL and b["close"] > s["high"]:
        return _sig("23", "CE", b["close"], s["low"], rr=2, why=f"PDL {PDL:.1f} கீழ் wick மட்டும் → sweep high மேல் close")
    return None


def s24(T, prev, daily, ctx):
    if len(T) < 5 or _hm(T.index[0]) != "09:15":
        return None
    box = T.iloc[:3]
    H, L = box["high"].max(), box["low"].min()
    post = T.iloc[3:]
    c = post["close"].values
    i_up = next((i for i in range(len(c)) if c[i] > H), None)
    i_dn = next((i for i in range(len(c)) if c[i] < L), None)
    last = len(post) - 1
    if i_up is not None and (i_dn is None or i_up < i_dn) and i_up < last <= i_up + 2 and c[last] < H and all(x > H for x in c[i_up:last]):
        seg = post.iloc[i_up:last + 1]
        return _sig("24", "PE", c[last], seg["high"].max(), target=L, why=f"Box high {H:.1f} மேல் close நிலைக்கல → உள்ளே திரும்பியது · target box low")
    if i_dn is not None and (i_up is None or i_dn < i_up) and i_dn < last <= i_dn + 2 and c[last] > L and all(x < L for x in c[i_dn:last]):
        seg = post.iloc[i_dn:last + 1]
        return _sig("24", "CE", c[last], seg["low"].min(), target=H, why=f"Box low {L:.1f} கீழ் close நிலைக்கல → உள்ளே திரும்பியது · target box high")
    return None


def s25(T, prev, daily, ctx):
    A = ctx.get("all")
    if A is None or len(A) < 30 or len(T) < 3:
        return None
    e = _ema(A["close"], 20)
    if A.index[-1] != T.index[-1]:
        return None
    p, b = A.iloc[-2], A.iloc[-1]
    ep = e.iloc[-2]
    sc = np.sign(A["close"].iloc[-6:-1].values - e.iloc[-6:-1].values)
    if (np.diff(sc) != 0).sum() >= 3:
        return None                                       # chopping around the EMA
    if e.iloc[-1] > e.iloc[-4] and p["low"] <= ep < p["close"] and b["close"] > p["high"]:
        return _sig("25", "CE", b["close"], p["low"], rr=2, why=f"EMA 20 ஏறுது · pullback EMA தொட்டு மேலே · அடுத்த close high மேல்")
    if e.iloc[-1] < e.iloc[-4] and p["high"] >= ep > p["close"] and b["close"] < p["low"]:
        return _sig("25", "PE", b["close"], p["high"], rr=2, why=f"EMA 20 இறங்குது · pullback EMA தொட்டு கீழே · அடுத்த close low கீழ்")
    return None


def supertrend(C, n=10, m=3.0):
    h, l, c = C["high"].values, C["low"].values, C["close"].values
    tr = np.maximum(h[1:] - l[1:], np.maximum(abs(h[1:] - c[:-1]), abs(l[1:] - c[:-1])))
    tr = np.concatenate([[h[0] - l[0]], tr])
    atr = pd.Series(tr).ewm(alpha=1 / n, adjust=False).mean().values
    hl2 = (h + l) / 2
    ub, lb = hl2 + m * atr, hl2 - m * atr
    fu, fl = ub.copy(), lb.copy()
    d = np.ones(len(c), dtype=int)
    st = np.zeros(len(c))
    for i in range(1, len(c)):
        fu[i] = ub[i] if (ub[i] < fu[i - 1] or c[i - 1] > fu[i - 1]) else fu[i - 1]
        fl[i] = lb[i] if (lb[i] > fl[i - 1] or c[i - 1] < fl[i - 1]) else fl[i - 1]
        d[i] = 1 if c[i] > fu[i - 1] else -1 if c[i] < fl[i - 1] else d[i - 1]
        st[i] = fl[i] if d[i] == 1 else fu[i]
    return d, st


def _all15(ctx):
    A = ctx.get("all")
    if A is None or not len(A):
        return None
    parts = []
    for d in sorted(set(A.index.date)):
        r = resample(A[A.index.date == d], 15)
        if r is not None and len(r):
            parts.append(r)
    return pd.concat(parts) if parts else None


def s26(T, prev, daily, ctx):
    if not _just_closed(T, 15):
        return None
    C = _all15(ctx)
    if C is None or len(C) < 25:
        return None
    d, st = supertrend(C)
    if d[-2] != d[-3] and d[-1] == d[-2]:                  # flip on the previous 15m candle, current one holds
        f, b = C.iloc[-2], C.iloc[-1]
        if d[-1] == 1 and b["close"] > f["high"] and b["close"] > st[-1]:
            return _sig("26", "CE", b["close"], st[-1], rr=2, why="Supertrend (10,3) bullish flip → அடுத்த 15m flip high மேல் hold")
        if d[-1] == -1 and b["close"] < f["low"] and b["close"] < st[-1]:
            return _sig("26", "PE", b["close"], st[-1], rr=2, why="Supertrend (10,3) bearish flip → அடுத்த 15m flip low கீழ் hold")
    return None


def s31(T, prev, daily, ctx):
    C = resample(T, 15)
    if C is None or len(C) < 2:
        return None
    c1, c2 = C.iloc[-2], C.iloc[-1]
    if C["t1"].iloc[-1] >= T.index[-1]:
        return None                                       # the last 15m candle must be complete BEFORE this 5m bar
    cur = T[T.index > C["t1"].iloc[-1]]
    if not len(cur):
        return None
    b = T.iloc[-1]
    if c2["high"] > c1["high"] and c2["low"] > c1["low"] and _first_cross(cur["close"], c2["high"], True):
        return _sig("31", "CE", b["close"], b["low"], rr=2, why="15m higher high + higher low · முந்தைய 15m high மேல் 5m close")
    if c2["high"] < c1["high"] and c2["low"] < c1["low"] and _first_cross(cur["close"], c2["low"], False):
        return _sig("31", "PE", b["close"], b["high"], rr=2, why="15m lower high + lower low · முந்தைய 15m low கீழ் 5m close")
    return None


def cpr(H, L, C):
    P = (H + L + C) / 3
    BC = (H + L) / 2
    TC = 2 * P - BC
    return max(TC, BC), min(TC, BC)


def s41(T, prev, daily, ctx):
    if daily is None or len(daily) < 12:
        return None
    y = daily.iloc[-2]
    U, D = cpr(y["high"], y["low"], y["close"])
    ws = [abs(np.subtract(*cpr(r["high"], r["low"], r["close"]))) for _, r in daily.iloc[-22:-2].iterrows()]
    if U - D <= 0 or U - D > 0.5 * float(np.median(ws)):
        return None
    c = T["close"].values
    inside = next((i for i in range(len(c)) if D <= c[i] <= U), None)
    if inside is None or inside >= len(c) - 1:
        return None
    post = T.iloc[inside + 1:]["close"]
    b = T.iloc[-1]
    if _first_cross(post, U, True):
        return _sig("41", "CE", b["close"], D, rr=2, why=f"Narrow CPR {D:.1f}–{U:.1f} · உள்ளே close பிறகு மேலே முதல் close · SL CPR கீழ்")
    if _first_cross(post, D, False):
        return _sig("41", "PE", b["close"], U, rr=2, why=f"Narrow CPR {D:.1f}–{U:.1f} · உள்ளே close பிறகு கீழே முதல் close · SL CPR மேல்")
    return None


def camarilla(H, L, C):
    W = H - L
    return {"R3": C + 1.1 * W / 4, "S3": C - 1.1 * W / 4, "R4": C + 1.1 * W / 2, "S4": C - 1.1 * W / 2, "C": C}


def s43(T, prev, daily, ctx):
    if daily is None or len(daily) < 2 or len(T) < 2:
        return None
    y = daily.iloc[-2]
    K = camarilla(y["high"], y["low"], y["close"])
    s, b = T.iloc[-2], T.iloc[-1]
    if s["high"] > K["R3"] and s["high"] < K["R4"] and s["close"] < K["R3"] and b["close"] < s["low"]:
        return _sig("43", "PE", b["close"], s["high"], target=K["C"], why=f"R3 {K['R3']:.1f} மேல் wick → கீழே close · target நேற்றைய close {K['C']:.1f}")
    if s["low"] < K["S3"] and s["low"] > K["S4"] and s["close"] > K["S3"] and b["close"] > s["high"]:
        return _sig("43", "CE", b["close"], s["low"], target=K["C"], why=f"S3 {K['S3']:.1f} கீழ் wick → மேலே close · target நேற்றைய close {K['C']:.1f}")
    return None


def s44(T, prev, daily, ctx):
    if daily is None or len(daily) < 2:
        return None
    y = daily.iloc[-2]
    K = camarilla(y["high"], y["low"], y["close"])
    r = _retest(T, K["R4"], True)
    if r is not None:
        return _sig("44", "CE", r["close"], r["low"], rr=2, why=f"R4 {K['R4']:.1f} மேல் close → retest hold")
    r = _retest(T, K["S4"], False)
    if r is not None:
        return _sig("44", "PE", r["close"], r["high"], rr=2, why=f"S4 {K['S4']:.1f} கீழ் close → retest reject")
    return None


def s45(T, prev, daily, ctx):
    A = ctx.get("all")
    if A is None or len(A) < 45 or A.index[-1] != T.index[-1]:
        return None
    m = A["close"].rolling(20).mean()
    sd = A["close"].rolling(20).std(ddof=0)
    up, lo = m + 2 * sd, m - 2 * sd
    w = (up - lo) / m
    if not (w.iloc[-2] <= w.iloc[-22:-1].min() + 1e-12 and w.iloc[-1] > w.iloc[-2]):
        return None
    b = A.iloc[-1]
    if b["close"] > up.iloc[-1]:
        return _sig("45", "CE", b["close"], b["low"], rr=2, why="Bollinger (20,2) squeeze → upper band மேல் close")
    if b["close"] < lo.iloc[-1]:
        return _sig("45", "PE", b["close"], b["high"], rr=2, why="Bollinger (20,2) squeeze → lower band கீழ் close")
    return None


def s46(T, prev, daily, ctx):
    if daily is None or len(daily) < 16:
        return None
    dd = daily.iloc[:-1]
    tr = pd.concat([dd["high"] - dd["low"], (dd["high"] - dd["close"].shift()).abs(), (dd["low"] - dd["close"].shift()).abs()], axis=1).max(axis=1)
    atr = tr.iloc[-14:].mean()
    O = T["open"].iloc[0]
    U, D = O + 0.5 * atr, O - 0.5 * atr
    c = T["close"].values
    if (c[:-1] > U).any() and (c[:-1] < D).any():
        return None
    b = T.iloc[-1]
    if _first_cross(T["close"], U, True) and not (c[:-1] < D).any():
        return _sig("46", "CE", b["close"], b["low"], rr=1.5, why=f"Open {O:.1f} + 0.5×ATR(14) {atr:.0f} = {U:.1f} மேல் முதல் close")
    if _first_cross(T["close"], D, False) and not (c[:-1] > U).any():
        return _sig("46", "PE", b["close"], b["high"], rr=1.5, why=f"Open {O:.1f} − 0.5×ATR(14) {atr:.0f} = {D:.1f} கீழ் முதல் close")
    return None


def s48(T, prev, daily, ctx):
    if len(T) != 2 or _hm(T.index[0]) != "09:15":
        return None
    f, b = T.iloc[0], T.iloc[1]
    if not f["high"] > f["low"]:
        return None
    if abs(f["open"] - f["low"]) < 1e-9 and f["close"] > f["open"] and b["close"] > f["high"]:
        return _sig("48", "CE", b["close"], f["low"], rr=1.5, why="முதல் candle Open = Low (பச்சை) · அடுத்த close high மேல்")
    if abs(f["open"] - f["high"]) < 1e-9 and f["close"] < f["open"] and b["close"] < f["low"]:
        return _sig("48", "PE", b["close"], f["high"], rr=1.5, why="முதல் candle Open = High (சிவப்பு) · அடுத்த close low கீழ்")
    return None


def s53(T, prev, daily, ctx):
    if not prev:
        return None
    PC = prev[-1]["close"].iloc[-1]
    O = T["open"].iloc[0]
    upto = T[T.index.strftime("%H:%M") <= "10:10"]
    if len(upto) < len(T) - 3:
        return None
    if O < PC:
        r = _retest(T, PC, True)
        if r is not None:
            return _sig("53", "CE", r["close"], r["low"], rr=1.5, why=f"Gap down மறைந்து நேற்றைய close {PC:.1f} மேல் · retest hold")
    if O > PC:
        r = _retest(T, PC, False)
        if r is not None:
            return _sig("53", "PE", r["close"], r["high"], rr=1.5, why=f"Gap up மறைந்து நேற்றைய close {PC:.1f} கீழ் · retest reject")
    return None


# ─────────────────────────────── futures + volume setups ───────────────────────────────
def vwap_bands(F):
    tp = (F["high"] + F["low"] + F["close"]) / 3
    v = F["volume"].astype(float)
    cv = v.cumsum().replace(0, np.nan)
    vw = (tp * v).cumsum() / cv
    var = ((tp - vw) ** 2 * v).cumsum() / cv
    sd = np.sqrt(var)
    return vw, sd


def _fut_today(ctx):
    F = ctx.get("fut")
    if F is None or not len(F) or "volume" not in F or float(F["volume"].sum()) <= 0:
        return None
    d = F.index[-1].date()
    F = F[(F.index.date == d) & (F.index.strftime("%H:%M") >= "09:15")]
    return F if len(F) >= 3 else None


def s28(T, prev, daily, ctx):
    F = _fut_today(ctx)
    if F is None or _close_hm(F.index[-1]) < "09:50":
        return None
    vw, _ = vwap_bands(F)
    side = np.sign(F["close"] - vw).values
    c, last = F["close"].values, len(F) - 1
    after30 = F.index.strftime("%H:%M") >= "09:45"
    for i in range(last - 1, max(last - 4, 3) - 1, -1):                       # cross bar i, retest = last (≤ 3 bars later)
        if not after30[i]:
            break
        if side[i] > 0 and (side[i - 3:i] < 0).all() and F["low"].iloc[last] <= vw.iloc[last] < c[last] and c[last] > F["open"].iloc[last] \
                and (side[i:last + 1] > 0).all():
            return _sig("28", "CE", c[last], F["low"].iloc[last], rr=1.5, why="Futures VWAP மேல் close → 3 bars-க்குள் retest bullish", )
        if side[i] < 0 and (side[i - 3:i] > 0).all() and F["high"].iloc[last] >= vw.iloc[last] > c[last] and c[last] < F["open"].iloc[last] \
                and (side[i:last + 1] < 0).all():
            return _sig("28", "PE", c[last], F["high"].iloc[last], rr=1.5, why="Futures VWAP கீழ் close → 3 bars-க்குள் retest bearish")
    return None


def s29(T, prev, daily, ctx):
    F = _fut_today(ctx)
    if F is None or len(F) < 6:
        return None
    C = resample(F, 15)
    if C is None or len(C) < 2:
        return None
    vw, _ = vwap_bands(F)
    p, b = F.iloc[-2], F.iloc[-1]
    upt = C["high"].iloc[-1] > C["high"].iloc[-2] and C["low"].iloc[-1] > C["low"].iloc[-2] and vw.iloc[-1] > vw.iloc[-4]
    dnt = C["high"].iloc[-1] < C["high"].iloc[-2] and C["low"].iloc[-1] < C["low"].iloc[-2] and vw.iloc[-1] < vw.iloc[-4]
    if upt and p["low"] <= vw.iloc[-2] < p["close"] and b["close"] > p["high"]:
        return _sig("29", "CE", b["close"], p["low"], target=F["high"].iloc[:-2].max(), why="15m uptrend + VWAP ஏறுது · VWAP தொட்டு மேலே · target session high")
    if dnt and p["high"] >= vw.iloc[-2] > p["close"] and b["close"] < p["low"]:
        return _sig("29", "PE", b["close"], p["high"], target=F["low"].iloc[:-2].min(), why="15m downtrend + VWAP இறங்குது · VWAP தொட்டு கீழே · target session low")
    return None


def s30(T, prev, daily, ctx):
    F = _fut_today(ctx)
    if F is None or len(F) < 10 or _close_hm(F.index[-1]) <= "10:00":
        return None
    vw, sd = vwap_bands(F)
    if abs(vw.iloc[-1] - vw.iloc[-7]) / vw.iloc[-1] > 0.001:
        return None                                       # sloping VWAP = trend day → skip
    p, b = F.iloc[-2], F.iloc[-1]
    lo, hi = vw - 2 * sd, vw + 2 * sd
    if p["close"] < lo.iloc[-2] and lo.iloc[-1] <= b["close"] < vw.iloc[-1] and b["close"] > p["high"]:
        return _sig("30", "CE", b["close"], min(p["low"], b["low"]), target=vw.iloc[-1], why="−2σ கீழ் close → band உள்ளே திரும்பியது · target VWAP")
    if p["close"] > hi.iloc[-2] and vw.iloc[-1] < b["close"] <= hi.iloc[-1] and b["close"] < p["low"]:
        return _sig("30", "PE", b["close"], max(p["high"], b["high"]), target=vw.iloc[-1], why="+2σ மேல் close → band உள்ளே திரும்பியது · target VWAP")
    return None


def rvol(ctx, F):
    """same-time RVOL of the last futures bar vs up to 20 previous sessions (needs ≥ 5)."""
    A = ctx.get("fut")
    t = F.index[-1].strftime("%H:%M")
    past = A[(A.index.strftime("%H:%M") == t) & (A.index.date < F.index[-1].date())]["volume"].tail(20)
    if len(past) < 5 or past.mean() <= 0:
        return None
    return float(F["volume"].iloc[-1] / past.mean())


def s54(T, prev, daily, ctx):
    F = _fut_today(ctx)
    if F is None:
        return None
    ch = _close_hm(T.index[-1])
    if not ("13:35" <= ch <= "14:30"):
        return None
    lunch = T[(T.index.strftime("%H:%M") >= "12:00") & (T.index.strftime("%H:%M") < "13:30")]
    morn = T[T.index.strftime("%H:%M") < "12:00"]
    if len(lunch) < 15 or not len(morn):
        return None
    H, L = lunch["high"].max(), lunch["low"].min()
    if (H - L) > 0.5 * (morn["high"].max() - morn["low"].min()):
        return None
    rv = rvol(ctx, F)
    if rv is None or rv < 1.5:
        return None
    post = T[T.index.strftime("%H:%M") >= "13:30"]["close"]
    b = T.iloc[-1]
    if _first_cross(post, H, True):
        return _sig("54", "CE", b["close"], b["low"], rr=2, why=f"Lunch range {L:.1f}–{H:.1f} மேல் close · futures RVOL {rv:.1f}")
    if _first_cross(post, L, False):
        return _sig("54", "PE", b["close"], b["high"], rr=2, why=f"Lunch range {L:.1f}–{H:.1f} கீழ் close · futures RVOL {rv:.1f}")
    return None


def s55(T, prev, daily, ctx):
    F = _fut_today(ctx)
    if F is None or len(F) < 40:
        return None
    ch = _close_hm(F.index[-1])
    if not ("14:05" <= ch <= "14:45"):
        return None
    m = F[F.index.strftime("%H:%M") < "12:00"]
    H, L = m["high"].max(), m["low"].min()
    vw, _ = vwap_bands(F)
    p, b = F.iloc[-2], F.iloc[-1]
    if vw.iloc[-1] > vw.iloc[-4] and b["close"] > vw.iloc[-1] and p["close"] <= H < b["close"]:
        return _sig("55", "CE", b["close"], b["low"], rr=1.5, why=f"VWAP ஏறுது · காலை high {H:.1f} மேல் close (பிற்பகல்)")
    if vw.iloc[-1] < vw.iloc[-4] and b["close"] < vw.iloc[-1] and p["close"] >= L > b["close"]:
        return _sig("55", "PE", b["close"], b["high"], rr=1.5, why=f"VWAP இறங்குது · காலை low {L:.1f} கீழ் close (பிற்பகல்)")
    return None


def s56(T, prev, daily, ctx):
    F = _fut_today(ctx)
    if F is None or len(F) < 7:
        return None
    rv = rvol(ctx, F)
    if rv is None or rv < 2:
        return None
    b = F.iloc[-1]
    hi, lo = F["high"].iloc[-7:-1].max(), F["low"].iloc[-7:-1].min()
    if b["close"] > hi:
        return _sig("56", "CE", b["close"], b["low"], rr=2, why=f"Futures RVOL {rv:.1f} · முந்தைய 6 candles high மேல் close")
    if b["close"] < lo:
        return _sig("56", "PE", b["close"], b["high"], rr=2, why=f"Futures RVOL {rv:.1f} · முந்தைய 6 candles low கீழ் close")
    return None


SPOT = (s01, s02, s03, s04, s05, s06, s07, s08, s10, s11, s23, s24, s25, s26, s31, s41, s43, s44, s45, s46, s48, s53)
FUT = (s28, s29, s30, s54, s55, s56)
FUT_IDS = {"28", "29", "30", "54", "55", "56"}


def scan(df5, fut=None):
    """all setups on the latest closed bar → (signals, notes). Futures setups shift their levels to spot by the basis."""
    T, prev, daily = sessions(df5)
    if T is None or not len(T):
        return [], ["5-min candles இல்லை"]
    ctx = {"all": pd.concat(prev + [T]) if prev else T, "fut": fut}
    out, notes = [], []
    for fn in SPOT:
        try:
            s = fn(T, prev, daily, ctx)
        except Exception as e:                                  # one setup's bad data never stops the others
            notes.append(f"#{fn.__name__[1:]}: {type(e).__name__}")
            s = None
        if s:
            s["seg"] = "spot"
            out.append(s)
    Fd = _fut_today(ctx) if fut is not None else None
    if Fd is None:
        notes.append("Futures volume candles இல்லை / பழசு → #28 #29 #30 #54 #55 #56 skip")
    else:
        basis = float(Fd["close"].iloc[-1] - T["close"].iloc[-1]) if abs((Fd.index[-1] - T.index[-1]).total_seconds()) <= 300 else None
        for fn in FUT:
            try:
                s = fn(T, prev, daily, ctx)
            except Exception as e:
                notes.append(f"#{fn.__name__[1:]}: {type(e).__name__}")
                s = None
            if s and basis is not None:
                for k in ("entry", "stop", "target"):
                    s[k] = round(s[k] - basis, 2)                     # futures levels → spot levels for the option plan
                s["seg"] = "futures"
                s["basis"] = round(basis, 2)
                out.append(s)
            elif s:
                notes.append(f"#{s['sid']}: futures / spot நேரம் பொருந்தல — skip")
    return [_noise_sl(x, T, ctx) for x in out], notes


SL_CFG = dict(atr_n=14, min_atr=0.6, buf_atr=0.1)


def _noise_sl(sig, T, ctx):
    """v268 (31-12 review: #31 BANKNIFTY SL 10 pts, #25 52 pts, #04, #01 all SL-hit within minutes = 5-min noise, not wrong direction):
    every stop gets a 0.1×ATR buffer beyond the structure, and is never closer than 0.6×ATR(14, 5-min). Target keeps the setup's R:R
    (explicit level targets kept only if still ≥ 1.5R). Same rule for all setups."""
    try:
        A = ctx.get("all") if isinstance(ctx, dict) and ctx.get("all") is not None else T
        H, L, C = A["high"], A["low"], A["close"]
        tr = pd.concat([H - L, (H - C.shift()).abs(), (L - C.shift()).abs()], axis=1).max(axis=1)
        atr = float(tr.iloc[-SL_CFG["atr_n"]:].mean())
        if not atr or atr != atr:
            return sig
        e, st, s_ = sig["entry"], sig["stop"], (1 if sig["side"] == "CE" else -1)
        R0 = abs(e - st)
        R = max(R0 + SL_CFG["buf_atr"] * atr, SL_CFG["min_atr"] * atr)
        if R <= R0 + 1e-9:
            return sig
        rr = max(1.5, float(sig.get("rr") or 2.0)) if abs(sig["target"] - e) / R < 1.5 else abs(sig["target"] - e) / R
        tgt = sig["target"] if abs(sig["target"] - e) / R >= 1.5 else e + s_ * rr * R
        sig = dict(sig, stop=round(e - s_ * R, 2), target=round(tgt, 2), R=round(R, 2), rr=round(abs(tgt - e) / R, 2), stop0=round(st, 2),
                   why=(sig.get("why") or "") + f" · SL {R0:.0f}→{R:.0f} pts (0.6×ATR {atr:.0f} floor + buffer — 5-min noise SL தவிர்க்க)")
    except Exception:
        pass
    return sig


def take_label(day_list, sig_time, rules=RULES):
    """the guide's day rules → (take?, reason). One paper position at a time (both indices), max 3 trades, stop after the 2nd loss,
    no new entry after 15:10. The call is still recorded as paper when a rule says no — nothing is hidden."""
    took = [x for x in day_list if x.get("take")]
    if sig_time > rules["last_entry"]:
        return False, f"{rules['last_entry']}-க்கு பிறகு புதிய entry இல்லை (guide)"
    if any(x.get("status") in ("OPEN", "T1 HIT") for x in took):
        return False, "ஏற்கனவே ஒரு paper position open (guide: ஒரே நேரத்தில் ஒன்று)"
    if len(took) >= rules["max_trades"]:
        return False, f"இன்று {rules['max_trades']} trades முடிந்தது (guide)"
    if sum(1 for x in took if (x.get("pnl") or 0) < 0 and x.get("status") not in ("OPEN", "T1 HIT")) >= rules["stop_after_losses"]:
        return False, "இன்று 2 loss — நிறுத்து (guide)"
    return True, None
