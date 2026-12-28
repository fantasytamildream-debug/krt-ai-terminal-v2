"""v253 FOOTDEX reach odds — "after a break like this, how often did price reach T1 / T2 / T3?"

Event (both directions): a 5-min candle CLOSES beyond the high (low) of the previous 12 candles (1 hour) with volume ≥ 1.3×
the 20-candle median. R = ATR(14) of 5-min candles at that moment. Entry = that close. Forward 24 candles (2 h, same day):
T1 = 1R, T2 = 2R, T3 = 3R reached before −1R stop (a candle touching both counts as the stop — conservative).

Data: Angel One 5-min candles of the futures (~20 trading days, fetched at most once per 30 min per symbol, never while the
candle lane is busy) + today's FOOTDEX live 5-min bars. % = what happened in that history — NOT a promise.
"""
import math
import statistics
import time

_C = {}             # sym → (t, result)
_FAIL = {}          # sym → t of last failed fetch
MIN_N = 8


def _atr(rows, i, n=14):
    trs = []
    for j in range(max(1, i - n + 1), i + 1):
        h, l, pc = rows[j][2], rows[j][3], rows[j - 1][4]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    return sum(trs) / len(trs) if trs else 0


def study(rows, look=12, fwd=24, vmin=1.3):
    """rows: [t_ist, o, h, l, c, v] 5-min, ascending. → {"UP": {...}, "DN": {...}}"""
    out = {s: dict(n=0, hit=[0, 0, 0], stop=0) for s in ("UP", "DN")}
    for i in range(max(look, 20), len(rows) - 1):
        day = rows[i][0] // 86400
        prev = rows[i - look:i]
        if any(p[0] // 86400 != day for p in prev):
            continue                                       # the hour before must be the same session
        med = statistics.median([p[5] for p in rows[i - 20:i]]) or 0
        c, v = rows[i][4], rows[i][5]
        if not med or v < vmin * med:
            continue
        hi, lo = max(p[2] for p in prev), min(p[3] for p in prev)
        side = "UP" if c > hi and rows[i - 1][4] <= hi else "DN" if c < lo and rows[i - 1][4] >= lo else None
        if not side:
            continue
        R = _atr(rows, i)
        if not R or not math.isfinite(R):
            continue
        d = 1 if side == "UP" else -1
        st = out[side]
        st["n"] += 1
        best, stopped = 0.0, False
        for j in range(i + 1, min(len(rows), i + 1 + fwd)):
            if rows[j][0] // 86400 != day:
                break
            fav = (rows[j][2] - c) if d > 0 else (c - rows[j][3])
            adv = (c - rows[j][3]) if d > 0 else (rows[j][2] - c)
            if adv >= R:
                stopped = True
                break
            best = max(best, fav / R)
        for k in range(3):
            st["hit"][k] += best >= k + 1
        st["stop"] += stopped
    res = {}
    for s, st in out.items():
        n = st["n"]
        res[s] = dict(n=n, enough=n >= MIN_N, stop=round(100 * st["stop"] / n) if n else None,
                      p=[round(100 * h / n) if n else None for h in st["hit"]])
    return res


def _rows(engine, sym, now):
    from krt import footdex_pro as FP
    import pandas as pd
    rows, src = [], []
    fc = FP.fut_contract(engine, sym)
    if fc and engine.candles and now - _FAIL.get(sym, 0) > 600:
        try:
            end = pd.Timestamp(FP.F.clock(now).replace(tzinfo=None)).floor("min")
            df = engine.candles(fc["exch"], fc["token"], "FIVE_MINUTE", end - pd.Timedelta(days=28), end)
        except Exception:
            df = None
        if df is not None and len(df):
            for ix, r in df.iterrows():
                t = int(pd.Timestamp(ix).tz_localize("UTC").timestamp())
                rows.append([t, float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"]), float(r.get("volume") or 0)])
            src.append("Angel 5-min ~20 days")
        else:
            _FAIL[sym] = now
    if not rows:                                           # cached chart rows (no new Angel call)
        g = FP._CH_GOOD.get((sym, "5"))
        if g:
            rows = [list(x) for x in g[1]]
            src.append("Angel 5-min (chart cache)")
    tape = engine.tapes.get(sym)
    if tape:                                               # + today's completed FOOTDEX bars not in Angel rows
        last = rows[-1][0] if rows else 0
        add = [[int(b.start + 19800), b.o, b.h, b.l, b.c, b.total] for b in FP.five(tape, 80) if b.start + 19800 > last]
        if add:
            rows += add
            src.append("FOOTDEX live bars today")
    rows.sort(key=lambda r: r[0])
    return rows, " + ".join(src) or "no data"


def odds(engine, sym, now=None):
    now = now or time.time()
    hit = _C.get(sym)
    if hit and now - hit[0] < 1800:
        return hit[1]
    rows, src = _rows(engine, sym, now)
    res = study(rows) if len(rows) >= 40 else {"UP": dict(n=0, enough=False, p=[None] * 3, stop=None),
                                               "DN": dict(n=0, enough=False, p=[None] * 3, stop=None)}
    res.update(src=src, bars=len(rows), days=len({r[0] // 86400 for r in rows}),
               rule="5-min close beyond the last 1-hour high/low with ≥1.3× volume → T1/T2/T3 = 1R/2R/3R (R = ATR 14) within 2 h, "
                    "before −1R. % = past frequency, not a promise.")
    _C[sym] = (now, res)
    return res
