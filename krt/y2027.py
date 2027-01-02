"""🗓 v273 "2027" setups — the 21 setups from "KRT | 21 Strategy Tests" (§3.14 research sheet) + the Stock CE breakout-retest plan.

Research rules only ("Untested" in the sheet). Paper calls, ATM-side option BUY only, no orders.
Shared rules (sheet §Entry & stops):
  · closed 5-min candles only · entry window 11:00–14:30 (MCX also 17:00–22:00)
  · CE base: previous close ≤ PDH and now the first GREEN close above PDH, 60-min return > +0.25 %
  · PE base: today's FIRST close below PDL (previous close ≥ PDL, no earlier close below PDL, not a gap-down open), RED, 60-min return < −0.25 %
  · breakout distance from the level > 0.5 ATR → skip (don't chase)
  · underlying stop: CE min(6-bar low, U − 0.8 ATR) · PE max(6-bar high, U + 0.8 ATR) · D = |U − stop|
  · premium: R = min(0.45E, max(0.08E, 0.5D)) · T1/T2/T3 = 1.5R / 2R / 3R · T1 → SL entry · T2 → SL T1 · T3 exit · 15:20 (MCX 22:45) exit
  · Owner rule (02-01-2027): risk per lot ≤ ₹2,500, lot cost ≤ ₹20,000, no daily stop.
Each setup = base + Check + not Skip. "V2" = the one extra filter of the sheet — shown as a tag, the call comes either way.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

CFG = dict(start="11:00", last="14:30", mcx_eve=("17:00", "22:00"), ret60=0.25, far_atr=0.5, inv_atr=0.8,
           r_min=0.08, r_max=0.45, delta=0.5, t_r=(1.5, 2.0, 3.0), risk_max=2500, cost_max=20000)
MCX = ("GOLD", "GOLDM", "SILVER", "SILVERM", "CRUDEOIL", "CRUDEOILM", "NATURALGAS", "NATGASMINI", "COPPER", "ZINC")
INDEX = ("NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX", "MIDCPNIFTY")


# ───────── indicators (Wilder ATR / RSI, close-based EMA) ─────────
def atr(d, n=14):
    pc = d["close"].shift()
    tr = pd.concat([d["high"] - d["low"], (d["high"] - pc).abs(), (d["low"] - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False, min_periods=3).mean()


def ema(s, n):
    return s.ewm(span=n, adjust=False).mean()


def rsi(s, n=14):
    d = s.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def resample(d5, rule):
    agg = {"open": "first", "high": "max", "low": "min", "close": "last"}
    if "volume" in d5.columns:
        agg["volume"] = "sum"
    r = d5.resample(rule, label="left", closed="left", origin="start_day", offset="15min").agg(agg).dropna(subset=["close"])
    end = d5.index[-1] + pd.Timedelta(minutes=5)
    return r[r.index + pd.Timedelta(rule) <= end]             # complete bars only


def _body(b):
    rg = b["high"] - b["low"]
    return (abs(b["close"] - b["open"]) / rg) if rg > 0 else 0.0


def _pos(b):
    rg = b["high"] - b["low"]
    return ((b["close"] - b["low"]) / rg) if rg > 0 else 0.5


def _days(d5):
    return sorted(set(d5.index.date))


def tf_colors(d5):
    """🟢/🔴 of the last CLOSED 5m · 15m · 1h candle and of today's day candle (open → last close)."""
    out = {}
    try:
        if d5 is None or len(d5) < 3:
            return out
        b = d5.iloc[-1]
        out["5m"] = "G" if b["close"] >= b["open"] else "R"
        for k, rule in (("15m", "15min"), ("1h", "60min")):
            r = resample(d5, rule)
            if len(r):
                out[k] = "G" if r["close"].iloc[-1] >= r["open"].iloc[-1] else "R"
        day = d5[d5.index.date == d5.index[-1].date()]
        if len(day):
            out["1D"] = "G" if day["close"].iloc[-1] >= day["open"].iloc[0] else "R"
    except Exception:
        pass
    return out


