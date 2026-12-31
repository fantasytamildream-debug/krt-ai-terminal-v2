"""Rising board. Pure snapshots of the server's observations, no broker requests."""
from collections import Counter
from datetime import date
from math import isfinite
from .fastfeed import price

INDEX = {"NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX", "MIDCPNIFTY"}
GAMMA = ("Gamma Unwind Classic", "Gamma blast", "Gamma V3 (GEX)",
         "Gamma unwind V3", "👑 Mannan Gamma Unwind", "V4 🥉 Gamma Squeeze")


def venue(x):
    return x.get("exch") or ("BFO" if x.get("symbol") == "SENSEX" else "NFO")


def identity(x):
    return venue(x), str(x.get("token"))


def age_min(t, row):
    try:
        hm = str(row["time"])[-8:] if " " in str(row["time"]) else str(row["time"])
        h, m = map(int, hm.split(":")[:2])
        if 0 <= h < 24 and 0 <= m < 60:
            return (t.hour - h) * 60 + t.minute - m
    except (KeyError, TypeError, ValueError):
        pass
    return -1


def candidates(calls, early, now, nse, mcx, duplicate, early_limit):
    day = str(now.date())
    for c in calls:
        if not isinstance(c, dict) or not c.get("token") or c.get("date") != day:
            continue
        if c.get("status") != "OPEN" or c.get("hits") or c.get("hit") or c.get("kind") == "PICK" or duplicate(c):
            continue
        if not (mcx if venue(c) == "MCX" else nse):
            continue
        if c.get("shadow_code") in ("Q_REMOVED", "Q_DUP", "Q_DUP_ANY"):
            continue
        if c.get("observe") and not str(c.get("source") or "").startswith("Gamma Unwind"):
            continue
        yield c, None
    for r in early if nse else ():
        o = r.get("opt") or {}
        if (r.get("date") != day or not 0 <= age_min(now, r) <= early_limit
                or not o.get("token") or r.get("side") not in ("BUY", "SELL")):
            continue
        side = "CE" if r["side"] == "BUY" else "PE"
        if (o.get("side") or o.get("type") or side) != side:
            continue
        yield dict(o, symbol=r.get("symbol"), time=r["time"], side=side,
                   id=f"E|{r.get('symbol')}|{r['time']}", status="OPEN",
                   source=f"🐋 Institution early · vol {r.get('mult')}×"), r


def history(c, proven):
    # A joined call retains one outcome in the ledger. Use the strongest
    # qualifying contributor's own record, without counting that outcome twice.
    recent, tiers = proven.get("recent") or {}, proven.get("tiers") or {}
    main = c.get("source") or c.get("lead") or c.get("kind") or "Strategy"
    def one(src):
        tr = dict(tiers.get(src) or {})
        m = recent.get(src) or {}
        if m.get("n", 0) >= 5 or not tr:
            tr.update({k:m.get(k) for k in ("win","n","net")})
        n, win, net = tr.get("n") or 0, tr.get("win") or 0, tr.get("net") or 0
        hw = n >= 5 and win >= 60 and net > 0
        tr.update(hw=hw,record=src,losing=net < 0,
                  review=not hw and tr.get("tier") in ("RETIRED","REMOVED"))
        if hw or (n >= 5 and net < 0):
            tr["tier"] = "STAR" if hw else None
        return tr
    return max((one(s) for s in [main]+list(c.get("sources") or []) if isinstance(s,str)),
               key=lambda t:(t["hw"], not t["review"], not t["losing"], t.get("win") or 0))


