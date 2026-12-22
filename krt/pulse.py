"""Short live market windows shared by all browser sessions. Quotes in, observations out."""
from collections import deque
from threading import Lock
from math import isfinite
import pandas as pd
from .fastfeed import price


def feed_time(q, now, limit=45):
    raw = q.get("exchFeedTime") or q.get("exchTradeTime")
    if not raw:
        return None
    try:
        ts = pd.to_datetime(raw, dayfirst=not str(raw)[:4].isdigit(), errors="coerce")
        if ts.tzinfo:
            ts = ts.tz_convert("Asia/Kolkata").tz_localize(None)
        if ts.date() == now.date() and -2 <= (now-ts).total_seconds() <= limit:
            return ts.floor("s")
    except (TypeError, ValueError, OverflowError):
        pass
    return None


def pct(q, p):
    try:
        change = float(q.get("percentChange"))
        if isfinite(change) and change > -100:
            return change
    except (ValueError,TypeError):
        pass
    close = price(q.get("close"))
    return (p/close-1)*100 if close else None


class Pulse:
    def __init__(self):
        self.lock = Lock()
        self.universe = ()
        self.pos = 0
        self.reset(None)

    def reset(self, day):
        self.day = day
        self.stocks, self.tape, self.hot, self.notified = {}, {}, {}, {}
        self.events = deque(maxlen=50)
        self.names = {}
        self.universe = ()
        self.pos = 0

    def _day(self, now):
        if self.day is None or now.date()>self.day:
            self.reset(now.date())
        return now.date()==self.day

    def install(self, inst, names, now):
        tokens = {str(inst["eq"][n]):n for n in names if inst["eq"].get(n)}
        with self.lock:
            if self._day(now):
                self.names = tokens
                self.universe = tuple(tokens)

    def fill(self, req, now):
        """Use empty slots in the existing index ticker batch, never another request."""
        with self.lock:
            if not self._day(now) or not self.universe:
                return {}
            occupied = {str(t) for ts in req.values() for t in ts}
            room = max(0,50-sum(len(ts) for ts in req.values()))
            out = {}
            for _ in range(len(self.universe)):
                if len(out)>=room:
                    break
                token = self.universe[self.pos % len(self.universe)]
                self.pos = (self.pos + 1) % len(self.universe)
                if token not in occupied:
                    out[token] = self.names[token]
            if out:
                req.setdefault("NSE",[]).extend(out)
            return out

    def ingest(self, quotes, now, mapping=None):
        with self.lock:
            if not self._day(now):
                return
            mapping = mapping if mapping is not None else self.names
        if now.weekday()>=5 or not "09:15" <= now.strftime("%H:%M") < "15:30":
            return
        fresh, times = [], {}
        for tk, sym in mapping.items():
            q = quotes.get(tk) or {}
            p = price(q.get("ltp"))
            if not p or q.get("exchange") not in (None,"NSE") or str(q.get("symbolToken",tk))!=tk:
                continue
            key = str(q.get("exchFeedTime") or q.get("exchTradeTime"))
            if key not in times:
                times[key] = feed_time(q,now,35)
            stamp, diff = times[key], pct(q,p)
            if stamp is None or diff is None or stamp.strftime("%H:%M")<"09:15":
                continue
            fresh.append((sym,stamp,p,diff,q))
        with self.lock:
            if not self._day(now):
                return
            for sym,stamp,p,diff,q in fresh:
                old = self.stocks.get(sym)
                if old and stamp<=old[0]:
                    continue
                ticks = self.tape.setdefault(sym,deque(maxlen=190))
                while ticks and (stamp-ticks[0][0]).total_seconds()>180:
                    ticks.popleft()
                ticks.append((stamp,p))
                drop = min(0.,100*(p/max(v for _,v in ticks)-1))
                jump = max(0.,100*(p/min(v for _,v in ticks)-1))
                row = dict(symbol=sym,ltp=p,pct=round(diff,3),drop=round(drop,3),jump=round(jump,3),
                           stamp=str(stamp)[11:19],high=price(q.get("high")),low=price(q.get("low")),
                           vwap=price(q.get("avgPrice")))
                self.stocks[sym] = (stamp,row)
                # A sudden reversal is more recent information than a move since the open.
                state = "CRASH" if drop<=-1+1e-9 else "SURGE" if jump>=1-1e-9 else (
                    "CRASH" if diff<=-3 else "SURGE" if diff>=3 else "")
                if drop<=-1 and jump>=1 and old:
                    state = "CRASH" if p<old[1]["ltp"] else "SURGE" if p>old[1]["ltp"] else self.hot.get(sym,state)
                if state and state!=self.hot.get(sym):
                    last = self.notified.get((sym,state))
                    if not last or (stamp-last).total_seconds()>=180:
                        self.notified[sym,state] = stamp
                        self.events.appendleft((stamp,dict(row,kind=state,id=f"{stamp}|{sym}|{state}")))
                self.hot[sym] = state

    def view(self, now):
        with self.lock:
            if self.day!=now.date() or not "09:15"<=now.strftime("%H:%M")<"15:30":
                return {},[]
            rows = {s:dict(r,trend=self.hot.get(s)) for s,(ts,r) in self.stocks.items()
                    if -2<=(now-ts).total_seconds()<=35}
            events = [dict(e) for t,e in self.events if -2<=(now-t).total_seconds()<=75 and e["symbol"] in rows
                      and rows[e["symbol"]]["trend"]==e["kind"]]
            return rows,events


LIVE = Pulse()


def options(watched, observed, movers, now):
    """Expose price-only candidates separately from confirmed or simulated entries."""
    tags = movers.get("tags") or {}
    out = []
    for row in list(watched.values()):
        sym = row.get("symbol")
        if not row.get("mover") or sym not in tags or not row.get("token"):
            continue
        if row.get("date")!=str(now.date()) or str(row.get("expiry") or "")<str(now.date()):
            continue
        p = observed(row.get("exch"),row["token"])
        if not p or row.get("ltp")!=p:
            continue
        side = row.get("side")
        labels = tags[sym]
        if not any((side=="PE" and (k=="CRASH" or k.startswith("L"))) or
                   (side=="CE" and (k=="SURGE" or k.startswith("G"))) for k in labels):
            continue
        out.append(dict(symbol=sym,side=side,strike=row.get("strike"),exch=row.get("exch"),token=row["token"],
                        expiry=row.get("expiry"),source=" · ".join(labels[:3]),ltp=p,time=row.get("seen_at"),
                        chg3m=row.get("premium_move"),preview=True,why=["ATM premium · chart pending"],
                        urgent=bool({"CRASH","SURGE"}.intersection(labels))))
    return sorted(out,key=lambda x:(x["urgent"],x["chg3m"] or 0),reverse=True)[:24]