# ───────── context ─────────
def context(d5, daily=None):
    """Everything the 21 setups read, from closed 5-min bars (+ optional daily bars, last row = yesterday)."""
    if d5 is None or len(d5) < 30:
        return None
    ds = _days(d5)
    if len(ds) < 2:
        return None
    day = d5[d5.index.date == ds[-1]]
    yd = d5[d5.index.date == ds[-2]]
    if len(day) < 3 or yd.empty:
        return None
    A = atr(d5)
    a = float(A.iloc[-2] if len(A) > 1 else A.iloc[-1])      # ATR of the bar BEFORE the signal (sheet §5m defaults)
    if not a or a != a:
        return None
    c = d5["close"]
    d15 = resample(d5, "15min")
    X = {"d5": d5, "day": day, "yd": yd, "b": day.iloc[-1], "pb": d5.iloc[-2], "atr": a, "U": float(c.iloc[-1]),
         "pdh": float(yd["high"].max()), "pdl": float(yd["low"].min()), "pdc": float(yd["close"].iloc[-1]), "pdo": float(yd["open"].iloc[0]),
         "ret60": (c.iloc[-1] / c.iloc[-13] - 1) * 100 if len(c) > 13 else 0.0, "d15": d15, "daily": daily, "days": ds}
    X["ppdh"] = float(d5[d5.index.date == ds[-3]]["high"].max()) if len(ds) >= 3 else None
    X["or30"] = day[day.index.time < pd.Timestamp("09:45").time()]
    X["fh"] = day[day.index.time < pd.Timestamp("10:15").time()]
    if daily is not None and len(daily) >= 6:
        dd = daily.copy()
        X["wk_prev"] = None
        try:
            wk = dd.groupby(pd.Index(pd.to_datetime(dd.index)).to_period("W"))
            per = list(wk.groups.keys())
            today_w = pd.Timestamp(ds[-1]).to_period("W")
            prev = [p for p in per if p < today_w]
            if prev:
                g = dd.loc[wk.groups[prev[-1]]]
                X["wk_prev"] = (float(g["high"].max()), float(g["low"].min()))
        except Exception:
            pass
    return X


def base(X, side):
    """shared CE / PE base + day filter + don't-chase. → (ok, level, why)."""
    b, pb, day = X["b"], X["pb"], X["day"]
    if side == "CE":
        ok = pb["close"] <= X["pdh"] < b["close"] and b["close"] > b["open"] and X["ret60"] > CFG["ret60"]
        lvl = X["pdh"]
        far = (b["close"] - lvl) > CFG["far_atr"] * X["atr"]
        why = f"PDH {lvl:g} மேலே முதல் green close · 60m {X['ret60']:+.2f}%"
    else:
        earlier = (day["close"].iloc[:-1] < X["pdl"]).any()
        gap = day["open"].iloc[0] < X["pdl"]
        ok = pb["close"] >= X["pdl"] > b["close"] and b["close"] < b["open"] and not earlier and not gap and X["ret60"] < -CFG["ret60"]
        lvl = X["pdl"]
        far = (lvl - b["close"]) > CFG["far_atr"] * X["atr"]
        why = f"இன்றைய முதல் PDL {lvl:g} breakdown (red) · 60m {X['ret60']:+.2f}%"
    return bool(ok and not far), lvl, why


# ───────── the 21 setups: id → (side, market, name, fn(X) → (check, skip, v2)) ─────────
def _I01(X):
    b, a = X["b"], X["atr"]
    return _body(b) >= .65 and _pos(b) >= .8, (b["high"] - b["low"]) > 1.8 * a, b["close"] >= X["pdh"] + .15 * a


def _I02(X):
    b, a = X["b"], X["atr"]
    body = abs(b["close"] - b["open"])
    lw = min(b["open"], b["close"]) - b["low"]
    return _body(b) >= .70 and _pos(b) <= .15, body > 0 and lw > .15 * body, (X["pb"]["close"] - X["pdl"]) <= .6 * a


def _I06(X):
    o, b, a = X["or30"], X["b"], X["atr"]
    if len(o) < 3:
        return False, True, False
    h = float(o["high"].max())
    yr = X["yd"]["high"].max() - X["yd"]["low"].min()
    return abs(h - X["pdh"]) <= .25 * a and b["close"] > max(h, X["pdh"]), (h - o["low"].min()) > .8 * yr, b["close"] >= max(h, X["pdh"]) + .10 * a


def _I07(X):
    f, b, a = X["fh"], X["b"], X["atr"]
    if len(f) < 6:
        return False, True, False
    fl = float(f["low"].min())
    lv = min(fl, X["pdl"])
    d15 = X["d15"]
    v2 = len(d15) > 0 and _pos(d15.iloc[-1]) <= .35
    return b["close"] < lv <= X["pb"]["close"], abs(fl - X["pdl"]) > .4 * a, bool(v2)