def board(calls, early, now, *, nse, mcx, duplicate, observed, proven, live,
          ctx, direction, rate, cfg, risk_cap=2500, last_mcx="23:30", eod="23:45"):
    counts = Counter()
    checked = 0
    best = {}
    day = str(now.date())
    hm = now.strftime("%H:%M")
    momentum = {identity(r):r.get("chg3m") for r in live if r.get("state") in ("RISING","STRONG") or r.get("burst")}
    limit = min(2500.,price(risk_cap) or 2500.)
    for c, event in candidates(calls,early,now,nse,mcx,duplicate,cfg["early_min"]):
        checked += 1
        try:
            ex, token = identity(c)
            com = ex == "MCX"
            sym, side = c.get("symbol") or c.get("market"), c.get("side")
            if not sym or side not in ("CE","PE") or ex not in ("BFO","NFO","MCX") or not price(c.get("strike")):
                counts["contract"] += 1
                continue
            exp = str(c.get("expiry") or "")[:10]
            if len(exp)!=10 or exp < day or date.fromisoformat(exp).isoformat()!=exp:
                counts["expiry"] += 1
                continue
            age = age_min(now,c)
            gs = bool(c.get("good_src"))                     # v267: call from a strategy that is working (since 29-12) → shown in Rising all day while still open
            if age < 0 or age > (120 if gs else 45):          # v268: ⭐ good-strategy call stays max 2 h (was all day → one stale card lit for hours)
                counts["age"] += 1
                continue
            p = price(observed(ex,token))
            if not p:
                counts["quote"] += 1
                continue
            entry, lot = price(c.get("entry")), price(c.get("lot"))
            sl = price(c.get("sl"))
            target = [price(v) for v in (c.get("targets") or [])][:3]
            if event:
                entry = p
                sl = round(p*.85,2)
            if not entry or not lot or not 0 < sl < p or (target and p >= target[0]):
                counts["plan / SL / T1"] += 1
                continue
            if not all(y > x for x,y in zip(target,target[1:])):
                counts["targets"] += 1
                continue
            fe = (p/entry-1)*100
            if fe < (-5.0001 if gs else -3.0001) or fe > (8.0001 if gs else 5.0001):   # v268: −9 % from entry = entry no longer valid → hide
                counts["entry"] += 1
                continue
            m = momentum.get((ex,token))
            if m is not None and not isfinite(float(m)):
                m = None
            tr = history(c,proven)
            q,tier,conf,parts = rate(sym,side=="CE",com,ctx,direction,tr,fe,age,m,early=event)
            if q < cfg["min_q"] and not (gs and q >= 4):
                counts["rating"] += 1
                continue
            reasons = []
            if not com and ctx.get("nifty") is None:
                reasons.append("market data pending")
            if target and target[0] <= p*1.02:
                reasons.append("too close to T1")
            if event or not target:
                reasons.append("premium model only")
            if c.get("shadow") or c.get("observe") or c.get("grade")=="C" or c.get("risk_ok") is False:
                reasons.append(str(c.get("shadow_code") or "confirmation pending"))
            if (c.get("desk") or {}).get("verdict") in ("SKIP","AVOID","WAIT"):
                reasons.append("desk "+c["desk"]["verdict"])
            risk = (p*1.02-sl)*lot
            if risk > limit + .001:
                reasons.append(f"1 lot ₹{risk:,.0f} > ₹{limit:,.0f}")
            if com and hm>last_mcx or not com and not c.get("hold_until") and hm>"14:30":
                reasons.append("entry window closed")
            if any(k in ("Market","Sector","Stock") and pts < 0 for k,pts,*_ in parts):
                reasons.append("against trend")
            if com and not (ctx.get("mcx") or {}).get(sym):
                reasons.append("futures quote pending")
            if tr.get("review") or c.get("review_negative"):
                reasons.append("record under review")
            if tr.get("losing"):
                reasons.append(f"{tr.get('win')}% win · ₹{tr['net']:,} / {tr['n']} · negative P/L")
            # v253 quality gates (user: fewer reversals): reward must beat risk, weak strategies demoted
            rr = (target[0]-p)/(p-sl) if target and p > sl else None
            if rr is not None and rr < 1:
                reasons.append(f"R:R 1:{rr:.1f} — T1 SL-ஐ விட நெருக்கம்")
                q = min(q, 6.4)
                tier, conf = ("WEAK", "LOW") if q >= 5 else (tier, conf)
            w_, n_, net_ = tr.get("win"), tr.get("n") or 0, tr.get("net") or 0
            if n_ >= 15 and w_ is not None and w_ < 40:
                reasons.append(f"strategy {w_}% win ({n_} calls) — பலவீனம்")
                q = min(q, 6.4)
                tier, conf = ("WEAK", "LOW") if q >= 5 else (tier, conf)
            if q < 6.5:
                reasons.append("rating < 6.5")
            if reasons and q >= 8:
                q,tier,conf = 7.9,"STRONG","MEDIUM"
            src = c.get("source_label") or c.get("source") or tr["record"]
            if gs:
                src = "⭐ " + str(src)
            if tr["record"] != src and not event:
                parts[0][2] = tr["record"]+" · "+parts[0][2]
            row = dict(id=c.get("id"),kind="EARLY" if event else "CALL",symbol=sym,
                       segment="MCX" if com else "INDEX" if sym in INDEX else "STOCK",
                       strike=c.get("strike"),side=side,entry=entry,ltp=p,sl=sl,targets=target,lot=lot,
                       expiry=exp,contract=c.get("contract"),token=token,exch=ex,
                       time=str(c.get("time") or "")[:5],src=src,status="OPEN",
                       q=q,tier=tier,conf=conf,parts=parts,fe=round(fe,1),age=age,mom=m,
                       hw=tr["hw"],warn=" · ".join(reasons) or None,watch=bool(reasons),rr=None if rr is None else round(rr,2),
                       edge=dict(name=tr.get("record"),win=w_,n=n_,net=round(net_),
                                 hot=bool(not event and n_>=10 and (w_ or 0)>=60 and net_>0),
                                 clean=not any(x.startswith(("R:R","1 lot","desk","against","entry window","record under")) for x in reasons)),
                       hold=c.get("hold_until"),exit=eod if com else "15:20",good=gs)
            key = ex,token
            old = best.get(key)
            if old:
                counts["duplicate"] += 1
            if not old or (not row["watch"],q,-age) > (not old["watch"],old["q"],-old["age"]):
                best[key] = row
        except (KeyError,IndexError,TypeError,ValueError,ArithmeticError,AttributeError):
            counts["invalid row"] += 1
    rows = sorted(best.values(),key=lambda r:(-r["q"], r["watch"],r["age"]))
    return dict(rows=rows[:cfg["keep"]],checked=checked,dir=direction,
                t=now.strftime("%H:%M:%S"),reasons=dict(counts),eligible=len(rows))
