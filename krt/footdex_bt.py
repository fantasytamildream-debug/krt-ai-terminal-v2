"""FOOTDEX backtest + forward paper statistics (v246). No fake results.

What CAN be tested historically with Angel data
- Angel gives historical 1-minute OHLCV candles for the CURRENT futures contract (about the last 30 days per request).
- No historical bid × ask / tick data and no candles for expired option contracts.

So the historical test is a VOLUME-PROFILE + PRICE + VOLUME test of strategies A / B / C on futures:
- previous-day profile built from 1-minute candles (volume spread over each candle's high–low) — known BEFORE the day starts;
- 5-minute bars, decisions only on COMPLETED bars, entry at the NEXT bar's open + slippage (execution delay), no look-ahead;
- order-flow conditions (delta, imbalance) cannot be checked → the historical rule set is labelled "VP-only";
- SL beyond the signal bar, targets 2R / 3R / 4R in futures points, time exit 15:15 (MCX 23:15);
- costs = round-trip charges + slippage in points (configurable); same-bar SL and target → counted as SL (conservative);
- days split 70 % in-sample / 30 % out-of-sample (chronological). Live paper results are kept separately.
- Premium 2X / 3X / 4X cannot be tested historically (expired option candles unavailable) → INSUFFICIENT DATA there;
  forward paper trades record the peak premium after entry, so 2X / 3X / 4X hit rates come from paper trades only.
"""
from __future__ import annotations

import math
import statistics
import threading
import time
from collections import Counter, defaultdict

from krt import footdex as F

MIN_N = 30
RUN = {}          # symbol → status / result
LOCK = threading.Lock()
COST = dict(charges_pct=.0003, slip_ticks=1)


def metrics(trades, n_cap=1000):
    tr = trades[-n_cap:]
    n = len(tr)
    if not n:
        return dict(n=0, status="INSUFFICIENT DATA", sample=0)
    R = [t["r"] for t in tr]
    w = [x for x in R if x > 0.05]
    l = [x for x in R if x < -0.05]
    be = n - len(w) - len(l)
    eq = hi = dd = 0
    streak = worst = 0
    for x in R:
        eq += x
        hi = max(hi, eq)
        dd = max(dd, hi - eq)
        streak = streak + 1 if x < -0.05 else 0
        worst = max(worst, streak)
    out = dict(n=n, wins=len(w), losses=len(l), breakeven=be, win_pct=round(100 * len(w) / n, 1),
               t1=round(100 * sum(t["t1"] for t in tr) / n, 1), t2=round(100 * sum(t["t2"] for t in tr) / n, 1),
               t3=round(100 * sum(t["t3"] for t in tr) / n, 1), sl=round(100 * sum(t["sl_hit"] for t in tr) / n, 1),
               avg_win_r=round(statistics.mean(w), 2) if w else None, avg_loss_r=round(statistics.mean(l), 2) if l else None,
               pf=round(sum(w) / -sum(l), 2) if l else None, max_dd_r=round(dd, 2), max_losing_streak=worst,
               net_r=round(sum(R), 2), ev_r=round(sum(R) / n, 3),
               net_pts=round(sum(t["pts"] for t in tr), 2), status="OK" if n >= MIN_N else "INSUFFICIENT DATA", sample=n)
    return out


def _profile(rows, w):
    hist = Counter()
    for r in rows:
        lo, hi, v = r["l"], r["h"], r["v"]
        if v <= 0 or not hi >= lo > 0:
            continue
        ks = range(math.floor(lo / w + 1e-7), math.floor(hi / w + 1e-7) + 1)
        for k in ks:
            hist[k] += v / len(ks)
    return F.profile(hist, w)


