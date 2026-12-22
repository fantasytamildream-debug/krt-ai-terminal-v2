"""Paper account. Read only exchange quotes. No order API or external publishing."""
from copy import deepcopy
import re
import pandas as pd
from .fastfeed import price, clock

FIELDS = ("id kind date time status symbol strike side expiry lot lots entry sl "
          "targets hits exit exit_time ltp pnl_lot from_src updated paper_tick").split()
PENDING = "Angel fresh quote கிடைக்கவில்லை. பழைய விலையில் பதிவு செய்யவில்லை. மீண்டும் முயற்சி செய்யுங்க."


def book(C):
    if not C.CALLS_LOCK.acquire(timeout=1.5):
        return {"ok": False, "msg": "பதிவுகள் update ஆகின்றன"}
    try:
        stored = C.STORE.load().get("calls") or {}
        rows = [deepcopy({k: c[k] for k in FIELDS if k in c}) for c in stored.values()
                if isinstance(c,dict) and c.get("kind") == "PICK" and c.get("id")]
        partial = bool(getattr(C.STORE, "load_failed", False) or getattr(C.STORE, "error", None))
    finally:
        C.CALLS_LOCK.release()
    now = clock()
    for row in rows:
        hits = row.get("hits")
        row["hits"] = [x for x in hits if isinstance(x,str)] if isinstance(hits,list) else []
        if row.get("status") in C.OPEN and row.get("paper_tick"):
            try:
                row["quote_age"] = max(0, int((now - pd.Timestamp(row["paper_tick"])).total_seconds()))
            except (ValueError, TypeError, OverflowError):
                pass
    return dict(ok=True, rows=rows, date=str(now.date()), time=str(now.time()), partial=partial)


def quote(row, q, now):
    """Validate contract, exchange and exchange feed timestamp. Never move a pick backwards."""
    if not isinstance(q,dict) or not price(q.get("ltp")):
        return None
    if (q.get("exchange") and q["exchange"] != (row.get("exch") or "NFO")
        or q.get("symbolToken") and str(q["symbolToken"]) != str(row.get("token"))
        or q.get("tradingSymbol") and row.get("contract") and q["tradingSymbol"] != row["contract"]):
        return None
    raw = q.get("exchFeedTime") or q.get("exchTradeTime")
    if not raw:
        return None
    try:
        stamp = pd.to_datetime(raw,dayfirst=not str(raw)[:4].isdigit(),errors="coerce")
        if pd.isna(stamp):
            return None
        if stamp.tzinfo:
            stamp = stamp.tz_convert("Asia/Kolkata").tz_localize(None)
        if stamp.date()!=now.date() or not -2 <= (now-stamp).total_seconds() <= 45:
            return None
        if row.get("paper_tick") and stamp < pd.Timestamp(row["paper_tick"]):
            return None
        return price(q["ltp"]), str(stamp.floor("s"))
    except (TypeError, ValueError, OverflowError):
        return None


def resolve(data, instruments):
    """Only look up the full option table if a card omits details."""
    row = dict(data)
    token = str(row.get("token") or "")
    symbol = str(row.get("symbol") or "").strip().upper()
    ex = row.get("exch")
    if not token or not symbol or ex and ex not in ("NFO","BFO","MCX"):
        return None
    if not all(row.get(k) for k in ("exch","contract","lot","strike","side","expiry")):
        inst = instruments()
        found = []
        for group in ("opts","mcx_opt"):
            for r in (inst.get(group) or {}).get(symbol,[]):
                if (len(r)>=7 and str(r[0])==token and (not ex or ex==r[6])
                    and (not row.get("side") or row["side"]==r[4])
                    and (not row.get("strike") or price(row["strike"])==price(r[3]))
                    and (not row.get("contract") or row["contract"]==r[1])):
                    found.append(r)
        if len(found)!=1:
            return None
        r = found[0]
        row.update(contract=r[1], expiry=r[2], strike=r[3], side=r[4], lot=r[5], exch=r[6])
    if row.get("side") not in ("CE","PE") or not price(row.get("strike")):
        return None
    raw_lots = row.get("lots",1)
    if not str(raw_lots).isdigit() or not 1<=int(raw_lots)<=9007199254740991:
        return None
    if not price(row["lot"]) or not price(row["lot"]).is_integer():
        return None
    if not re.fullmatch(r"[A-Za-z0-9_.&+ -]{1,80}",str(row["contract"])):
        return None
    row.update(symbol=symbol, token=token, lot=int(float(row["lot"])), lots=int(raw_lots),sl=price(row.get("sl")))
    return row


def submit(C, action, data, get_angel, instruments):
    def result(ok,msg,c=None):
        return dict(ok=ok,msg=msg,id=(c or {}).get("id"),call=deepcopy(c))
    if not isinstance(data,dict):
        return result(False,"Paper data தவறு")
    cid = str(data.get("id") or "")
    if action == "cancel":
        ok = C.cancel_pick(cid,clock())
        with C.CALLS_LOCK:
            return result(ok,"Cancel ஆச்சு" if ok else "Open paper trade இல்லை",
                          C.STORE.load()["calls"].get(cid) if ok else None)
    if action == "exit":
        with C.CALLS_LOCK:
            row = dict(C.STORE.load()["calls"].get(cid) or {})
        if row.get("kind")!="PICK" or row.get("status") not in C.OPEN:
            return result(False,"Open paper trade இல்லை")
    elif action == "pick":
        try:
            row = resolve(data,instruments)
        except Exception:
            row = None
        if not row:
            return result(False,"Contract / expiry / lot விவரம் சரியில்லை. புதிய strike தேர்ந்தெடுங்க.")
        if row.get("request_id"):
            with C.CALLS_LOCK:
                prev = C.pick_retry(C.STORE.load()["calls"],row)
                if prev:
                    return result(True,"ஏற்கெனவே பதிவாகியுள்ளது",prev)
        now = clock()
        if not C.pick_hours(row,now):
            return result(False,"Paper entry நேரம் முடிந்தது அல்லது market திறக்கவில்லை")
        exp = str(row["expiry"])[:10]
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}",exp) and exp < str(now.date()):
            return result(False,"Expiry முடிந்துவிட்டது")
    else:
        return result(False,"Unknown paper action")
    try:
        ag = get_angel()
        if ag.paused("quote"):
            return result(False,PENDING)
        with ag.interactive():
            tk = str(row["token"])
            q = ag.quotes({row.get("exch") or "NFO":[tk]}).get(tk)
        now = clock()
        tick = quote(row,q,now)
    except Exception:
        tick = None
    if not tick:
        return result(False,PENDING)
    px, stamp = tick
    if action == "exit":
        ok,msg = C.exit_pick(cid,px,now,tick=stamp)
        with C.CALLS_LOCK:
            return result(ok,msg,C.STORE.load()["calls"].get(cid) if ok else None)
    row["paper_tick"] = stamp
    c,msg = C.add_pick(row,px,now,row["lots"])
    return result(bool(c),msg,c)