def _I10(X):
    d5, b = X["d5"], X["b"]
    last7 = d5.iloc[-8:-1]
    rg = last7["high"] - last7["low"]
    p = d5.iloc[-2]
    prg = p["high"] - p["low"]
    return len(rg) == 7 and prg <= rg.min() and b["close"] < p["low"], prg <= 0, (b["high"] - b["low"]) >= 1.5 * prg


def _I11(X):
    d15, b, a = X["d15"], X["b"], X["atr"]
    if len(d15) < 25:
        return False, True, False
    e9, e21 = ema(d15["close"], 9), ema(d15["close"], 21)
    ck = e9.iloc[-1] > e21.iloc[-1] and e9.iloc[-1] > e9.iloc[-2] and e21.iloc[-1] > e21.iloc[-2]
    return ck, b["close"] > e9.iloc[-1] + 1.5 * a, b["close"] <= e21.iloc[-1] + 2 * a


def _I12(X):
    d15, b, a = X["d15"], X["b"], X["atr"]
    if len(d15) < 25:
        return False, True, False
    e9, e21 = ema(d15["close"], 9), ema(d15["close"], 21)
    ck = e9.iloc[-1] < e21.iloc[-1] and (e21.iloc[-1] - e9.iloc[-1]) > (e21.iloc[-2] - e9.iloc[-2])
    return ck, b["close"] < e9.iloc[-1] - 1.5 * a, e21.iloc[-1] < e21.iloc[-2]


def _I31(X):
    b, a, p2 = X["b"], X["atr"], X["ppdh"]
    if p2 is None:
        return False, True, False
    top = max(X["pdh"], p2)
    return abs(X["pdh"] - p2) <= .3 * a and b["close"] > top, X["pb"]["high"] > top, b["close"] >= top + .12 * a


def _I32(X):
    w, b, a = X.get("wk_prev"), X["b"], X["atr"]
    if not w:
        return False, True, False
    wl = w[1]
    lo = min(wl, X["pdl"])
    earlier = (X["day"]["close"].iloc[:-1] < wl).any()
    return abs(wl - X["pdl"]) <= .5 * a and b["close"] < lo, bool(earlier), b["close"] <= lo - .10 * a


def _S01(X):
    D, b, a = X["daily"], X["b"], X["atr"]
    if D is None or len(D) < 5:
        return False, True, False
    h5 = float(D["high"].iloc[-5:].max())
    rg = b["high"] - b["low"]
    uw = b["high"] - max(b["open"], b["close"])
    return b["close"] > h5 and _body(b) >= .60, h5 > X["pdh"] + .4 * a, rg > 0 and uw <= .15 * rg


def _S02(X):
    D, b, a = X["daily"], X["b"], X["atr"]
    if D is None or len(D) < 21:
        return False, True, False
    l20 = float(D["low"].iloc[-20:].min())
    gaps = (D["open"].iloc[-20:] / D["close"].shift().iloc[-20:] - 1).abs()
    return b["close"] < l20 and b["open"] > X["pdl"], bool((gaps > .2).any()), b["close"] <= l20 - .10 * a


def _S04(X):
    D, b, d5, a = X["daily"], X["b"], X["d5"], X["atr"]
    if D is None or len(D) < 11:
        return False, True, False
    rg = D["high"] - D["low"]
    y = D.iloc[-1]
    ck = rg.iloc[-1] < .6 * rg.iloc[-11:-1].mean() and _pos(b) >= .75
    six = d5.iloc[-7:-1]
    return ck, _pos(y) < .5, (six["high"].max() - six["low"].min()) <= 2 * a


def _S05(X):
    D, b, day, a = X["daily"], X["b"], X["day"], X["atr"]
    if D is None or len(D) < 2:
        return False, True, False
    y = D.iloc[-1]
    mid = (y["high"] + y["low"]) / 2
    red = y["close"] < y["open"] and _body(y) >= .6
    prev30 = day["close"].iloc[-7:-1]
    d15 = X["d15"]
    v2 = len(d15) >= 22 and d15["close"].iloc[-1] < ema(d15["close"], 21).iloc[-1]
    return bool(red and (prev30 <= mid).all()), (b["open"] - b["close"]) < .4 * a, bool(v2)


def _S06(X):
    d15, b, day = X["d15"], X["b"], X["day"]
    op = float(day["open"].iloc[0])
    e9 = ema(d15["close"], 9).iloc[-1] if len(d15) >= 10 else None
    ck = op <= X["pdc"] * (1 - .003) and b["close"] > X["pdh"] and e9 is not None and b["close"] > e9
    return bool(ck), op < X["pdl"], X["pb"]["close"] > X["pdc"]


