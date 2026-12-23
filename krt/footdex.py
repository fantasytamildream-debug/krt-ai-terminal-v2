"""FOOTDEX Volume Profile | built into KRT v242 | paper only.
No order endpoints or private keys in this module. One Angel SmartStream (snap quote) connection.

v242 changes (KRT integration):
- Flow mode "estimate" (default, FOOTDEX_FLOW=strict for the old behaviour): Angel snap quote gives only the
  LAST trade size per tick, so the strict mode classified a few % of real volume and never reached the 60 %
  coverage rule → no signal ever. Estimate mode puts the whole volume change of each tick at that tick's price,
  side by the quote rule (>= previous ask = buy, <= previous bid = sell) or else the tick rule. Every bar is
  labelled ESTIMATED — this is an estimated footprint, not exchange trade-by-trade data.
- Stock futures come from the KRT master "sfut" (index futures from "fut", MCX from "mcx_fut").
- A feed reconnect keeps the day's profile (the gap minute is marked bad) instead of starting from zero.
- Live option / futures prices are shared with KRT (fresher Rising cards), and a confirmed / active FOOTDEX
  setup is shown in Rising NOW with its rating (score / 10).
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import json
import math
import os
import re
import sqlite3
import statistics
import struct
import threading
import time
from collections import Counter, defaultdict, deque
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
EX = {"NFO": 2, "BFO": 4, "MCX": 5}
IDX = {"NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX"}
DEFAULTS = "NIFTY,BANKNIFTY,FINNIFTY,SENSEX,RELIANCE,SBIN,ASHOKLEY,HDFCBANK,GOLD,SILVER,CRUDEOIL,NATURALGAS,COPPER"
STREAM = "wss://smartapisocket.angelone.in/smart-stream"


@dataclass(frozen=True)
class Settings:
    coverage: float = .60
    min_prints: int = 30
    min_volume: int = 10
    ratio: float = 3
    stack: int = 3
    stale: float = 5
    gap: float = 30
    spread: float = .018
    risk: float = 2500
    capital: float = 12000
    daily_loss: float = 2500
    daily_entries: int = 3
    cooldown: int = 900
    expiry: int = 120
    costs: float = 60
    slippage: int = 1
    target: int = 1
    verified_only: bool = False
    mcx_stop: int = 23*60+15
    flow: str = "estimate"
    chase: float = .004              # v242: entry ceiling = max(2 ticks, 0.4 % over trigger) — options jump several ticks a second

    def __post_init__(self):
        if self.flow not in ("estimate", "strict"):
            raise ValueError("FOOTDEX_FLOW must be estimate or strict")
        if not all(math.isfinite(v) and v >= 0 for v in asdict(self).values() if not isinstance(v, str)):
            raise ValueError("Invalid FOOTDEX risk or data settings")
        if not (.1 <= self.coverage <= 1 and 0 < self.spread < 1 and self.ratio > 1 and
                self.stack >= 2 and self.min_volume and self.min_prints and self.stale and
                self.gap >= self.stale and self.target in (1, 2, 3) and self.mcx_stop < 1440):
            raise ValueError("Invalid FOOTDEX thresholds")

    @classmethod
    def env(cls):
        out = {}
        for k, default in asdict(cls()).items():
            val = os.getenv("FOOTDEX_"+k.upper())
            if val is not None:
                out[k] = bool(int(val)) if type(default) is bool else (val.strip().lower() if type(default) is str else type(default)(val))
        return cls(**out)


def clock(t):
    return dt.datetime.fromtimestamp(t, IST)


def day(t):
    return clock(t).date().isoformat()


def stamp(t):
    return clock(t).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3] if t else ""


def market(t, ex, cfg):
    z = clock(t)
    m = z.hour*60+z.minute
    start, stop = (540, cfg.mcx_stop) if ex == "MCX" else (555, 915)
    if z.weekday() >= 5 or not start <= m < stop+15:
        return "CLOSED"
    return "EXIT" if m >= stop else ("MANAGE" if m >= stop-5 else "OPEN")


def positive(x):
    return isinstance(x, (float, int)) and math.isfinite(x) and x > 0


def price(x):
    return round(x, 2)


def up(x, step):
    return price(math.ceil(x/step - 1e-8)*step)


def down(x, step):
    return price(math.floor(x/step + 1e-8)*step)


@dataclass(frozen=True)
class Contract:
    symbol: str
    exchange: str
    token: str
    contract: str
    expiry: str
    side: str = "FUT"
    strike: float = 0
    lot: int = 1                     # cash multiplier per one point per lot
    tick: float = .05
    depth_units: int = 1             # displayed size required for one lot

    @property
    def key(self):
        return (EX[self.exchange], str(self.token))

    @property
    def segment(self):
        return "MCX" if self.exchange == "MCX" else ("Index" if self.symbol in IDX else "Stock")


@dataclass(frozen=True)
class Quote:
    t: float                         # exchange epoch seconds
    ltp: float
    bid: float
    ask: float
    bsize: int
    asize: int
    volume: int                      # cumulative volume today
    last_qty: int
    sequence: int
    trade_t: float
    aggressor: str = ""              # only trusted trade-by-trade adapters may supply B/S

    def book(self):
        return all(positive(i) for i in (self.bid, self.ask, self.bsize, self.asize)) and self.ask > self.bid


def decode(packet):
    """Angel One Snap Quote v2, derivatives only. Prices here use paise.
    See SmartApi/smartWebSocketV2.py. Do not use total pending depth as prints.
    """
    if not isinstance(packet, bytes) or len(packet) < 379 or packet[0] != 3 or packet[1] not in EX.values():
        return None
    token = packet[2:27].split(b"\0")[0].decode("ascii").strip()
    seq, ts, p, qty, _, vol = struct.unpack_from("<6q", packet, 27)
    trade = struct.unpack_from("<q", packet, 123)[0]
    book = {0: [], 1: []}
    for off in range(147, 347, 20):
        flag, size, px, _ = struct.unpack_from("<HqqH", packet, off)
        if flag in book and px > 0 and size > 0:
            book[flag].append((px/100, size))
    # Match the SDK's final side assignment. A crossed/one-sided book is rejected.
    b, bs = max(book[1], default=(0, 0))
    a, az = min(book[0], default=(0, 0))
    if not token.isdigit() or p <= 0 or vol < 0 or qty < 0:
        return None
    return (packet[1], token), Quote(ts/1000, p/100, b, a, bs, az, vol, qty,
                                    seq, trade/1000 if trade > 10**11 else trade)


class Bar:
    """Price bins store [aggressive sell, aggressive buy, unclassified]."""
    def __init__(self, start):
        self.start = start
        self.levels = defaultdict(lambda: [0, 0, 0])
        self.o = self.h = self.l = self.c = None
        self.total = self.seen = self.signed = self.delta = self.n = 0
        self.estimated = False
        self.bad = False

    def add(self, px, key, qty, vol, side, verified=False):
        self.total += vol
        if not qty:
            return
        if self.o is None:
            self.o = self.h = self.l = px
        self.h, self.l, self.c = max(self.h, px), min(self.l, px), px
        self.levels[key][{"S": 0, "B": 1}.get(side, 2)] += qty
        self.seen += qty
        if side in ("B", "S"):
            self.signed += qty
            self.n += 1
            self.delta += qty if side == "B" else -qty
        self.estimated |= not verified

    @property
    def coverage(self):
        return self.signed / max(1, self.total)

    def summary(self, width, detail=False):
        out = dict(t=self.start, o=self.o, h=self.h, l=self.l, c=self.c,
                   delta=self.delta, volume=self.total, signed=self.signed, seen=self.seen,
                   coverage=round(self.coverage*100, 1), gap=self.bad)
        if detail:
            out["cells"] = [[price(k*width), *v] for k,v in sorted(self.levels.items(), reverse=True)]
        return out


def merge(bars):
    b = Bar(bars[0].start)
    for a in bars:
        b.total += a.total
        b.seen += a.seen
        b.signed += a.signed
        b.delta += a.delta
        b.n += a.n
        b.bad |= a.bad or a.c is None
        b.estimated |= a.estimated
        if a.c is None:
            continue
        if b.c is None:
            b.o, b.h, b.l = a.o, a.h, a.l
        b.h, b.l, b.c = max(b.h, a.h), min(b.l, a.l), a.c
        for k, counts in a.levels.items():
            dest = b.levels[k]
            for i, qty in enumerate(counts):
                dest[i] += qty
    return b


def histogram(bars):
    v = Counter()
    for b in bars:
        for k, cells in b.levels.items():
            v[k] += sum(cells)
    return v


def profile(vol, width):
    """70% value area. Include intervening empty bins and resolve ties toward low."""
    if not vol:
        return {}
    keys = sorted(vol)
    if keys[-1]-keys[0] > 30000:
        return {}
    poc = max(keys, key=lambda k: vol[k])
    lo = hi = poc
    target, held = .70*sum(vol.values()), vol[poc]
    while held < target:
        a = vol.get(lo-1, 0) if lo > keys[0] else -1
        b = vol.get(hi+1, 0) if hi < keys[-1] else -1
        if a < 0 and b < 0:
            break
        if a >= b:
            lo -= 1
            held += a
        else:
            hi += 1
            held += b
    high, low = [], []
    for k in keys:
        left, right = vol.get(k-1, 0), vol.get(k+1, 0)
        if vol[k] > left and vol[k] >= right and vol[k] >= .4*vol[poc]:
            high.append(price(k*width))
        if 0 < vol[k] < min(left, right) and vol[k] <= .25*vol[poc]:
            low.append(price(k*width))
    return dict(poc=price(poc*width), vah=price((hi+1)*width), val=price(lo*width),
                hvn=high, lvn=low, volume=sum(vol.values()))


def stacks(bar, direction, cfg):
    """Ask[k] vs bid[k-1] for CE, bid[k] vs ask[k+1] for PE."""
    runs, run = [], []
    best_ratio = 0.
    for k in sorted(bar.levels):
        a = bar.levels[k][int(direction > 0)]
        b = bar.levels.get(k-direction, (0,0,0))[int(direction < 0)]
        if b > 0 and a >= cfg.min_volume and a >= cfg.ratio*b:
            if run and k != run[-1]+1:
                run = []
            run.append(k)
            if len(run) == 1:
                runs.append(run)
            best_ratio = max(best_ratio, a/b)
        else:
            run = []
    return max(runs, key=len, default=[]), round(best_ratio, 2)


def setup(minutes, end, width, cfg):
    """No current minute may enter a closed-bar decision. All comparisons are signed."""
    out = dict(status="WARMING", reason="Waiting for 20+ complete minutes", t=end)
    if end % 300 or len(minutes) < 20:
        return out
    m = list(minutes)
    j = (end % 900)//60
    needed = max(20, 15+j)
    if len(m) < needed:
        return out
    tail = m[-needed:]
    if any(a.start != end-(needed-i)*60 or a.bad or a.c is None for i,a in enumerate(tail)):
        return dict(out, reason="Gap or partial candle in confirmation window")
    b, prev = merge(m[-5:]), merge(m[-10:-5])
    ht = merge(m[-15-j:len(m)-j])
    prior = m[-65:-5]
    cut = max((i+1 for i,x in enumerate(prior) if x.bad), default=0)
    prior = prior[cut:]
    if len(prior) < 15:
        return dict(out,reason="Collecting a clean profile after a gap")
    # Avoid a developing profile shifting the level used to confirm its own break.
    ref = profile(histogram(prior), width)
    coverage = sum(x.signed for x in prior)/max(1, sum(x.total for x in prior))
    if not ref or b.n < cfg.min_prints or min(b.coverage, coverage, ht.coverage) < cfg.coverage:
        return dict(out, reason="Insufficient classified volume or prints")
    est = any(x.estimated for x in m[-65:])
    quality = "ESTIMATED" if est else "VERIFIED"
    if cfg.verified_only and est:
        return dict(out, reason="Only verified aggressor flow is enabled")
    d = 1 if b.c > b.o else -1
    side = "CE" if d > 0 else "PE"
    seq, ratio = stacks(b, d, cfg)
    opp, _ = stacks(b, -d, cfg)
    mid = ref["poc"]
    far, near = (ref["vah"], ref["val"]) if d > 0 else (ref["val"], ref["vah"])
    tip, other = (b.l,b.h) if d > 0 else (b.h,b.l)
    through = lambda p: (prev.c-p)*d <= 0 < (b.c-p)*d
    if through(far):
        name, level = "Value breakout", far
    elif abs(tip-far) <= width and (b.c-far)*d > 0 and (prev.c-far)*d > 0:
        name, level = "Value retest", far
    elif through(mid):
        name, level = "POC cross", mid
    elif (tip-near)*d <= 0 < (b.c-near)*d:
        name, level = "Value rejection", near
    else:
        name, level = "", None
    edge = math.floor((tip+1e-7)/width)
    edge_vol = b.levels.get(edge, (0,0,0))
    passive = edge_vol[int(d < 0)]
    sweep = (tip-(prev.l if d > 0 else prev.h))*d < 0 and (b.c-prev.c)*d > 0
    absorb = passive >= max(cfg.min_volume, 2*edge_vol[int(d > 0)]) and abs(b.c-tip) >= width*2
    exhausted = sweep and passive < .5*prev.levels.get(math.floor(((prev.l if d>0 else prev.h)+1e-7)/width), [0,0,0])[int(d < 0)]
    delta3 = sum(x.delta for x in m[-3:])
    expanding = b.total >= 1.1*statistics.median(sum(x.total for x in m[i:i+5]) for i in (-20,-15,-10))
    divergence = (other-(prev.h if d>0 else prev.l))*d > 0 and (b.delta-prev.delta)*d < 0 and prev.delta*d > 0
    tests = {
        "stack": len(seq) >= cfg.stack and len(opp) < cfg.stack,
        "delta": d*b.delta >= .12*b.total and d*sum(x.delta for x in m[-10:]) > 0 and not divergence,
        "profile": bool(name),
        "reversal": absorb or exhausted,
        "price": (b.c-prev.c)*d > 0 and (b.c-b.o)*d >= width and abs(other-b.c) <= .35*max(width,b.h-b.l) and expanding,
        "alignment": d*(ht.c-ht.o) > 0 and delta3*d > 0 and m[-1].delta*d > 0,
    }
    score = sum(w for key,w in zip(tests,(20,15,20,15,15,5)) if tests[key])
    missing = [k for k,v in tests.items() if not v and k != "reversal"]
    return dict(status="WATCH" if missing else "CANDIDATE", reason=", ".join(missing) or "Checking premium",
                t=end, side=side, score=score, tests=tests, setup=name, level=level, ref=ref,
                quality=quality, delta=b.delta, delta_pct=round(100*b.delta/b.total,1),
                stack=[price(k*width) for k in seq], ratio=ratio, sweep=sweep,
                absorption=absorb, exhaustion=exhausted, divergence=divergence, underlying=b.c,
                invalidation=price(tip-d*width), coverage=round(100*b.coverage,1))


class Tape:
    def __init__(self, contract, first, width=0):
        self.contract = contract
        self.day = day(first.t)
        self.width = width or max(.05, up(first.ltp*.00012, .05))
        if not positive(self.width) or self.width < .01:
            raise ValueError("Invalid profile bin width")
        self.cfg = Settings()
        self.minutes = deque(maxlen=390)
        self.current = Bar(int(first.t//60)*60)
        self.current.bad = True              # first snapshot is a baseline, never a print
        self.session = Counter()
        self.cvd = 0
        self.latest = first
        self.evaluation = dict(status="WARMING", reason="Collecting futures prints")
        self.gaps = 0
        self.previous = {}
        self.poc_touched = False
        self.path = deque(maxlen=65)
        self.last_side = ""

    def feed(self, q, cfg):
        p = self.latest
        minute = int(q.t//60)*60
        gap = q.t-p.t > cfg.gap or q.volume < p.volume
        result = None
        if gap:
            self.gaps += 1
            self.current.bad = True
        if minute != self.current.start:
            self.minutes.append(self.current)
            self.current = Bar(minute)
            if minute % 300 == 0:
                snapshot = profile(self.session, self.width)
                if snapshot:
                    self.path.append([minute,snapshot["poc"]])
                result = setup(self.minutes, minute, self.width, cfg)
                if gap or q.t-minute > cfg.stale:
                    result = dict(status="WARMING", reason="Delayed close or gap", t=minute)
                self.evaluation = result
        self.current.bad |= gap
        self.latest = q
        diff = q.volume-p.volume
        if diff > 0:
            # Keep the known last print only. Never spread missing volume across bins.
            timely = 0 <= q.t-q.trade_t <= cfg.stale and int(q.trade_t//60) == int(q.t//60)
            if cfg.flow == "estimate":
                # v242: whole volume change at this tick's price (estimated footprint, never verified)
                qty = diff if timely and not gap else 0
                verified = False
                side = ""
                if qty:
                    if p.book() and q.t-p.t <= 2:
                        side = "B" if q.ltp >= p.ask else ("S" if q.ltp <= p.bid else "")
                    if not side:
                        side = "B" if q.ltp > p.ltp else ("S" if q.ltp < p.ltp else self.last_side)
                    self.last_side = side or self.last_side
            else:
                qty = q.last_qty if timely and not gap and 0 < q.last_qty <= diff else 0
                verified = q.aggressor in ("B", "S") and diff == qty and qty > 0
                side = q.aggressor if verified else ""
                if not verified and qty and p.book() and q.t-p.t <= 2 and q.trade_t >= p.t:
                    side = "B" if q.ltp >= p.ask else ("S" if q.ltp <= p.bid else "")
            key = math.floor((q.ltp+1e-7)/self.width)
            self.current.add(q.ltp, key, qty, diff, side, verified)
            if qty:
                self.session[key] += qty
                self.cvd += qty if side == "B" else (-qty if side == "S" else 0)
                if self.previous and abs(q.ltp-self.previous["poc"]) < self.width:
                    self.poc_touched = True
        return result

    def snapshot(self, range_min=60):
        m = list(self.minutes)
        groups = defaultdict(list)
        for a in m:
            groups[a.start//300*300].append(a)
        bars = []
        for t, rows in list(groups.items())[-36:]:
            if len(rows) == 5 and t+300 <= self.current.start:
                b = merge(rows)
                if b.c is not None:
                    bars.append(b)
        points, cvd = [], self.cvd-self.current.delta
        for b in reversed(bars):
            item = b.summary(self.width, b in bars[-5:])
            for d,k in [(1,"buy"),(-1,"sell")]:
                item[k] = [price(i*self.width) for i in stacks(b,d,self.cfg)[0]]
            item["cvd"] = cvd
            cvd -= b.delta
            points.append(item)
        v = self.session if not range_min else histogram([a for a in m+[self.current]
                              if a.start > self.current.start-range_min*60])
        vp = profile(v,self.width)
        levels = [[price(k*self.width),v[k]] for k in sorted(v)]
        return dict(bars=points[::-1], levels=levels, width=self.width, vp=vp, prev=self.previous,
                    naked=bool(self.previous and not self.poc_touched), path=list(self.path),
                    live=self.current.summary(self.width), cvd=self.cvd, gaps=self.gaps)


class Ledger:
    def __init__(self, file):
        self.db = sqlite3.connect(str(file), check_same_thread=False, timeout=3)
        self.db.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS footdex_signals(
          id TEXT PRIMARY KEY, day TEXT, symbol TEXT, status TEXT, created REAL, data TEXT);
        CREATE TABLE IF NOT EXISTS footdex_trades(
          id TEXT PRIMARY KEY, entered REAL, exited REAL, net REAL, body TEXT);
        CREATE TABLE IF NOT EXISTS footdex_trade_events(
          id TEXT, t REAL, event TEXT, detail TEXT, PRIMARY KEY(id,event));
        CREATE INDEX IF NOT EXISTS footdex_day ON footdex_signals(day,status);
        CREATE TABLE IF NOT EXISTS footdex_profiles(
          day TEXT, symbol TEXT, contract TEXT, body TEXT, PRIMARY KEY(day,symbol));
        CREATE VIEW IF NOT EXISTS footdex_daily_performance AS
          SELECT day, count(*) closed, sum(net) net, sum(net>0) wins, sum(net<0) losses
          FROM footdex_trades JOIN footdex_signals USING(id) WHERE status='CLOSED' GROUP BY day;
        CREATE VIEW IF NOT EXISTS footdex_strategy_statistics AS
          SELECT symbol, count(*) closed, avg(net) mean_net, sum(net) net
          FROM footdex_trades JOIN footdex_signals USING(id) WHERE status='CLOSED' GROUP BY symbol;
        """)
        self.db.commit()

    def save(self, r, event="", ts=None):
        s = json.dumps(r,allow_nan=False,separators=(",",":"))
        with self.db:
            self.db.execute("""INSERT INTO footdex_signals VALUES(?,?,?,?,?,?)
                ON CONFLICT(id) DO UPDATE SET status=excluded.status,data=excluded.data""",
                (r["id"], r["day"], r["symbol"], r["status"], r["created"], s))
            if r.get("entered"):
                self.db.execute("INSERT OR REPLACE INTO footdex_trades VALUES(?,?,?,?,?)",
                    (r["id"],r["entered"],r.get("exited"),r.get("net"),s))
            if event:
                self.db.execute("INSERT OR IGNORE INTO footdex_trade_events VALUES(?,?,?,?)",
                    (r["id"],ts or r["created"],event,s))

    def rows(self, date=""):
        q = "SELECT data FROM footdex_signals"
        return [json.loads(x[0]) for x in self.db.execute(
            q+(" WHERE day=?" if date else "")+" ORDER BY created DESC", (date,) if date else ())]

    def pending(self):
        return [json.loads(x[0]) for x in self.db.execute(
            "SELECT data FROM footdex_signals WHERE status IN ('CONFIRMED','ACTIVE')")]

    def profile(self, tape):
        v = profile(tape.session,tape.width)
        if v:
            with self.db:
                self.db.execute("INSERT OR REPLACE INTO footdex_profiles VALUES(?,?,?,?)",
                    (tape.day,tape.contract.symbol,tape.contract.contract,json.dumps(v)))

    def previous(self, c, today):
        row = self.db.execute("SELECT day,body FROM footdex_profiles WHERE day<? AND symbol=? AND contract=? ORDER BY day DESC LIMIT 1",
                              (today,c.symbol,c.contract)).fetchone()
        return dict(json.loads(row[1]), day=row[0]) if row else {}