def simulate(df, symbol, width, exch="NFO", lot=1):
    """df: 1-minute futures candles (index = IST timestamps). Returns trades with no look-ahead."""
    days = defaultdict(list)
    for ix, r in df.iterrows():
        days[ix.date()].append(dict(t=ix, o=float(r["open"]), h=float(r["high"]), l=float(r["low"]), c=float(r["close"]), v=float(r.get("volume") or 0)))
    order = sorted(days)
    stop = "23:15" if exch == "MCX" else "15:15"
    trades = []
    for i in range(1, len(order)):
        prev = _profile(days[order[i - 1]], width)              # known before today's open
        if not prev:
            continue
        mins = days[order[i]]
        bars = []
        for j in range(0, len(mins), 5):
            seg = mins[j:j + 5]
            if len(seg) < 5:
                break
            bars.append(dict(t=seg[0]["t"], o=seg[0]["o"], h=max(x["h"] for x in seg), l=min(x["l"] for x in seg), c=seg[-1]["c"], v=sum(x["v"] for x in seg)))
        rej, brk, pos = None, None, None
        for k in range(2, len(bars) - 1):
            b, p = bars[k], bars[k - 1]
            if b["t"].strftime("%H:%M") >= stop:
                break
            vols = [x["v"] for x in bars[max(0, k - 12):k]]
            med = statistics.median(vols) if len(vols) >= 4 else 0
            sig = None
            rng = max(width, b["h"] - b["l"])
            if rej and k - rej["k"] <= 3 and ((b["c"] > rej["h"]) if rej["side"] == "CE" else (b["c"] < rej["l"])):
                sig = ("A · POC Bounce", rej["side"], (rej["l"] - width) if rej["side"] == "CE" else (rej["h"] + width))
                rej = None
            if not sig and b["l"] <= prev["poc"] + width and b["h"] >= prev["poc"] - width:
                if b["c"] >= prev["poc"] + width and (b["c"] - b["l"]) / rng >= .5:
                    rej = dict(side="CE", h=b["h"], l=b["l"], k=k)
                elif b["c"] <= prev["poc"] - width and (b["h"] - b["c"]) / rng >= .5:
                    rej = dict(side="PE", h=b["h"], l=b["l"], k=k)
            if not sig and b["h"] > prev["vah"] and prev["val"] < b["c"] < prev["vah"]:
                sig = ("B · Value Area Reversal", "PE", b["h"] + width)
            if not sig and b["l"] < prev["val"] and prev["val"] < b["c"] < prev["vah"]:
                sig = ("B · Value Area Reversal", "CE", b["l"] - width)
            if not sig:
                if brk and k - brk["k"] <= 6:
                    L, d = brk["L"], 1 if brk["side"] == "CE" else -1
                    if (b["c"] - L) * d < 0:
                        brk = None
                    elif ((b["l"] <= L + width) if d > 0 else (b["h"] >= L - width)) and (b["c"] - L) * d > 0 and (not med or b["v"] >= med):
                        sig = ("C · Breakout and Retest", brk["side"], (L - 2 * width) if d > 0 else (L + 2 * width))
                        brk = None
                elif p["c"] > prev["vah"] and b["c"] > prev["vah"]:
                    brk = dict(side="CE", L=prev["vah"], k=k)
                elif p["c"] < prev["val"] and b["c"] < prev["val"]:
                    brk = dict(side="PE", L=prev["val"], k=k)
            if not sig:
                continue
            name, side, sl = sig
            d = 1 if side == "CE" else -1
            nx = bars[k + 1]                                       # execution delay: next bar open
            slip = COST["slip_ticks"] * 0.05 * (1 if exch != "MCX" else 1)
            entry = nx["o"] + d * slip
            risk = (entry - sl) * d
            if risk <= width / 2:
                continue
            tg = [entry + d * m * risk for m in (2, 3, 4)]
            hit, out_px, sl_hit, why = [False, False, False], None, False, "TIME"
            for x in bars[k + 1:]:
                if x["t"].strftime("%H:%M") >= stop:
                    out_px = x["o"]
                    break
                if (x["l"] <= sl) if d > 0 else (x["h"] >= sl):
                    out_px, sl_hit, why = sl - d * slip, True, "SL"
                    break
                for m in range(3):
                    if (x["h"] >= tg[m]) if d > 0 else (x["l"] <= tg[m]):
                        hit[m] = True
                if hit[2]:
                    out_px, why = tg[2], "T3"
                    break
            if out_px is None:
                out_px = bars[-1]["c"]
            cost = entry * COST["charges_pct"]
            pts = (out_px - entry) * d - cost
            trades.append(dict(day=order[i].isoformat(), t=str(b["t"]), strategy=name, side=side, entry=round(entry, 2), sl=round(sl, 2),
                               exit=round(out_px, 2), pts=round(pts, 2), r=round(pts / risk, 3), t1=hit[0], t2=hit[1], t3=hit[2], sl_hit=sl_hit,
                               why=why, symbol=symbol, rupees_1lot=round(pts * lot, 2)))
    return trades, order


