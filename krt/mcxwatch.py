"""MCX observations and a forward paper comparison. No trading or alert transport."""
import math
import pandas as pd
from .fastfeed import price,recent
from .pulse import feed_time

FUTURES = {}
SAMPLE = {}
STUDY = {}
MOMENT = 0


def complete(m1, minutes, now, step=1):
    if m1 is None or m1.empty:
        return pd.DataFrame(columns=["open","high","low","close","volume"])
    base = m1[~m1.index.duplicated(keep="last")].sort_index()
    base = base.loc[base.index+pd.Timedelta(minutes=step)<=now]
    grouped = base.resample(f"{minutes}min",origin="start_day",offset="9h",label="left",closed="left")
    bars = grouped.agg({"open":"first","high":"max","low":"min","close":"last","volume":"sum"})
    good = grouped.count().min(axis=1).eq(minutes//step)
    return bars.loc[good & (bars.index+pd.Timedelta(minutes=minutes)<=now)].dropna()


# One producer (tick_loop). Readers only see immutable snapshots per symbol.
_TAPE = {}


def update(names, quotes, now, universe):
    from .pulse import pct
    for tk,sym in names.items():
        if sym not in universe:
            continue
        q = quotes.get(str(tk)) or quotes.get(tk) or {}
        ts, p = feed_time(q,now,30), price(q.get("ltp"))
        if (ts is None or not p or q.get("exchange") not in (None,"MCX")
                or str(q.get("symbolToken",tk))!=str(tk)):
            continue
        prev = _TAPE.get(sym) or {}
        same = prev.get("token")==str(tk) and prev["ts"].date()==ts.date()
        if same and prev["ts"]>=ts:
            continue
        if not same or (ts-prev["ts"]).total_seconds()>60:
            prev = {}
        hist = [(t,v) for t,v in prev.get("hist",[]) if 0<(ts-t).total_seconds()<=180]
        hist.append((ts,p))
        drop = (p/max(v for _,v in hist)-1)*100
        jump = (p/min(v for _,v in hist)-1)*100
        change = pct(q,p)
        drift = (p/hist[0][1]-1)*100
        kind = ("CRASH" if drop<=-1 and drift<0 else "SURGE" if jump>=1 and drift>0
                else "CRASH" if change is not None and change<=-3 and drift<=0
                else "SURGE" if change is not None and change>=3 and drift>=0 else None)
        last = dict(prev.get("last",{}))
        event = prev.get("event") if kind==prev.get("kind") else None
        if (kind and kind!=prev.get("kind") and
                (kind not in last or (ts-last[kind]).total_seconds()>=180)):
            last[kind] = ts
            event = dict(id=f"MCX|{sym}|{tk}|{kind}|{ts}",symbol=sym,kind=kind,exch="MCX",
                         pct=round(change,2) if change is not None else None,
                         stamp=ts.strftime("%H:%M:%S"),drop=round(drop,2),jump=round(jump,2))
        FUTURES[sym] = ts,p
        _TAPE[sym] = dict(ts=ts,token=str(tk),hist=hist,kind=kind,event=event,last=last,
                          move=dict(pct=change,drift=round(drift,3),n=len(hist),stamp=str(ts)))


def tape(now):
    moves, events = {}, []
    for sym, r in _TAPE.copy().items():
        if not recent(r["ts"],now+pd.Timedelta(seconds=2),32):
            continue
        moves[sym] = r["move"]
        if r.get("event") and recent(r["last"][r["kind"]],now+pd.Timedelta(seconds=2),47):
            events.append(r["event"])
    return moves, events


def contracts(inst, CM, now):
    """Watch both ATM sides even if the three-minute scanner has no qualifying trade."""
    out = {}
    for name in CM.CFG["watch"]:
        stamp, spot = FUTURES.get(name,(None,None))
        if not spot or not recent(stamp,now+pd.Timedelta(seconds=2),32):
            continue
        for side in ("CE","PE"):
            for base in dict.fromkeys((CM.CFG["trade_mini"].get(name,name),name)):
                choices = []
                for r in (inst.get("mcx_opt") or {}).get(base,[]):
                    if len(r)<7 or r[6]!="MCX" or r[4]!=side or not r[0] or not price(r[3]):
                        continue
                    if str(r[2]) < str((now+pd.Timedelta(days=2)).date()):
                        continue
                    strike = float(r[3])
                    if strike > spot*20:
                        strike /= 100
                    if abs(strike/spot-1) <= .2:
                        choices.append((str(r[2]),abs(strike-spot),strike,r))
                if not choices:
                    continue
                exp,_,strike,r = min(choices,key=lambda x:x[:3])
                lot = CM.COMM.get(base,(r[5],))[0]
                if not price(lot):
                    continue
                # v233: ATM + the next OTM strike, and they can raise a Rising alert (observe=False). Before, these rows were
                # watch-only, so after the stock market closed almost nothing could reach "Today's rising alerts" in the evening.
                same = sorted((c for c in choices if c[0]==exp), key=lambda c: c[2])
                otm = [c for c in same if (c[2]>strike if side=="CE" else c[2]<strike)]
                otm = (otm[0] if side=="CE" else otm[-1]) if otm else None
                for lab,(_,_,k_,r_) in (("ATM",(exp,0,strike,r)),)+((("OTM",otm),) if otm else ()):
                    tk = str(r_[0])
                    out[tk] = dict(symbol=name,contract=r_[1],strike=k_,side=side,token=tk,expiry=exp,lot=lot,
                                   source=f"MCX {lab} · "+base,exch="MCX",mcx_watch=True,observe=False,sl=None,targets=[])
                break
    return out


def panel(CM, tr, now, watched, observed):
    from . import mannan as MN
    live = bool(CM.mcx_open(now))
    cards, fresh, issues = [], [], []
    if live:
        for c in watched.values():
            if c.get("exch")!="MCX" or c.get("date")!=str(now.date()) or not c.get("token"):
                continue
            p = observed("MCX",c["token"])
            if not p or p!=c.get("ltp") or str(c.get("expiry") or "")[:10]<str(now.date()):
                continue
            cards.append(dict(symbol=c.get("symbol"),side=c.get("side"),strike=c.get("strike"),token=c["token"],
                              ltp=p,exch="MCX",expiry=c.get("expiry"),chg3m=c.get("premium_move"),source=c.get("source"),
                              time=c.get("seen_at"),preview=True,why=["Premium watch only"]))
        for r in CM.STATE.get("rows") or []:
            valid = recent(r.get("data_time"),now,300)
            if not valid:
                issues.append(str(r.get("name"))+" · "+str(r.get("error") or "chart pending")[:60])
                continue
            b = r.get("best") or {}
            record = next((x for x in tr.get("comm",[]) if x.get("market")==r.get("name")),{})
            test = record.get("trend_test") or {}
            mn = next((x for x in MN.STATE["CMD"].get("rows",[]) if x.get("symbol")==r.get("name")
                       and x.get("frame")==r.get("data_time")), {})
            fresh.append(dict(symbol=r.get("name"),regime=r.get("regime"),name=b.get("name"),side=b.get("side"),
                              mannan=mn.get("checks") or {},
                              stage=b.get("stage"),score=b.get("score"),checks=r.get("checks") or {},
                              reason=(b.get("why_not") or [])[:2],at=str(r["data_time"])[11:16],
                              trend=test if record.get("frame")==r["data_time"] else {}))
    cards.sort(key=lambda x:x["chg3m"] or 0,reverse=True)
    return dict(open=live,watch=cards,charts=fresh,issues=issues,compare=dict(STUDY),expected=len(CM.CFG["watch"]))


def trend_test(fr, side):
    """§10.4 challenger. Closed bars only. Never change a recorded entry or exit."""
    fail = lambda msg: dict(ok=False,side=side,why=[msg],checks={})
    if side not in ("CE","PE"):
        return fail("Direction pending")
    try:
        now = pd.Timestamp(fr["data_time"])
        f,m,h = (fr[k] for k in ("5M","15M","1H"))
        sign = 1 if side=="CE" else -1
        for bars,mins,minimum in ((f,5,25),(m,15,55),(h,60,22)):
            if len(bars)<minimum or bars.index.has_duplicates or not bars.index.is_monotonic_increasing:
                return fail(f"{mins}m history pending")
            if bars.index[-1]+pd.Timedelta(minutes=mins) != now.floor(f"{mins}min"):
                return fail(f"{mins}m close pending")
        today = f[f.index.date==now.date()]
        if len(today)<3 or not price(today.volume.sum()):
            return fail("Session volume pending")
        e20,e50 = [m.close.ewm(span=n,adjust=False).mean() for n in (20,50)]
        one = h.close.ewm(span=20,adjust=False).mean()
        close,vol = float(f.close.iloc[-1]),float(f.volume.iloc[-1])
        tp = (today.high+today.low+today.close)/3
        vwap = float((tp*today.volume).sum()/today.volume.sum())
        atr = pd.concat([f.high-f.low,(f.high-f.close.shift()).abs(),(f.low-f.close.shift()).abs()],axis=1).max(axis=1).tail(14).mean()
        basevol = float(f.volume.iloc[-21:-1].median())
        if not price(atr) or not price(basevol):
            return fail("ATR / volume pending")
        e5 = f.close.ewm(span=20,adjust=False).mean().iloc[-1]
        checks = {
            "15m trend":sign*(e20.iloc[-1]-e50.iloc[-1])>0 and sign*(e20.iloc[-1]-e20.iloc[-4])>0,
            "1h slope":sign*(one.iloc[-1]-one.iloc[-2])>0,
            "VWAP":sign*(close-vwap)>0,
            "5m follow-through":sign*(close-f.close.iloc[-2])>0 and sign*(close-f.open.iloc[-1])>0,
            "Volume":vol>=basevol,
            "Extension":0<=sign*(close-e5)<=2*atr}
        checks = {k:bool(v) for k,v in checks.items()}
        why = [k for k,v in checks.items() if not v]
        return dict(ok=not why,side=side,why=why,checks=checks,vol_ratio=round(vol/basevol,2))
    except (TypeError,IndexError,KeyError,ValueError,AttributeError,ArithmeticError):
        return fail("Incomplete chart")


def compare(log):
    """Paired filter comparison on closed §10.4 paper tickets labelled at entry, before charges."""
    summary = {}
    for key in ("all","filtered"):
        seen, results = set(),[]
        for c in log:
            if c.get("engine")!="COMMODITY" or "§10.4" not in str(c.get("lead")) or "trend_pass" not in c:
                continue
            if key=="filtered" and not c["trend_pass"]:
                continue
            if c.get("id") in seen or c.get("status") in ("OPEN","VOID","CANCELLED") or not c.get("closed_at"):
                continue
            try:
                p = float(c["pnl"])
            except (ValueError,KeyError,TypeError):
                continue
            if math.isfinite(p):
                results.append(p)
                seen.add(c["id"])
        summary[key] = dict(n=len(results),wins=sum(v>0 for v in results),gross=round(sum(results),2))
    return summary