def perf(rows):
    done = sorted((r for r in rows if r["status"]=="CLOSED"),key=lambda r:r["exited"])
    values = [r["net"] for r in done]
    win = [v for v in values if v>0]
    loss = [v for v in values if v<0]
    split = defaultdict(lambda: dict(n=0, net=0, wins=0))
    curve = high = dd = 0.
    for r in done:
        curve += r["net"]
        high = max(high,curve)
        dd = max(dd,high-curve)
        for k in (r["side"],r["segment"],r["quality"]):
            g = split[k]
            g.update(n=g["n"]+1, net=price(g["net"]+r["net"]), wins=g["wins"]+int(r["net"]>0))
    return dict(signals=len(rows), entries=sum(bool(r.get("entered")) for r in rows),
                closed=len(done), wins=len(win), losses=len(loss), flat=values.count(0),
                expired=sum(r["status"]=="EXPIRED" for r in rows),
                unresolved=sum(r["status"]=="UNRESOLVED" for r in rows),
                win_rate=round(100*len(win)/len(values),1) if values else None,
                net=price(curve), profit=price(sum(win)), loss=price(sum(loss)), drawdown=price(dd),
                factor=round(sum(win)/-sum(loss),2) if loss else None,
                avg_rr=round(statistics.mean(r["rr"] for r in done),2) if done else None,
                avg_seconds=round(statistics.mean(r["duration"] for r in done)) if done else None,
                split=dict(split))


