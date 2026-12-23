"""Shared, read-only market observations for Rising and Spider."""
from itertools import zip_longest
from math import isfinite
import pandas as pd


def clock():
    return pd.Timestamp.now(tz="Asia/Kolkata").tz_localize(None).floor("s")


def recent(ts, now, limit=120):
    try:
        t = pd.Timestamp(ts)
        if t.tzinfo:
            t = t.tz_convert("Asia/Kolkata").tz_localize(None)
        return t.date() == now.date() and 0 <= (now - t).total_seconds() <= limit
    except (ValueError, TypeError, OverflowError):
        return False


def price(x):
    try:
        p = float(x)
        return p if p > 0 and isfinite(p) else 0.
    except (ValueError, TypeError, OverflowError):
        return 0.


def crashes(history, rows, now):
    """Percent below the last 180 s peak, or a large decline from the previous close."""
    out = []
    for row in rows:
        sym, p = row["symbol"], price(row["ltp"])
        if not p:
            continue
        h = [(t, v) for t, v in history.get(sym, []) if recent(t, now, 180)]
        peak = max([p] + [v for _, v in h])
        drop = (p / peak - 1) * 100
        history[sym] = (h + [(now, p)])[-50:]
        if row["pct"] <= -3 or drop <= -1:
            out.append(dict(row, drop=round(drop, 2)))
    return sorted(out, key=lambda r: (r["drop"], r["pct"]))


def atm(mv, options, day, cap=24):
    """Resolve nearest strikes locally. Alternate both sides before the overflow."""
    order = []
    for fall,rise in zip_longest(mv.get("crash",[])[:5],mv.get("surge",[])[:5]):
        if fall:
            order.append((fall,"PE"))
        if rise:
            order.append((rise,"CE"))
    for a, b in zip_longest(mv["up"], mv["dn"]):
        if a:
            order.append((a, "CE"))
        if b:
            order.append((b, "PE"))
    order.extend((r, "CE" if r["pct"] > 0 else "PE") for k in ("vs", "h52", "l52") for r in mv.get(k, [])[:3])
    out, seen = {}, set()
    for r, sd in order:
        sym = r["symbol"]
        if sym in seen or not price(r["ltp"]):
            continue
        seen.add(sym)
        rows = [o for o in options.get(sym, []) if len(o) >= 7 and o[4] == sd and str(o[2]) >= day
                and o[6] == "NFO" and o[0] and price(o[5]) and price(o[3])]
        if not rows:
            continue
        tk, contract, exp, strike, _, lot, ex = min(rows, key=lambda o: (str(o[2]), abs(float(o[3]) - float(r["ltp"]))))[:7]
        out[str(tk)] = dict(symbol=sym, token=str(tk), contract=contract, expiry=str(exp), strike=float(strike),
                            lot=int(lot), exch=ex, side=sd, sl=None, targets=[], mover=True,
                            source="📊 Market mover " + " ".join(mv["tags"].get(sym, [])[:3]))
        if len(out) >= cap:
            break
    return out


def batch(items, turn, limit=50):
    """Reserve capacity for open strategies, both MCX sides and index/mover strikes.
    The final rotating slice covers the whole pool, even under sustained load.
    """
    if limit<=0:
        return []
    if len(items)<=limit:
        return list(items)
    keys=list(items)
    def take(group, size):
        if not group or not size:
            return []
        pos=(turn*size)%len(group)
        return (group[pos:]+group[:pos])[:size]
    live=[k for k,v in items.items() if v.get("priority") or v.get("quote_only")]
    com=[k for k,v in items.items() if v.get("mcx_watch")]
    leaders=[k for k,v in items.items() if v.get("mover") or "Index ATM" in str(v.get("source"))]
    reserve=take(live,limit*3//10)+take(com,limit*3//10)+take(leaders,limit//5)
    reserve=list(dict.fromkeys(reserve))
    start=turn*max(1,limit-len(reserve))%len(keys)
    return list(dict.fromkeys(reserve+keys[start:]+keys[:start]))[:limit]


def closed(df, now):
    """Angel five-minute bars use opening timestamps in IST."""
    if df is None or len(df) < 40 or not isinstance(df.index, pd.DatetimeIndex):
        return None
    if df.index.tz is not None:
        df = df.copy()
        df.index = df.index.tz_convert("Asia/Kolkata").tz_localize(None)
    last = now.floor("5min") - pd.Timedelta(minutes=5)
    df = df.loc[df.index <= last]
    if len(df) < 40 or not df.index.is_monotonic_increasing or df.index.has_duplicates or df.index[-1] != last:
        return None
    return df


def sync_silver(d, calls, tri, day):
    states = {(src, c.get("id")): c.get("status") for src, rows in (("calls", calls), ("trident", tri))
              for c in rows if c.get("date") == day and c.get("id")}
    changed = False
    for r in d.get("spider_silver") or []:
        status = states.get((r.get("src"), r.get("id")))
        if r.get("date") == day and status and r.get("status") != status:
            r["status"] = status
            changed = True
    return changed

# Shared immutable copies, by underlying and last CLOSED five-minute slot.
from threading import Lock
from collections import OrderedDict
_FRAMES = OrderedDict()
_LOCK = Lock()


def remember(sym, df, now):
    ready = closed(df,now)
    if ready is None or not all(c in ready for c in ("open","high","low","close","volume")):
        return False
    part = ready.tail(300).copy()
    with _LOCK:
        if sym in _FRAMES and _FRAMES[sym].index[-1] > part.index[-1]:
            return False
        _FRAMES[sym] = part
        _FRAMES.move_to_end(sym)
        while len(_FRAMES)>140:
            _FRAMES.popitem(last=False)
    return True


def frame(sym,now):
    with _LOCK:
        df = _FRAMES.get(sym)
    if df is None or df.index[-1]!=now.floor("5min")-pd.Timedelta(minutes=5):
        return None
    return df.copy()


def intraday(ag, sym, ex, tk, start, end):
    cached = frame(sym,end)
    if cached is not None:
        part = cached.loc[cached.index>=start]
        last = end.floor("5min")-pd.Timedelta(minutes=5)
        if not part.empty and part.index.equals(pd.date_range(start,last,freq="5min")):
            return part
    df = ag.candles(ex,tk,"FIVE_MINUTE",start,end)
    if df is None or df.empty:
        return pd.DataFrame()
    df = df.loc[df.index + pd.Timedelta(minutes=5)<=end]
    if (df.empty or df.index.has_duplicates or not df.index.is_monotonic_increasing or
        df.index[-1] != end.floor("5min")-pd.Timedelta(minutes=5)):
        return pd.DataFrame()
    return df