def _S10(X):
    o, b, day = X["or30"], X["b"], X["day"]
    if len(o) < 3 or len(day) < 8:
        return False, True, False
    mid = (o["high"].max() + o["low"].min()) / 2
    yr_mid = (X["pdh"] + X["pdl"]) / 2
    ck = day["open"].iloc[0] > yr_mid and (day["close"].iloc[-6:] < mid).all()
    return bool(ck), not (b["close"] < o["low"].min()), bool((day["high"].iloc[-4:-1] < mid).all())


def _M01(X):
    b, a, p2 = X["b"], X["atr"], X["ppdh"]
    if p2 is None:
        return False, True, False
    top = max(X["pdh"], p2)
    return b["close"] > top and b["open"] < X["pdh"] and _body(b) >= .55, abs(X["pdh"] - p2) > .5 * a, (b["high"] - b["low"]) <= 1.6 * a


def _M03(X):
    d15, d5, b = X["d15"], X["d5"], X["b"]
    if len(d15) < 2:
        return False, True, False
    q = d15.iloc[-1]
    bodies = (d5["close"] - d5["open"]).abs()
    rg = b["high"] - b["low"]
    lw = min(b["open"], b["close"]) - b["low"]
    return _pos(q) <= .2 and b["close"] < q["low"], abs(b["close"] - b["open"]) <= bodies.iloc[-4:-1].mean(), rg > 0 and lw <= .15 * rg


def _M18(X):
    d5, b, a, pdl = X["d5"], X["b"], X["atr"], X["pdl"]
    f = d5.iloc[-5:-1]
    hs = list(f["high"])
    ck = all(hs[i] > hs[i + 1] for i in range(3)) and ((f["low"] >= pdl) & (f["low"] <= pdl + .6 * a)).all()
    return bool(ck), (f["high"].max() - f["low"].min()) > 2 * a, pdl - .35 * a <= b["close"] <= pdl - .15 * a


def _M25(X):
    d5, b, a, ds = X["d5"], X["b"], X["atr"], X["days"]
    if len(ds) < 7:
        return False, True, False
    R = [d5[d5.index.date == x]["high"].max() - d5[d5.index.date == x]["low"].min() for x in ds[-7:-1]]
    gap = abs(b["open"] - X["pb"]["close"])
    rg = b["high"] - b["low"]
    return R[-1] < .7 * float(np.median(R[:-1])) and _pos(b) >= .85, gap > .5 * a, .9 * a <= rg <= 1.6 * a


def _M26(X):
    d5, b, a = X["d5"], X["b"], X["atr"]
    c = d5["close"]
    r30 = (c.iloc[-1] / c.iloc[-7] - 1) * 100 if len(c) > 7 else 0
    ck = r30 <= -.6 and abs(b["close"] - b["open"]) >= .7 * a and b["low"] < d5["low"].iloc[-13:-1].min()
    return bool(ck), (b["high"] - b["low"]) > 2.2 * a, _pos(b) <= .2


def _M33(X):
    w, b, a, d15 = X.get("wk_prev"), X["b"], X["atr"], X["d15"]
    if not w or len(d15) < 22:
        return False, True, False
    top = max(w[0], X["pdh"])
    ck = b["close"] > top and ema(d15["close"], 9).iloc[-1] > ema(d15["close"], 21).iloc[-1]
    return bool(ck), (w[0] - X["pdh"]) > .6 * a, b["close"] >= top + .10 * a


SETUPS = {
    "I01": ("CE", "INDEX", "PDH body break", _I01), "I02": ("PE", "INDEX", "PDL pressure close", _I02),
    "I06": ("CE", "INDEX", "Opening range overlap", _I06), "I07": ("PE", "INDEX", "First-hour floor", _I07),
    "I10": ("PE", "INDEX", "Narrow bar failure", _I10), "I11": ("CE", "INDEX", "Rising EMA stack", _I11),
    "I12": ("PE", "INDEX", "Bearish EMA spread", _I12), "I31": ("CE", "INDEX", "Two-day ceiling", _I31),
    "I32": ("PE", "INDEX", "Weekly floor", _I32),
    "S01": ("CE", "STOCK", "Five-day high", _S01), "S02": ("PE", "STOCK", "Twenty-day low", _S02),
    "S04": ("CE", "STOCK", "Prior tight day", _S04), "S05": ("PE", "STOCK", "Prior distribution", _S05),
    "S06": ("CE", "STOCK", "Gap fill reversal", _S06), "S10": ("PE", "STOCK", "Opening midpoint loss", _S10),
    "M01": ("CE", "GOLD", "Gold two-session high", _M01), "M03": ("PE", "GOLD", "Gold lower close", _M03),
    "M18": ("PE", "CRUDEOIL", "Crude compression break", _M18), "M25": ("CE", "NATURALGAS", "Gas quiet session", _M25),
    "M26": ("PE", "NATURALGAS", "Gas momentum low", _M26), "M33": ("CE", "COPPER", "Copper weekly high", _M33),
}