def liquid(c, q, now, cfg):
    return (q is not None and 0 <= now-q.t <= cfg.stale and q.book() and
            min(q.bsize,q.asize) >= c.depth_units and (q.ask-q.bid)/q.ask <= cfg.spread and
            q.volume > 0 and 0 <= now-q.trade_t <= 2*cfg.stale and c.expiry >= day(now)
            and c.lot >= 1 and c.tick > 0 and c.depth_units >= 1)


def plan(c, q, samples, signal, cfg):
    """Price directly in the option book. Targets are risk projections, not quotes."""
    step = c.tick
    samples = [(t,b) for t,b in samples if 0 <= q.t-t <= 300]
    if len(samples) < 6 or samples[-1][0]-samples[0][0] < 30:
        return None
    trigger = up(q.ask+step,step)
    slip = step*cfg.slippage
    worst = up(max(trigger+step+slip, trigger*(1+cfg.chase)), step)   # v242: risk below is still priced at this ceiling
    sl = down(min(b for t,b in samples)-step,step)
    if sl <= slip or sl >= q.bid or worst*c.lot+cfg.costs > cfg.capital:
        return None
    risk = price((worst-sl+slip)*c.lot+cfg.costs)
    if not 0 < risk <= cfg.risk:
        return None
    levels = [up(worst+slip+(n*risk+cfg.costs)/c.lot,step) for n in (2,3,4)]
    rr = ((levels[0]-slip-worst)*c.lot-cfg.costs)/risk
    if rr < 2-1e-7:
        return None
    return dict(trigger=trigger, ceiling=worst, sl=sl, targets=levels, risk=risk, rr=round(rr,2),
                lot=c.lot, step=step, slip=slip, fees=cfg.costs, ltp=q.ltp, signal_ltp=q.ltp,
                contract=c.contract, strike=c.strike, expiry=c.expiry, exchange=c.exchange,
                token=c.token, segment=c.segment, quantity=1, hits=[], target_no=cfg.target)