def run(engine, symbol, days=30):
    """Background job for the selected symbol. Uses one KRT candle fetch per ≤5 days, cached by KRT."""
    import pandas as pd
    with LOCK:
        if RUN.get(symbol, {}).get("status") == "RUNNING":
            return RUN[symbol]
        RUN[symbol] = dict(status="RUNNING", started=time.time())
    try:
        tape = engine.tapes.get(symbol)
        fut = next((c for c in engine.catalog.values() if c.symbol == symbol and c.side == "FUT"), None) if not tape else tape.contract
        if not fut or not engine.candles:
            raise RuntimeError("futures contract / Angel candles not available (open the symbol during market hours first)")
        width = tape.width if tape else max(.05, F.up((engine.quotes.get(fut.key).ltp if engine.quotes.get(fut.key) else 100) * .00012, .05))
        end = pd.Timestamp(F.clock(time.time()).replace(tzinfo=None)).floor("min")
        frames = []
        for k in range(0, days, 5):
            e = end - pd.Timedelta(days=k)
            s = e - pd.Timedelta(days=5)
            try:
                df = engine.candles(fut.exchange, fut.token, "ONE_MINUTE", s, e)
            except Exception:
                df = None
            if df is not None and len(df):
                frames.append(df)
            time.sleep(1.2)
        if not frames:
            raise RuntimeError("Angel returned no historical candles (candle lane paused or contract too new)")
        df = pd.concat(frames)
        df = df[~df.index.duplicated()].sort_index()
        df = df[[ix.date().isoformat() < engine.today for ix in df.index]]
        lot = next((c.lot for c in engine.catalog.values() if c.symbol == symbol and c.side != "FUT"), 1)
        trades, order = simulate(df, symbol, width, fut.exchange, lot)
        cut = order[int(len(order) * .7)].isoformat() if len(order) >= 4 else "9999"
        ins = [t for t in trades if t["day"] < cut]
        oos = [t for t in trades if t["day"] >= cut]
        by = defaultdict(list)
        for t in trades:
            by[t["strategy"]].append(t)
        res = dict(status="DONE", symbol=symbol, finished=time.time(), days=len(order), candles=len(df), width=width,
                   rule_set="VP-only (futures candles) — delta / imbalance not available historically",
                   in_sample=metrics(ins), out_sample=metrics(oos), all=metrics(trades),
                   strategies={k: metrics(v) for k, v in by.items()}, split_day=cut,
                   premium_multiples=dict(status="INSUFFICIENT DATA", why="expired option candles are not available from Angel — see live paper 2X/3X/4X"),
                   timeframes={"5 Min": metrics(trades)}, trades=trades[-60:], costs=COST)
    except Exception as exc:
        res = dict(status="ERROR", symbol=symbol, msg=str(exc)[:200])
    with LOCK:
        RUN[symbol] = res
    return res


def start(engine, symbol):
    with LOCK:
        if RUN.get(symbol, {}).get("status") == "RUNNING":
            return RUN[symbol]
    threading.Thread(target=run, args=(engine, symbol), name="FOOTDEX-backtest", daemon=True).start()
    return dict(status="RUNNING", symbol=symbol)


def paper_stats(rows):
    """Forward paper results from the FOOTDEX ledger (real paper fills only). 2X/3X/4X from the recorded peak premium."""
    done = [r for r in rows if r.get("status") == "CLOSED" and r.get("entered")]
    def m(rs):
        n = len(rs)
        if not n:
            return dict(n=0, status="INSUFFICIENT DATA", sample=0)
        nets = [r.get("net") or 0 for r in rs]
        w = [x for x in nets if x > 0]
        l = [x for x in nets if x < 0]
        eq = hi = dd = streak = worst = 0
        for x in nets:
            eq += x; hi = max(hi, eq); dd = max(dd, hi - eq)
            streak = streak + 1 if x < 0 else 0
            worst = max(worst, streak)
        pk = lambda r, k: bool(r.get("peak") and r.get("entry") and r["peak"] >= k * r["entry"])
        tg = lambda r, i: bool(r.get("peak") and len(r.get("targets") or []) > i and r["peak"] >= r["targets"][i])
        return dict(n=n, wins=len(w), losses=len(l), breakeven=n - len(w) - len(l), win_pct=round(100 * len(w) / n, 1),
                    t1=round(100 * sum(tg(r, 0) for r in rs) / n, 1), t2=round(100 * sum(tg(r, 1) for r in rs) / n, 1),
                    t3=round(100 * sum(tg(r, 2) for r in rs) / n, 1),
                    sl=round(100 * sum(1 for r in rs if str(r.get("reason", "")).endswith("SL")) / n, 1),
                    x2=round(100 * sum(pk(r, 2) for r in rs) / n, 1), x3=round(100 * sum(pk(r, 3) for r in rs) / n, 1),
                    x4=round(100 * sum(pk(r, 4) for r in rs) / n, 1),
                    avg_win=round(statistics.mean(w), 2) if w else None, avg_loss=round(statistics.mean(l), 2) if l else None,
                    pf=round(sum(w) / -sum(l), 2) if l else None, max_dd=round(dd, 2), max_losing_streak=worst,
                    net=round(sum(nets), 2), ev=round(sum(nets) / n, 2), status="OK" if n >= MIN_N else "INSUFFICIENT DATA", sample=n)
    by_s, by_i = defaultdict(list), defaultdict(list)
    for r in done:
        by_s[r.get("strategy") or r.get("setup") or "FOOTDEX Core"].append(r)
        by_i[r.get("symbol")].append(r)
    by_g = defaultdict(list)
    for r in done:
        by_g[r.get("fp_gate") or "before gate"].append(r)
    return dict(all=m(done), strategies={k: m(v) for k, v in by_s.items()}, instruments={k: m(v) for k, v in by_i.items()},
                gate={k: m(v) for k, v in by_g.items()},
                note="Net ₹ after the assumed ₹60 round-trip costs and 1-tick slippage per side (paper fills on the live bid/ask).")