def kind_of(sym):
    s = str(sym).upper()
    return "INDEX" if s in INDEX else ("MCX:" + ("GOLD" if s.startswith("GOLD") else "CRUDEOIL" if s.startswith("CRUDE") else
                                              "NATURALGAS" if s.startswith("NAT") else s)) if s in MCX else "STOCK"


def in_window(hm, mcx=False):
    if CFG["start"] <= hm <= CFG["last"]:
        return True
    return mcx and CFG["mcx_eve"][0] <= hm <= CFG["mcx_eve"][1]


def evaluate(sym, d5, daily=None):
    """→ one match per side at the last CLOSED 5-min bar: {side, ids, names, v2_ids, U, stop, D, why} (or [])."""
    X = context(d5, daily)
    if not X:
        return []
    k = kind_of(sym)
    hm = (d5.index[-1] + pd.Timedelta(minutes=5)).strftime("%H:%M")
    if not in_window(hm, k.startswith("MCX")):
        return []
    out = []
    for side in ("CE", "PE"):
        ok, lvl, bwhy = base(X, side)
        if not ok:
            continue
        ids, names, v2 = [], [], []
        for sid, (sd, mk, nm, fn) in SETUPS.items():
            if sd != side:
                continue
            if mk == "INDEX" and k != "INDEX" or mk == "STOCK" and k != "STOCK" or mk not in ("INDEX", "STOCK") and k != "MCX:" + mk:
                continue
            try:
                ck, sk, f2 = fn(X)
            except Exception:
                continue
            if ck and not sk:
                ids.append(sid)
                names.append(nm)
                if f2:
                    v2.append(sid)
        if not ids:
            continue
        d5_ = X["d5"]
        U, a = X["U"], X["atr"]
        stop = min(float(d5_["low"].iloc[-6:].min()), U - CFG["inv_atr"] * a) if side == "CE" else max(float(d5_["high"].iloc[-6:].max()), U + CFG["inv_atr"] * a)
        out.append({"side": side, "ids": ids, "names": names, "v2": v2, "U": round(U, 2), "stop": round(stop, 2), "D": round(abs(U - stop), 2),
                    "level": round(lvl, 2), "time": hm, "why": bwhy})
    if len(out) == 2:
        return []                                             # CE and PE at once → conflicting → skip (sheet §04)
    return out


def premium_plan(E, D, lot, delta=None):
    """sheet §3.14 baseline: R = min(0.45E, max(0.08E, |delta|·D)); T = 1.5R / 2R / 3R; owner caps: risk ≤ ₹2,500, lot cost ≤ ₹20,000."""
    E = float(E)
    R = min(CFG["r_max"] * E, max(CFG["r_min"] * E, abs(delta or CFG["delta"]) * float(D)))
    risk, cost = R * float(lot or 1), E * float(lot or 1)
    why = None
    if cost > CFG["cost_max"]:
        why = f"1 lot ₹{cost:,.0f} > ₹20,000"
    elif risk > CFG["risk_max"]:
        why = f"1 lot risk ₹{risk:,.0f} > ₹2,500"
    return {"entry": round(E, 2), "sl": round(E - R, 2), "targets": [round(E + k * R, 2) for k in CFG["t_r"]], "risk": round(risk), "cost": round(cost),
            "skip": why}


# ───────── Stock Options · CE buying · intraday (Chartink plan) ─────────
ST = {"day": None, "s": {}}          # per-symbol stage memory for today