class Engine:
    def __init__(self, db=":memory:", cfg=None, now=None):
        self.cfg = cfg or Settings()
        self.lock = threading.RLock()
        self.log = Ledger(db)
        self.live = None
        self.quotes, self.tapes, self.catalog = {}, {}, {}
        self.samples = defaultdict(lambda: deque(maxlen=340))
        self.error, self.info = "", "Waiting for market data"
        self.missing = []
        self.last_save = 0
        self.today = day(now or time.time())
        self.hook = None                     # v242: KRT price share  hook(exchange, token, ltp)
        for r in self.log.pending():
            r.update(status="UNRESOLVED" if r.get("entered") else "EXPIRED", reason="Restart gap")
            self.log.save(r,r["status"],now or time.time())
        self.history = self.log.rows(self.today)

    def cancel(self, reason, ts):
        r = self.live
        if r:
            r.update(status="UNRESOLVED" if r.get("entered") else "EXPIRED", reason=reason, ended=ts)
            self.log.save(r,r["status"],ts)
            self.live = None

    def disconnect(self, now):
        with self.lock:
            self.cancel("Feed interruption",now)
            for tape in self.tapes.values():
                tape.current.bad = True
                self.log.profile(tape)
            self.quotes.clear()
            self.samples.clear()
            self.info = "Reconnecting"

    def expire(self, now):
        with self.lock:
            r = self.live
            if r:
                if day(now)!=r["day"] or market(now,r["exchange"],self.cfg)=="CLOSED":
                    self.cancel("No executable closing quote",now)
                elif r["status"]=="CONFIRMED" and now >= r["until"]:
                    self.cancel("Trigger timed out",now)
                elif now-r["quote_t"] > self.cfg.gap:
                    self.cancel("Option data gap",now)
            if day(now) != self.today:
                for tape in self.tapes.values():
                    self.log.profile(tape)
                self.today = day(now)
                self.history = self.log.rows(self.today)
                self.quotes.clear()
                self.samples.clear()
                self.tapes.clear()

    def restricted(self, now):
        cfg = self.cfg
        if self.live:
            return "One setup already in progress"
        if any(r["status"]=="UNRESOLVED" for r in self.history):
            return "Unresolved fill today. Entries suspended"
        if sum(bool(r.get("entered")) for r in self.history) >= cfg.daily_entries:
            return "Daily trade cap"
        if sum(r.get("net",0) for r in self.history) <= -cfg.daily_loss:
            return "Daily loss limit"
        if any(r.get("reason")=="SL" and now-r["exited"] < cfg.cooldown for r in self.history):
            return "Stoploss cooldown"
        return ""

    def consider(self, tape, f, now):
        cfg, sym = self.cfg, tape.contract.symbol
        if f.get("status") != "CANDIDATE":
            return
        f["status"] = "WATCH"
        block = self.restricted(now)
        if block or market(now,tape.contract.exchange,cfg)!="OPEN":
            f["reason"] = block or "Outside entry window"
            return
        d = 1 if f["side"]=="CE" else -1
        if (tape.latest.ltp-f["level"])*d <= 0 or abs(tape.latest.ltp-f["underlying"]) > 3*tape.width:
            f["reason"] = "Underlying moved away from confirmation"
            return
        choices = []
        for c in self.catalog.values():
            if c.symbol != sym or c.side != f["side"] or c.exchange != tape.contract.exchange:
                continue
            if abs(c.strike/f["underlying"]-1) > .05:
                continue
            q = self.quotes.get(c.key)
            if liquid(c,q,now,cfg):
                pl = plan(c,q,self.samples[c.key],f,cfg)
                if pl:
                    choices.append(((c.expiry,abs(c.strike-f["underlying"]),q.ask-q.bid,c.token),c,q,pl))
        if not choices:
            f["reason"] = "Needs fresh near-ATM depth, premium history and risk fit"
            return
        _, c, q, pl = min(choices,key=lambda a:a[0])
        uid = f'{self.today}/{sym}/{f["t"]}/{f["side"]}'
        if any(r["id"]==uid for r in self.history):
            f["reason"] = "Duplicate close"
            return
        score = f["score"]+10
        rank = "JACKPOT" if score >= 90 else "STRONG"
        ref = f["ref"]
        nodes = sorted(set(ref["hvn"]+ref["lvn"]+[ref["vah"],ref["val"],ref["poc"]]+
                        ([tape.previous["poc"]] if tape.previous else [])+
                        [a.h if d>0 else a.l for a in tape.minutes if a.c is not None]),reverse=d<0)
        objectives = []
        for x in nodes:
            if (x-f["underlying"])*d >= tape.width and (not objectives or abs(x-objectives[-1])>=tape.width):
                objectives.append(x)
        r = dict(f, **pl, id=uid, day=self.today, symbol=sym, score=score, cvd=tape.cvd-tape.current.delta,
                 label=rank+" "+f["side"]+" SETUP", created=now, until=now+cfg.expiry, quote_t=q.t,
                 reason="Waiting for ask trigger", status="CONFIRMED", objectives=objectives[:3],
                 future=tape.contract.contract, mark=None, option_path=[[q.t,q.bid,q.ask,q.ltp]])
        self.log.save(r,"CONFIRMED",now)
        self.history.insert(0,r)
        self.live = r
        f.update(status="SIGNAL",reason=r["label"],score=score)

    def manage(self, c, q):
        r, cfg = self.live, self.cfg
        if not r or (r["exchange"],r["token"]) != (c.exchange,c.token) or q.t <= r["created"]:
            return
        if q.t-r["quote_t"] > cfg.gap:
            return self.cancel("Option data gap",q.t)
        if not q.book():
            return
        r.update(quote_t=q.t, ltp=q.ltp)
        if r["status"]=="ACTIVE" and q.bsize<c.depth_units:
            r["mark"] = None
            if q.bid<=r["sl"]:
                r["stop_pending"] = "SL"
            return
        trail = r["option_path"]
        if q.t-trail[-1][0] >= 1:
            trail.append([q.t,q.bid,q.ask,q.ltp])
            del trail[:-300]
        tape = self.tapes.get(c.symbol)
        d = 1 if r["side"]=="CE" else -1
        fresh = tape and 0 <= q.t-tape.latest.t <= cfg.stale and 0 <= q.t-tape.latest.trade_t <= cfg.stale*2
        invalid = fresh and d*(tape.latest.ltp-r["invalidation"]) <= 0
        session = market(q.t,c.exchange,cfg)
        if r["status"]=="CONFIRMED":
            if session!="OPEN" or q.t>=r["until"] or invalid or q.bid<=r["sl"] or q.ask+r["slip"]>r["ceiling"]+1e-7:
                return self.cancel("Expired, invalidated or price skipped entry",q.t)
            if not fresh or d*(tape.latest.ltp-r["level"])<=0 or not liquid(c,q,q.t,cfg) or q.ask<r["trigger"]:
                return
            fill = up(q.ask+r["slip"],r["step"])
            risk = price((fill-r["sl"]+r["slip"])*r["lot"]+r["fees"])
            if risk>cfg.risk or fill>r["ceiling"] or fill*r["lot"]+r["fees"]>cfg.capital:
                return self.cancel("Fill outside risk limits",q.t)
            r.update(entry=fill, entry_ltp=q.ltp, entered=q.t, status="ACTIVE", reason="Paper fill",
                     mfe=0,mae=0,risk=risk,rr=round(((r["targets"][0]-r["slip"]-fill)*r["lot"]-r["fees"])/risk,2))
            self.log.save(r,"ENTRY",q.t)
            self.last_save = q.t
        if q.bsize < c.depth_units:
            r["mark"] = None
            return
        exit_px = down(q.bid-r["slip"],r["step"])
        if exit_px <= 0:
            r["mark"] = None
            return
        gross = price((exit_px-r["entry"])*r["lot"])
        r.update(mark=price(gross-r["fees"]),mfe=max(gross,r["mfe"]),mae=min(gross,r["mae"]),
                 duration=round(q.t-r["entered"],2))
        for i, px in enumerate(r["targets"][:r["target_no"]],1):
            if q.bid>=px and len(r["hits"])<i:
                r["hits"].append(q.t)
                self.log.save(r,"T"+str(i),q.t)
        reason = r.get("stop_pending") or ("SL" if q.bid <= r["sl"] else "STRUCTURE" if invalid else
                  "T"+str(r["target_no"]) if len(r["hits"])==r["target_no"] else
                  "SESSION" if session=="EXIT" else "")
        if reason:
            r.update(status="CLOSED", reason=reason, exited=q.t, exit=exit_px, net=r["mark"], gross=gross,
                     result="WIN" if r["mark"]>0 else "LOSS" if r["mark"]<0 else "FLAT")
            self.log.save(r,"EXIT",q.t)
            self.live = None
        elif q.t-self.last_save>=5:
            self.log.save(r)
            self.last_save = q.t

    def process(self,c,q,received):
        with self.lock:
            if (not positive(q.t) or not positive(q.ltp) or not math.isfinite(q.volume)
                or not math.isfinite(q.last_qty) or q.volume < 0 or q.last_qty<0 or
                not 0 <= received-q.t <= self.cfg.stale or day(q.t)!=day(received)
                or market(q.t,c.exchange,self.cfg)=="CLOSED" or c.expiry<day(q.t)):
                return False
            self.expire(received)
            p = self.quotes.get(c.key)
            if p and (q.t<p.t or (q.t==p.t and q.sequence<=p.sequence) or
                      (q.sequence>0 and p.sequence==q.sequence)):
                return False
            self.catalog[c.key] = c
            self.quotes[c.key] = q
            if self.hook:
                try:
                    self.hook(c.exchange, c.token, q.ltp)
                except Exception:
                    pass
            if c.side != "FUT":
                if liquid(c,q,received,self.cfg):
                    a = self.samples[c.key]
                    if not a or q.t-a[-1][0] >= 1:
                        a.append((q.t,q.bid))
                self.manage(c,q)
                return True
            tape = self.tapes.get(c.symbol)
            if tape is not None and tape.contract.key==c.key and p is None and tape.day==day(q.t):
                # v242: reconnect — keep today's profile, the gap minute is marked bad (no setup on it)
                tape.current.bad = True
                tape.gaps += 1
                tape.latest = q
                return True
            if tape is None or tape.contract.key!=c.key or p is None:
                tape = Tape(c,q,float(os.getenv("FOOTDEX_BIN_"+c.symbol,"0")))
                tape.cfg = self.cfg
                tape.previous = self.log.previous(c,self.today)
                self.tapes[c.symbol] = tape
                return True
            f = tape.feed(q,self.cfg)
            if self.live and c.symbol==self.live["symbol"] and q.t>=self.live["created"] and 0<=q.t-q.trade_t<=self.cfg.stale:
                if (q.ltp-self.live["invalidation"])*(1 if self.live["side"]=="CE" else -1)<=0:
                    if self.live["status"]=="CONFIRMED":
                        self.cancel("Underlying invalidated",q.t)
                    elif not self.live.get("stop_pending"):
                        self.live["stop_pending"] = "STRUCTURE"
                        self.log.save(self.live,"INVALIDATED",q.t)
            if f is not None:
                self.log.profile(tape)
                if 0<=q.t-q.trade_t<=2*self.cfg.stale and received-f["t"]<=self.cfg.stale:
                    self.consider(tape,f,q.t)
                else:
                    f.update(status="WARMING",reason="Stale futures print")
            return True


    def state(self, now, symbol="", date="", window=60, mini=False):
        with self.lock:
            active = self.live
            if active and (now-active["quote_t"]>self.cfg.stale or
                           active["symbol"] not in self.tapes or
                           now-self.tapes[active["symbol"]].latest.t>self.cfg.stale):
                active = dict(active,stale=True,mark=None)
            if mini:
                return {"live":dict(active,option_path=[]) if active and not active.get("stale") else None}
            if symbol not in self.tapes:
                symbol = active["symbol"] if active else next(iter(self.tapes),"")
            tape = self.tapes.get(symbol)
            rows = self.log.rows(date) if date else self.history
            detail = tape.snapshot(window) if tape else {}
            last = next((r for r in self.history if r["symbol"]==symbol),None)
            if last and active and last["id"]==active["id"]:
                last=active
            data = dict(when=now, date=self.today, selected=symbol, info=self.info, error=self.error,
                        missing=self.missing, limits=asdict(self.cfg), paused=self.restricted(now),
                        live=active, recent=last, chart=detail, stats=perf(rows),
                        history=[dict(r,option_path=[]) for r in rows[:100]], symbols=[
                        dict(symbol=s, contract=a.contract.contract, t=a.latest.t, ltp=a.latest.ltp,
                             stale=not 0<=now-a.latest.t<=self.cfg.stale, decision=a.evaluation)
                        for s,a in self.tapes.items()])
            return json.loads(json.dumps(data,allow_nan=False))

    def export(self, date):
        fields = ("id day symbol segment contract strike expiry side label quality setup score status result "
                  "created signal_ltp trigger entered entry entry_ltp ltp quote_t sl targets hits exited exit "
                  "reason lot quantity gross fees net mark duration risk rr mfe mae delta cvd coverage").split()
        stream = io.StringIO()
        writer = csv.writer(stream)
        writer.writerow(fields)
        with self.lock:
            for r in self.log.rows(date):
                values = []
                for k in fields:
                    v = r.get(k,"")
                    if k in ("created","entered","exited","quote_t"):
                        v = stamp(v)
                    if k=="hits":
                        v = " | ".join(stamp(t) for t in v)
                    if isinstance(v,str) and v.startswith(("=","-","+","@")):
                        v = "'"+v
                    values.append(v)
                writer.writerow(values)
        return "\ufeff"+stream.getvalue()


def parse_exp(x):
    return dt.date.fromisoformat(str(x)[:10]).isoformat()


def universe(inst, names, today, multipliers):
    """KRT instrument tuples. Keep the derivative exchange in every key."""
    futures, chains = {}, defaultdict(list)
    for sym in names:
        mcx = sym in (inst.get("mcx_fut") or {})
        row = ((inst.get("mcx_fut") or {}).get(sym) if mcx else
               ((inst.get("fut") or {}).get(sym) or (inst.get("sfut") or {}).get(sym)))   # v242: stock futures
        if not row:
            continue
        try:
            ex = "MCX" if mcx else str(row[3])
            exp = parse_exp(row[2])
            if exp < today or ex not in EX or not str(row[0]).isdigit():
                continue
            c = Contract(sym,ex,str(row[0]),str(row[1]),exp)
        except (IndexError,TypeError,ValueError):
            continue
        for opt in (inst.get("mcx_opt" if mcx else "opts") or {}).get(sym,[]):
            try:
                tok, name, exp0, strike, side, size, exchange = opt[:7]
                expiry = parse_exp(exp0)
                if exchange != ex or expiry<today or side not in ("CE","PE") or not str(tok).isdigit():
                    continue
                if mcx and (expiry>exp or sym not in multipliers):
                    continue
                lot = int(multipliers[sym][0]) if mcx else int(size)
                step = float(os.getenv("FOOTDEX_TICK_"+sym,"0.05"))
                units = int(os.getenv("FOOTDEX_DEPTH_"+sym, "1" if mcx else str(lot)))
                if lot<=0 or units<=0 or not positive(float(strike)) or not positive(step) or step<.01:
                    continue
                chains[sym].append(Contract(sym,ex,str(tok),str(name),expiry,side,
                                            float(strike),lot,step,units))
            except (IndexError,TypeError,ValueError):
                continue
        if chains[sym]:
            futures[c.key] = c
    return futures, chains


def nearest(options, spot):
    result = {}
    for side in ("CE","PE"):
        rows = []
        for c in options:
            if c.side!=side:
                continue
            if c.exchange=="MCX" and c.strike>20*spot:
                c = replace(c,strike=c.strike/100)
            if abs(c.strike/spot-1)<=.05:
                rows.append(c)
        rows.sort(key=lambda c:(c.expiry,abs(c.strike-spot),c.strike))
        for c in rows[:3]:
            result[c.key] = c
    return result


def subscription(keys, action):
    by = defaultdict(list)
    for ex, token in sorted(keys):
        by[ex].append(token)
    return json.dumps(dict(correlationID="footdex001",action=action,
              params=dict(mode=3,tokenList=[dict(exchangeType=k,tokens=v) for k,v in by.items()])))


def stream_headers(api):
    jwt = getattr(api,"access_token",None)
    data = {"Authorization": ("Bearer "+jwt if jwt and not jwt.startswith("Bearer ") else jwt),
            "x-api-key": getattr(api,"api_key",None) or os.getenv("ANGEL_API_KEY"),
            "x-client-code": getattr(api,"userId",None) or os.getenv("ANGEL_CLIENT_ID"),
            "x-feed-token":getattr(api,"feed_token",None)}
    if not all(data.values()):
        raise RuntimeError("Session data unavailable")
    return data


def open_stream(api):
    from websocket import create_connection, WebSocketTimeoutException
    sock = create_connection(STREAM, header=stream_headers(api), timeout=8,
                             redirect_limit=0, enable_multithread=False)
    sock.settimeout(1)
    return sock, WebSocketTimeoutException


def run_stream(engine, futures, chains, api, connect=open_stream):
    sock, timeout = connect(api)
    active = {}
    refresh, ping, last = 0, 0, time.monotonic()
    session_day = day(time.time())
    try:
        while True:
            now, mono = time.time(), time.monotonic()
            if mono>=refresh:
                engine.expire(now)
                desired = {k:c for k,c in futures.items()
                           if market(now,c.exchange,engine.cfg)!="CLOSED"}
                if not desired or day(now)!=session_day:
                    break
                for fut in list(desired.values()):
                    tape = engine.tapes.get(fut.symbol)
                    if tape:
                        desired.update(nearest(chains[fut.symbol],tape.latest.ltp))
                r = engine.live
                if r:
                    k = (EX[r["exchange"]],r["token"])
                    if k in active:
                        desired[k] = active[k]
                remove, add = set(active)-set(desired), set(desired)-set(active)
                if remove:
                    sock.send(subscription(remove,0))
                    with engine.lock:
                        for key in remove:
                            for store in (engine.catalog,engine.quotes,engine.samples):
                                store.pop(key,None)
                if add:
                    sock.send(subscription(add,1))
                active = desired
                refresh = mono+3
                engine.info = f"Angel • {len(active)} subscriptions • Estimated flow"
            if mono>=ping:
                sock.send("ping")
                ping = mono+10
            if mono-last>60:
                raise TimeoutError("Silent connection")
            try:
                raw = sock.recv()
            except timeout:
                continue
            if not raw:
                raise ConnectionError("Stream closed")
            if isinstance(raw,str):
                if raw.strip().lower()=="pong":
                    continue
                if "error" in raw.lower() or "failed" in raw.lower():
                    raise RuntimeError("Stream rejected")
                continue
            msg = decode(raw)
            if msg and msg[0] in active:
                if engine.process(active[msg[0]],msg[1],time.time()):
                    last = mono
                    engine.error = ""
    finally:
        sock.close()