def watchlist_ok(daily):
    """WATCHLIST: prev weekly close > weekly SMA20 · prev weekly RSI14 > 60 · prev daily close > EMA200 · EMA20 > EMA50 (daily)."""
    if daily is None or len(daily) < 210:
        return False, "daily data < 210 days"
    c = daily["close"]
    e20, e50, e200 = ema(c, 20).iloc[-1], ema(c, 50).iloc[-1], ema(c, 200).iloc[-1]
    w = daily.resample("W-FRI").agg({"close": "last"}).dropna()
    if len(w) < 22:
        return False, "weekly data short"
    wk = w.iloc[:-1] if pd.Timestamp(daily.index[-1]).weekday() < 4 else w
    sma = wk["close"].rolling(20).mean().iloc[-1]
    r = rsi(wk["close"]).iloc[-1]
    ok = wk["close"].iloc[-1] > sma and r > 60 and c.iloc[-1] > e200 and e20 > e50
    return bool(ok), f"weekly close {'>' if wk['close'].iloc[-1] > sma else '≤'} SMA20 · weekly RSI {r:.0f} · daily {'>' if c.iloc[-1] > e200 else '≤'} EMA200 · EMA20 {'>' if e20 > e50 else '≤'} EMA50"


def stock_ce_stage(sym, daily, d5, spot, nifty15_ok, day):
    """WATCHLIST → READY → CONFIRMED (15m) → RETEST (5m) → ENTRY (retest high break) · AVOID · (EXIT comes from call tracking)."""
    if ST["day"] != day:
        ST.update(day=day, s={})
    M = ST["s"].setdefault(sym, {"stage": "WATCHLIST"})
    ok, why = watchlist_ok(daily)
    if not ok:
        M.update(stage="—", why=why)
        return M
    pdh = float(daily["high"].iloc[-1])
    M.update(pdh=round(pdh, 2), why=why)
    if M.get("stage") in ("ENTRY", "AVOID"):
        return M
    if spot and spot < pdh * 0.995 and M["stage"] == "WATCHLIST":
        return M
    if M["stage"] == "WATCHLIST":
        M["stage"] = "READY"
    if d5 is None or len(d5) < 40:
        return M
    d15 = resample(d5, "15min")
    today15 = d15[d15.index.date == d5.index[-1].date()]
    if M["stage"] == "READY" and len(today15) >= 2:
        q, pq = today15.iloc[-1], today15.iloc[-2]
        dd5 = d5[d5.index.date == d5.index[-1].date()]
        vw = ((dd5["high"] + dd5["low"] + dd5["close"]) / 3 * dd5.get("volume", 1)).cumsum() / dd5.get("volume", pd.Series(1, index=dd5.index)).cumsum()
        r15 = rsi(d15["close"]).iloc[-1]
        v10 = d15["volume"].iloc[-11:-1].mean() if "volume" in d15.columns and len(d15) > 11 else None
        ck = (pq["close"] <= pdh < q["close"] and q["close"] > float(vw.iloc[-1]) and q["close"] > ema(d15["close"], 20).iloc[-1]
              and 60 < r15 < 75 and (v10 is None or q.get("volume", 0) > 1.8 * v10) and q["close"] > q["open"] and _body(q) > .65)
        if ck:
            M.update(stage="CONFIRMED", conf_at=str(d5.index[-1]), why=f"15m close {q['close']:g} > PDH {pdh:g} · VWAP · EMA20 · RSI {r15:.0f} · vol ×{(q.get('volume', 0) / v10) if v10 else 0:.1f}")
        return M
    if M["stage"] == "CONFIRMED":
        after = d5[d5.index > pd.Timestamp(M["conf_at"])]
        a = float(atr(d5).iloc[-2])
        for i, (t, b) in enumerate(after.iterrows()):
            if i >= 3:
                break
            if abs(b["low"] - pdh) <= .3 * a and b["close"] > pdh and b["close"] > b["open"]:
                M.update(stage="RETEST", rt_high=round(float(b["high"]), 2), rt_at=str(t), why=f"5m retest low {b['low']:g} ≈ PDH {pdh:g} · green close")
                break
        else:
            if len(after) >= 3:
                M.update(stage="AVOID", why="3 × 5m candles-க்குள் retest வரவில்லை → SKIP")
        if len(after) and after["close"].iloc[-1] < pdh:
            M.update(stage="AVOID", why="breakout தோல்வி — PDH கீழே close")
        return M
    if M["stage"] == "RETEST":
        if d5["close"].iloc[-1] < pdh:
            M.update(stage="AVOID", why="retest பிறகு PDH கீழே close")
        elif spot and spot > M["rt_high"] and nifty15_ok:
            M.update(stage="ENTRY", why=f"retest high {M['rt_high']:g} உடைந்தது · NIFTY 15m EMA20 மேலே")
        elif spot and spot > M["rt_high"]:
            M["why"] = "retest high உடைந்தது, ஆனா NIFTY 15m EMA20 கீழே — காத்திரு"
    return M