def worker(engine, root, get_angel, configured, load_inst):
    backoff = 3
    names = list(dict.fromkeys(s.strip().upper() for s in
                 os.getenv("FOOTDEX_SYMBOLS",DEFAULTS).split(",") if re.fullmatch(r"[A-Za-z0-9&_-]{1,32}",s.strip())))[:30]
    while True:
        phase = "Startup"
        try:
            now = time.time()
            engine.expire(now)
            if not configured():
                engine.info = "Configure Angel One in KRT"
                time.sleep(30)
                continue
            if all(market(now,k,engine.cfg)=="CLOSED" for k in EX):
                engine.info = "Outside configured session"
                time.sleep(20)
                continue
            phase = "KRT instrument master"
            from krt.commodity import COMM
            master = load_inst(root/"data"/"cache")
            futures, chains = universe(master,names,day(now),COMM)
            engine.missing = sorted(set(names)-{c.symbol for c in futures.values()})
            if not any(market(now,c.exchange,engine.cfg)!="CLOSED" for c in futures.values()):
                engine.info = "No eligible futures and option pairs in this session"
                time.sleep(45)
                continue
            phase = "Shared Angel login"
            ag = get_angel()
            ag.ensure()
            phase = "Angel Snap Quote connection"
            started = time.monotonic()
            try:
                run_stream(engine,futures,chains,ag.api)
            finally:
                if time.monotonic()-started>60:
                    backoff = 3
                engine.disconnect(time.time())
            backoff = 3
        except Exception as exc:
            engine.error = phase+" • "+type(exc).__name__
            if isinstance(exc,ImportError):
                engine.error += " • Missing "+str(exc.name)
            time.sleep(backoff)
            backoff = min(90,backoff*2)


_ENGINE = None
_FAILURE = "FOOTDEX has not started"


def start(root, get_angel, configured, load_inst, hook=None):
    global _ENGINE, _FAILURE
    if _ENGINE is not None or os.getenv("FOOTDEX_ENABLE","1")=="0":
        return
    try:
        path = Path(os.getenv("FOOTDEX_DB",str(root/"data"/"footdex.sqlite3")))
        path.parent.mkdir(parents=True,exist_ok=True)
        _ENGINE = Engine(path,Settings.env())
        _ENGINE.hook = hook
        threading.Thread(target=worker,args=(_ENGINE,root,get_angel,configured,load_inst),
                         name="KRT-FOOTDEX",daemon=True).start()
    except Exception as exc:
        _FAILURE = "FOOTDEX startup • "+type(exc).__name__


def krt_rows(now=None):
    """v242: the live FOOTDEX setup as a KRT Rising-NOW card row (same shape as server.top_calls rows).
    Rating = rule agreement score / 10 — not a win %."""
    e = _ENGINE
    if e is None:
        return []
    now = now or time.time()
    try:
        with e.lock:
            r = e.live
            if not r or r.get("status") not in ("CONFIRMED", "ACTIVE") or now-r.get("quote_t", 0) > e.cfg.stale*3:
                return []
            tape = e.tapes.get(r["symbol"])
            if not tape or now-tape.latest.t > e.cfg.stale*3:
                return []
            r = dict(r)
    except Exception:
        return []
    q = round(min(10, max(0, (r.get("score") or 0)/10)), 1)
    entry = r.get("entry") or r.get("trigger")
    ltp = r.get("ltp") or entry
    tests = r.get("tests") or {}
    names = {"stack": "Stacked imbalance", "delta": "Delta / CVD with the move", "profile": r.get("setup") or "Profile level",
             "reversal": "Absorption / exhaustion", "price": "Price + volume expanding", "alignment": "15 min aligned"}
    wts = {"stack": 2, "delta": 1.5, "profile": 2, "reversal": 1.5, "price": 1.5, "alignment": .5}
    parts = [[names[k], wts[k] if v else 0, ("✓" if v else "–"), bool(v)] for k, v in tests.items() if k in names]
    parts.append(["Paper status", 1, "ACTIVE (paper fill)" if r["status"] == "ACTIVE" else "waiting for ask ≥ ₹"+str(r.get("trigger")), True])
    return [dict(id="FDX|"+r["id"], kind="FOOTDEX", symbol=r["symbol"], segment=r.get("segment"),
                 strike=r.get("strike"), side=r["side"], entry=entry, ltp=ltp, sl=r.get("sl"),
                 targets=r.get("targets") or [], lot=r.get("lot"), expiry=r.get("expiry"),
                 contract=r.get("contract"), token=str(r.get("token")), exch=r.get("exchange"),
                 time=clock(r["created"]).strftime("%H:%M"), src="🦶 FOOTDEX "+(r.get("setup") or "volume profile"),
                 status="OPEN", q=q, tier="FIRE" if q >= 9 else "STRONG" if q >= 6.5 else "WEAK" if q >= 5 else "SKIP",
                 conf="HIGH" if q >= 9 else "MEDIUM" if q >= 6.5 else "LOW", parts=parts,      # same as FOOTDEX: JACKPOT = score 90+
                 fe=round((ltp/entry-1)*100, 1) if entry else 0, age=round((now-r["created"])/60),
                 mom=None, hw=False, watch=r["status"] != "ACTIVE",
                 warn="FOOTDEX = estimated footprint (Angel snap quote), paper only · risk ₹"+str(r.get("risk")),
                 hold=None, exit="23:15" if r.get("exchange") == "MCX" else "15:15")]


def route(h):
    u = urlsplit(h.path)
    if u.path=="/footdex.js":
        return h._send(200,JS,"application/javascript; charset=utf-8")
    if u.path not in ("/api/footdex","/api/footdex.csv","/api/footdex/live"):
        return h._send(404,'{"error":"Unknown FOOTDEX route"}')
    if _ENGINE is None:
        msg = "FOOTDEX disabled" if os.getenv("FOOTDEX_ENABLE")=="0" else _FAILURE
        return h._send(503,json.dumps({"error":msg}))
    params = {k:v[0] for k,v in parse_qs(u.query).items()}
    d = params.get("day",day(time.time()))
    if d=="all":
        d=""
    elif not re.fullmatch(r"\d{4}-\d{2}-\d{2}",d):
        return h._send(400,'{"error":"Invalid day"}')
    if u.path.endswith(".csv"):
        return h._send(200,_ENGINE.export(d),"text/csv; charset=utf-8")
    span = params.get("span","60")
    sym = params.get("symbol","")
    if not re.fullmatch(r"[A-Za-z0-9&_-]{0,32}", sym):
        return h._send(400,'{"error":"Invalid symbol"}')
    try:
        s = _ENGINE.state(time.time(),sym,d,
                          int(span) if span in ("0","15","30","60","120") else 60,u.path.endswith("/live"))
        return h._send(200,json.dumps(s,allow_nan=False,ensure_ascii=False))
    except Exception as exc:
        return h._send(500,json.dumps({"error":"FOOTDEX state • "+type(exc).__name__}))


JS = r"""
(()=>{
'use strict';
const panel=document.getElementById('p-footdex'), strip=document.getElementById('fd-rising');
if(!panel||!strip)return;
const $=id=>document.getElementById('fd-'+id);
const e=v=>String(v??'').replace(/[&<>"']/g,a=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[a]));
const n=x=>x==null?'–':Number(x).toLocaleString('en-IN',{maximumFractionDigits:2});
const money=x=>x==null?'–':'₹'+n(x);
const time=t=>t?new Date(t*1000).toLocaleTimeString('en-GB',{hour12:false,timeZone:'Asia/Kolkata'}):'–';
const col=x=>x>0?'up':x<0?'dn':'';
const metric=(k,v,c='')=>'<div><small>'+e(k)+'</small><strong class="'+c+'">'+e(v)+'</strong></div>';
const wrap=s=>'<div class="scroll">'+s+'</div>';
const table=(h,rows)=>wrap('<table><thead><tr>'+h.map(x=>'<th>'+e(x)+'</th>').join('')+'</tr></thead><tbody>'+rows.join('')+'</tbody></table>');
const tr=xs=>'<tr>'+xs.map(x=>'<td>'+e(x)+'</td>').join('')+'</tr>';
panel.innerHTML='<style>'+
'#p-footdex{color:#deebf7;background:#09131f;border-radius:14px;padding:16px;font:14px/1.5 system-ui;min-width:0;max-width:100%;box-sizing:border-box}'+
'#p-footdex *{box-sizing:border-box}#p-footdex h2,#p-footdex h3{color:#f4f8fd;letter-spacing:-.02em;margin:0 0 6px}#p-footdex h2{font-size:23px}#p-footdex h3{font-size:16px}'+
'#p-footdex small{color:#96adc1;display:block;font-size:12px}#p-footdex strong{display:block;font-size:16px;color:#f0f6fa;font-variant-numeric:tabular-nums}'+
'#p-footdex .up{color:#53dfb2}#p-footdex .dn{color:#ff8590}#p-footdex .note{color:#ffc875}#p-footdex p{margin:7px 0;overflow-wrap:anywhere}'+
'#p-footdex .box{background:#0f1e2d;border:1px solid #23384b;border-radius:11px;margin-top:12px;padding:14px;overflow:hidden}'+
'#p-footdex .stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(118px,1fr));gap:12px;margin:10px 0}'+
'#p-footdex .row{display:flex;gap:10px;flex-wrap:wrap;align-items:center;justify-content:space-between}'+
'#p-footdex select,#p-footdex input,#p-footdex a,#p-footdex button,#fd-rising button{background:#152a40;color:#e2f0fc;border:1px solid #385771;font-size:13px;padding:8px;border-radius:7px;cursor:pointer}'+
'#p-footdex .scroll{overflow:auto;max-height:420px}#p-footdex table{border-collapse:collapse;width:100%;font:12px/1.4 ui-monospace,monospace}'+
'#p-footdex td,#p-footdex th{padding:8px;text-align:right;white-space:nowrap;border-bottom:1px solid #23384b;color:#dae6f1}#p-footdex th{position:sticky;top:0;background:#132738;color:#9db4ca}'+
'#p-footdex svg{display:block;width:100%;min-width:660px;height:auto}#p-footdex .buy{background:#144338}#p-footdex .sell{background:#532634}'+
'#fd-rising button{width:100%;text-align:left;margin:6px 0;line-height:1.6}#p-footdex .tiny{font:12px/1.5 ui-monospace,monospace;color:#aac1d4}'+
'</style>'+
'<div class="row"><h2>FOOTDEX <span style="color:#66ceb6">Volume Profile</span></h2><small>PAPER ONLY · IST · 5m close</small></div>'+
'<p id="fd-state">Checking feed…</p><div class="row"><label>Futures <select id="fd-sym"></select></label>'+
'<label>Profile <select id="fd-span"><option value="60">60 min</option><option value="30">30 min</option><option value="15">15 min</option><option value="120">120 min</option><option value="0">Since connect</option></select></label>'+
'<button id="fd-refresh">Refresh</button></div><div id="fd-current"></div><div id="fd-chart"></div><div id="fd-orders"></div>'+
'<details class="box"><summary>All instruments &amp; signal checks</summary><div id="fd-scanner"></div></details>'+
'<div class="box"><div class="row"><h3>Paper history</h3><input aria-label="History date" type="date" id="fd-date"><button id="fd-all">All dates</button><a id="fd-csv" download="footdex.csv">CSV</a></div>'+
'<div id="fd-history"></div></div><p class="tiny" id="fd-config"></p>';
function chart(series,lines,bins,option){
  if(!series.length)return '<p>Waiting for '+(option?'premium quotes':'a complete 5-minute candle')+'.</p>';
  const W=930,R=option?775:615,H=225,X=60,Y=18;
  const values=series.flatMap(a=>[a.h,a.l]).concat(lines.map(a=>a[1])).filter(x=>x>0);
  let lo=Math.min(...values),hi=Math.max(...values),pad=Math.max((hi-lo)*.1,.05);
  lo-=pad;hi+=pad;
  const y=v=>Y+H*(hi-v)/(hi-lo),t0=series[0].t,t1=series.at(-1).t;
  const x=t=>X+10+(R-X-20)*(t-t0)/Math.max(1,t1-t0);
  const txt=(a,b,s,c='#9fb6cb',anchor='start')=>'<text x="'+a+'" y="'+b+'" font-family="monospace" font-size="11" text-anchor="'+anchor+'" fill="'+c+'">'+e(s)+'</text>';
  const line=(a,b,u,v,c,dash='')=>'<line x1="'+a+'" x2="'+u+'" y1="'+b+'" y2="'+v+'" stroke="'+c+'" stroke-dasharray="'+dash+'"/>';
  let svg='<svg role="img" aria-label="'+(option?'Option quotes and paper levels':'Futures, profile and CVD')+'" viewBox="0 0 '+W+' '+(option?280:365)+'">';
  for(let i=0;i<=4;i++){const p=lo+(hi-lo)*i/4;svg+=line(X,y(p),R,y(p),'#253a50')+txt(X-5,y(p)+4,n(p),'#9fb6cb','end')}
  if(!option){
    const max=Math.max(1,...bins.map(r=>r[1]));
    bins.forEach(([p,v],i)=>{if(p>=lo&&p<=hi){const width=(bins[i+1]?.[0]??(p+.05))-p;
      const h=Math.max(1,Math.min(12,y(p)-y(p+width)));
      svg+='<rect x="630" y="'+(y(p)-h)+'" height="'+h+'" width="'+(155*v/max)+'" fill="#357997"><title>'+e(n(p)+' · '+n(v))+'</title></rect>'}});
    const cv=series.map(b=>b.cvd),mn=Math.min(...cv),mx=Math.max(...cv);
    const cy=p=>340-44*(p-mn)/Math.max(1,mx-mn);
    svg+=txt(10,309,'CVD')+'<polyline fill="none" stroke="#ad97ff" stroke-width="1.8" points="'+series.map(b=>x(b.t)+','+cy(b.cvd)).join(' ')+'"/>'+txt(630,311,n(cv.at(-1)),'#ad97ff');
    series.forEach(b=>{const c=b.gap?'#8593a2':b.c>=b.o?'#50d5a8':'#fb7c84',a=x(b.t);
      svg+=line(a,y(b.h),a,y(b.l),c)+'<rect x="'+(a-4)+'" y="'+y(Math.max(b.o,b.c))+'" width="8" height="'+Math.max(1,Math.abs(y(b.c)-y(b.o)))+'" fill="'+c+'"><title>'+e(time(b.t)+' • Δ '+n(b.delta))+'</title></rect>'});
  }else{
    ['bid','ask','c'].forEach((k,i)=>{svg+='<polyline fill="none" stroke="'+['#54d9bb','#f9b469','#a6bbd4'][i]+'" stroke-width="1.5" points="'+series.map(b=>x(b.t)+','+y(b[k])).join(' ')+'"/>'});
  }
  let last=-10;
  lines.filter(r=>r[1]>0).sort((a,b)=>b[1]-a[1]).forEach(([l,p,c])=>{
    const z=y(p),label=Math.max(last+14,z+3);last=label;
    svg+=line(X,z,789,z,c,'4 3')+line(789,z,798,label-4,c)+txt(801,label,l+' '+n(p),c);
  });
  series.forEach((b,i)=>{if(!(i%Math.ceil(series.length/5)))svg+=txt(x(b.t),264,time(b.t).slice(0,option?8:5),'#a8bed2','middle')});
  return wrap(svg+'</svg>');
}
function renderChart(d,s){
  const a=d.chart,b=a.bars||[],vp=a.vp||{},f=s?.decision||{},r=d.recent;
  const lines=[['POC',vp.poc,'#ffce6b'],['VAH',vp.vah,'#62afff'],['VAL',vp.val,'#62afff'],['Last',s?.ltp,'#eaf1fa']];
  if(r&&r.future===s?.contract)lines.push(['Ref',r.level,'#c6a4ff'],['Invalid',r.invalidation,'#ff8f98']);
  let h='<div class="box"><div class="row"><h3>'+e(s?.contract||'Futures')+' · 5 min</h3><small>'+e(s?.stale?'STALE':time(s?.t))+' · '+n(s?.ltp)+'</small></div>'+
  '<small>Observed volume by price · Purple line below shows CVD · Grey bars contain gaps</small>'+
  chart(b,lines,a.levels||[],false)+'<div class="stats">'+metric('POC',n(vp.poc))+metric('VAH',n(vp.vah))+metric('VAL',n(vp.val))+metric('Delta · 5m',n(b.at(-1)?.delta),col(b.at(-1)?.delta))+metric('CVD',n(a.cvd),col(a.cvd))+metric('Coverage · 5m',b.length?n(b.at(-1).coverage)+'%':'–')+'</div>'+
  '<small>HVN '+e((vp.hvn||[]).slice(0,8).map(n).join(' / ')||'–')+' · LVN '+e((vp.lvn||[]).slice(0,8).map(n).join(' / ')||'–')+' · Gaps '+n(a.gaps)+'</small>'+
  '<small>Prior observed POC '+n(a.prev?.poc)+' '+e(a.prev?.day||'')+(a.naked?' · untouched since connect':'')+' · Confirmations use the preceding 60 minutes, excluding the signal bar.</small>'+
  '<p class="note">'+e(f.status||'Waiting')+' · '+e(f.reason||'No footprint yet')+'</p>'+
  '<small>'+e(f.setup||'')+' '+e(f.side||'')+' '+(f.stack?' · Stack '+f.stack.length+' · Peak ratio '+n(f.ratio)+'× · '+e(f.quality):'')+'</small></div>';
  if(b.length){
    const last=b.slice(-5),px=[...new Set(last.flatMap(v=>v.cells.map(z=>z[0])))].sort((x,y)=>y-x);
    const maps=last.map(v=>new Map(v.cells.map(z=>[z[0],z])));
    const rows=px.map(p=>'<tr><td>'+n(p)+'</td>'+last.map((v,i)=>{
      let z=maps[i].get(p);return z?'<td class="'+(v.buy.includes(p)?'buy':v.sell.includes(p)?'sell':'')+'"><span class="dn">'+n(z[1])+'</span> × <span class="up">'+n(z[2])+'</span>'+(z[3]?' · ?'+n(z[3]):'')+'</td>':'<td>–</td>'}).join('')+'</tr>');
    rows.push(tr(['Delta',...last.map(v=>n(v.delta))]),tr(['Unlocated',...last.map(v=>n(v.volume-v.seen))]));
    h+='<div class="box"><h3>Footprint · Sell × Buy</h3><small>Bins start at the shown price, width '+n(a.width)+' · ? unclassified side · Shading marks the longest diagonal run.</small>'+table(['Price',...last.map(v=>time(v.t).slice(0,5))],rows)+'</div>';
  }
  $('chart').innerHTML=h;
}
function card(r,title){
  if(!r)return '';
  const c=r.side==='CE'?'up':'dn';
  return '<div class="box"><small>'+e(title)+' · '+e(r.quality)+' · '+time(r.created)+' IST · '+e(r.status)+'</small>'+
   '<h3 class="'+c+'">'+e(r.label)+' · '+e(r.contract)+'</h3><p>'+e(r.setup)+' at '+n(r.level)+' · Score '+n(r.score)+'/100 · '+e(r.reason)+'</p>'+
   '<div class="stats">'+metric('Ask trigger',money(r.trigger))+metric('Paper entry',money(r.entry))+metric('Last LTP',money(r.ltp))+metric('Stop • bid',money(r.sl),'dn')+
   r.targets.map((x,i)=>metric('T'+(i+1)+(r.target_no===i+1?' • exit':''),money(x),'up')).join('')+
   metric(r.net!=null?'Net P&L':'Est. open P&L',money(r.net??r.mark),col(r.net??r.mark))+metric('Planned risk',money(r.risk))+metric('T1 reward / risk',n(r.rr))+'</div>'+
   '<small>Entry '+time(r.entered)+' · Exit '+time(r.exited)+' · Target hits '+e(r.hits.map(time).join(' / ')||'–')+' · Ask ceiling incl. slippage '+money(r.ceiling)+'</small>'+
   '<small>'+e(r.expiry)+' · 1 lot × '+n(r.lot)+' · '+e(r.stale?'STALE • ':'')+'Last quote '+time(r.quote_t)+' · Signal LTP '+money(r.signal_ltp)+'</small>'+
   '<small>Futures invalidation '+n(r.invalidation)+' · Prior price levels '+e(r.objectives.map(n).join(' / ')||'none beyond range')+'</small></div>';
}
function render(d){
  const positions=Array.from(panel.querySelectorAll('.scroll')).map(x=>[x.scrollLeft,x.scrollTop]);
  const select=$('sym'),syms=d.symbols.map(s=>s.symbol);
  if(syms.join()!=Array.from(select.options).map(o=>o.value).join()){
    select.replaceChildren(...syms.map(x=>new Option(x,x)));select.value=d.selected;
  }
  const s=d.symbols.find(a=>a.symbol===d.selected),r=d.recent,z=d.stats;
  $('state').textContent=[d.info,d.error,d.paused,s?.stale?'STALE • signals paused':'',d.missing.length?'No matching contract • '+d.missing.join(', '):''].filter(Boolean).join(' | ');
  $('current').innerHTML=card(d.live,'Live paper tracker')+(r&&d.live?.id!==r.id?card(r,'Latest for selected future'):'')+
    (!d.live?'<p>No active paper position or pending entry.</p>':'');
  renderChart(d,s);
  $('orders').innerHTML=r?'<div class="box"><h3>'+e(r.contract)+' · Option premium</h3><small>Green bid · Gold ask · Grey LTP · Targets are projections. The latest 300 samples are shown.</small>'+
    chart(r.option_path.map(([t,bid,ask,c])=>({t,h:Math.max(ask,c),l:Math.min(bid,c),bid,ask,c})),
    [['Trigger',r.trigger,'#8abafa'],['Entry',r.entry,'#c7a7ff'],['SL',r.sl,'#ff8f98'],...r.targets.map((v,i)=>['T'+(i+1),v,'#53d4b0'])],[],true)+'</div>':'';
  $('scanner').innerHTML=table(['Future','Time','LTP','State','Side','Checks'],d.symbols.map(v=>tr([v.symbol,time(v.t),n(v.ltp),v.stale?'STALE':v.decision.status,v.decision.side,v.decision.reason])));
  $('history').innerHTML='<div class="stats">'+metric('Entries',z.entries)+metric('Wins / losses',z.wins+' / '+z.losses)+metric('Win rate',z.closed?n(z.win_rate)+'%':'–')+metric('Net • closed',money(z.net),col(z.net))+
   metric('Drawdown',money(z.drawdown))+metric('Profit factor',n(z.factor))+metric('Expired',z.expired)+metric('Unresolved',z.unresolved)+'</div>'+
   '<small>Closed '+n(z.closed)+' · Flat '+n(z.flat)+' · Avg R:R '+n(z.avg_rr)+' · Avg duration '+n(z.avg_seconds)+' s · Gains '+money(z.profit)+' · Losses '+money(z.loss)+'</small>'+
   '<p class="tiny">'+Object.entries(z.split).map(([k,v])=>e(k)+' '+v.wins+'/'+v.n+' · '+money(v.net)).join(' &nbsp; ')+'</p>'+
   (d.history.length?table(['Date','Signal','Contract','Signal LTP','Entry time','Entry','LTP','Exit time','Exit','Reason','Net','Result'],d.history.map(v=>tr([v.day,time(v.created),v.contract,money(v.signal_ltp),time(v.entered),money(v.entry),money(v.ltp),time(v.exited),money(v.exit),v.reason,money(v.net),v.result||v.status]))):'<p>No signals for this period.</p>')+
   '<small>Latest 100 signals · CSV includes every row for the selected dates.</small>';
  Array.from(panel.querySelectorAll('.scroll')).forEach((x,i)=>{if(positions[i]){x.scrollLeft=positions[i][0];x.scrollTop=positions[i][1]}});
  $('config').textContent='Paper only • '+money(d.limits.capital)+' capital • '+money(d.limits.risk)+' planned risk • '+money(d.limits.costs)+' assumed round-trip costs • '+d.limits.slippage+' tick(s) slippage per side. A score measures agreement between rules. Gaps can exceed planned risk.';
}
let busy=false,all=false,again=false,customDay=false;
async function refresh(){
 if(document.hidden)return;
 if(busy){again=true;return}
 busy=true;
 const mini=panel.hidden,qp=new URLSearchParams({span:$('span').value,symbol:$('sym').value});
 if(all)qp.set('day','all');else if(customDay&&$('date').value)qp.set('day',$('date').value);
 $('csv').href='/api/footdex.csv?'+qp;
 const ac=new AbortController(),timer=setTimeout(()=>ac.abort(),6000);
 try{
   const resp=await fetch('/api/footdex'+(mini?'/live':'?'+qp),{cache:'no-store',signal:ac.signal});
   const d=await resp.json();if(!resp.ok)throw Error(d.error||'Feed unavailable');
   const r=d.live;
   strip.replaceChildren();
   if(r&&!r.stale){
     const btn=document.createElement('button');
     btn.style.borderLeft='4px solid '+(r.side==='CE'?'#53dfb2':'#ff8590');
     btn.textContent='FOOTDEX · PAPER · '+r.quality+' · '+r.label+' · '+r.contract+' · '+r.status+' · Trigger '+money(r.trigger)+' · LTP '+money(r.ltp)+' · SL '+money(r.sl)+' · T1 '+money(r.targets[0]);
     btn.onclick=()=>{document.querySelector('#tabs [data-p="footdex"]').click();panel.scrollIntoView({block:'start'})};
     strip.append(btn);
   }
   if(!mini){if(!all&&!customDay)$('date').value=d.date;render(d)}
 }catch(err){strip.replaceChildren();$('state').textContent='OFFLINE • '+err.message;$('current').replaceChildren();$('chart').replaceChildren();$('orders').replaceChildren()}
 finally{busy=false;clearTimeout(timer);if(again){again=false;setTimeout(refresh,20)}}
}
$('date').onchange=()=>{all=false;customDay=!!$('date').value;refresh()};$('all').onclick=()=>{all=true;$('date').value='';refresh()};
$('sym').onchange=$('span').onchange=$('refresh').onclick=refresh;
document.querySelector('#tabs [data-p="footdex"]').addEventListener('click',()=>setTimeout(refresh,0));
document.addEventListener('visibilitychange',()=>{if(document.hidden)strip.replaceChildren();else refresh()});
setInterval(refresh,3000);refresh();
})();
"""


def replay(file, cfg=None):
    """One JSON object per line. Use chronological observations only, no broker access."""
    engine = None
    last = 0
    with open(file,encoding="utf-8-sig") as stream:
        for i,line in enumerate(stream,1):
            if not line.strip():
                continue
            row = json.loads(line)
            c, q = Contract(**row["contract"]), Quote(**row["quote"])
            ts = row.get("received",q.t)
            if ts<last:
                raise ValueError("Time went backwards on line "+str(i))
            last = ts
            if engine is None:
                engine = Engine(cfg=cfg,now=ts)
            engine.process(c,q,ts)
    if not engine:
        raise ValueError("Empty replay")
    engine.cancel("End of replay",last)
    rows = engine.log.rows()
    return {"stats":perf(rows),"signals":rows}


if __name__=="__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    g = parser.add_mutually_exclusive_group(required=True)
    g.add_argument("--replay",metavar="TICKS.jsonl")
    args = parser.parse_args()
    print(json.dumps(replay(args.replay,Settings.env()),ensure_ascii=False,indent=2))

