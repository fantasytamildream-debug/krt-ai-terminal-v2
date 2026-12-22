"""KRT v227. Offline, deterministic strategy comparison. No broker or order APIs.

Use only closed intraday observations. Select a single filter using older days.
Validate it on later days and freeze it before collecting forward paper results.
A validated filter changes ordering within a grade, never eligibility or quantity.
"""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import math
import time

# Replace whole snapshots. Fast read paths never wait for history analysis.
SNAPSHOT = {}
FEED = {}

INDICES = {"NIFTY", "BANKNIFTY", "SENSEX", "FINNIFTY", "MIDCPNIFTY", "BANKEX"}
OPEN = {"OPEN", "LIVE", "RUNNING", "T1 HIT", "T2 HIT", "T3 HIT", "T4 HIT"}
INVALID = {"", "VOID", "CANCELLED", "CANCELED", "NO OPTION", "REJECTED", "PENDING", "MISSED", "EXPIRED"}
IST = timezone(timedelta(hours=5, minutes=30))
RULES = {"ce": "CE", "pe": "PE", "am": "Before 12:00", "pm": "From 12:00",
         "vol": "Volume ≥ 1.5×", "spread": "Spread ≤ 1%"}
MAX_DAYS = 120
MIN_FORWARD = 12
MIN_MATCHES = 8


def num(value):
    if isinstance(value, bool):
        return None
    try:
        x = float(value)
        return x if math.isfinite(x) else None
    except (ValueError, TypeError, OverflowError):
        return None


def minute(day, stamp):
    if not stamp:
        return ""
    s = str(stamp).strip()
    try:
        if len(s) <= 8 and ":" in s:
            s = str(day)[:10] + " " + s
        dt = datetime.fromisoformat(s)
        if dt.tzinfo:
            dt = dt.astimezone(IST)
        return dt.strftime("%Y-%m-%d %H:%M")
    except (ValueError, OverflowError):
        return ""


def source(c):
    if c.get("engine") and c.get("lead") and c.get("market"):
        return "Trident " + str(c["engine"]) + " · " + str(c["lead"])
    if c.get("src_rise") or "|RJ|" in str(c.get("id")):
        return "Rising Jackpot"
    return str(c.get("source") or c.get("source_label") or c.get("kind") or "").strip()


def group(c):
    sym = c.get("symbol") or c.get("market")
    seg = "MCX" if c.get("exch") == "MCX" or c.get("seg") == "MCX" else "Index" if sym in INDICES else "Stock"
    return seg + " · " + source(c)[:100]


def features(c):
    t = str(c.get("time") or "")[:5]
    v, s = num(c.get("vol_ratio")), num(c.get("spread_pct"))
    return dict(ce=c.get("side") == "CE", pe=c.get("side") == "PE",
                am=bool(t) and t < "12:00", pm=t >= "12:00",
                vol=v is not None and v >= 1.5, spread=s is not None and 0 <= s <= 1)


def eligible(c):
    return (c.get("kind") != "PICK" and c.get("side") in ("CE", "PE") and c.get("id")
            and (c.get("symbol") or c.get("market")) and source(c)
            and c.get("shadow_code") != "Q_DUP_ANY" and "|IMM" not in str(c["id"])
            and "already called today" not in str(c.get("shadow_why") or "").lower())


def net(c, fee_fn=None):
    """Use stored after-cost figures first. Never deduct a fee twice."""
    for tag in ("net_lot", "pnl_net"):
        value = num(c.get(tag))
        if value is not None:
            return value, False
    gross = num(c.get("pnl_lot", c.get("pnl")))
    if gross is None:
        return None, False
    cost = num(c.get("charges", c.get("cost")))
    if cost is None and fee_fn:
        try:
            cost = num(fee_fn(c))
        except (TypeError, ValueError, ArithmeticError):
            pass
    estimated = cost is None or cost < 0
    return gross - (60 if estimated else cost), estimated


def history(calls, cutoff, fee_fn=None):
    """Return one independent record per source, contract and entry minute."""
    stop = minute("", cutoff)
    start = (datetime.fromisoformat(stop) - timedelta(days=MAX_DAYS)).isoformat()[:10]
    data, seen, duplicate = defaultdict(list), set(), set()
    skipped = estimated = 0
    for c in calls:
        if not isinstance(c, dict) or not eligible(c) or c.get("status") in OPEN:
            continue
        if str(c.get("status") or "").upper() in INVALID or c.get("hold_days"):
            continue
        day = str(c.get("date") or "")[:10]
        if not start <= day <= stop[:10]:
            continue
        a = minute(day, c.get("time"))
        b = minute(day, c.get("exit_time") or c.get("closed_at") or c.get("closed"))
        if not a or not b or a[:10] != day or b[:10] != day or b < a or b >= stop:
            skipped += 1
            continue
        if not all((num(c.get(k)) or 0) > 0 for k in ("entry", "lot")) or (num(c.get("exit")) or 0) <= 0:
            skipped += 1
            continue
        key = group(c)
        contract = c.get("contract") or c.get("token") or (c.get("symbol"), c.get("strike"), c.get("expiry"))
        uid = (key, str(c["id"]))
        same = (key, a, str(contract), c.get("side"))
        if uid in seen or same in duplicate:
            skipped += 1
            continue
        pnl, fallback = net(c, fee_fn)
        if pnl is None:
            skipped += 1
            continue
        seen.add(uid)
        duplicate.add(same)
        estimated += int(fallback)
        data[key].append(dict(start=a, end=b, pnl=pnl, flags=features(c), shadow=bool(c.get("shadow"))))
    for rows in data.values():
        rows.sort(key=lambda r: (r["end"], r["start"]))
    return data, skipped, estimated


def stats(rows):
    n, wins, gain, loss, equity, peak, dd = len(rows), 0, 0, 0, 0, 0, 0
    for r in rows:
        p = r["pnl"]
        wins += p > 0
        gain += max(0, p)
        loss += max(0, -p)
        equity += p
        peak = max(peak, equity)
        dd = max(dd, peak - equity)
    # Wilson 95% lower bound on the observed proportion, used to penalise small samples.
    if n:
        q, z = wins/n, 1.96
        lower = (q + z*z/(2*n) - z*math.sqrt((q*(1-q)+z*z/(4*n))/n))/(1+z*z/n)
    return dict(n=n, days=len({r["start"][:10] for r in rows}), wins=wins,
                win=round(100*wins/n, 1) if n else None, lower=round(max(0, lower)*100, 1) if n else None,
                avg=round(equity/n, 2) if n else None, net=round(equity, 2), dd=round(dd, 2),
                pf=round(gain/loss, 2) if loss else None)


def compare(rows, rule):
    picked = [r for r in rows if r["flags"].get(rule)]
    return {"base": stats(rows), "pick": stats(picked)}


def better(report, minimum):
    a, b = report["base"], report["pick"]
    return (b["n"] >= minimum and b["days"] >= 3 and b["n"] < a["n"]
            and b["n"] >= 0.25*a["n"] and b["net"] > max(0, a["net"])
            and b["avg"] > a["avg"] and b["win"] > a["win"] and b["lower"] > a["lower"]
            and b["dd"] <= a["dd"] and (b["pf"] is None or b["pf"] >= 1.2))


def propose(rows):
    """Choose using the training portion only. Never search the holdout for a winner."""
    days = sorted({r["start"][:10] for r in rows})
    if len(days) < 10 or len(rows) < 36:
        return None
    split = days[int(len(days)*0.65)]
    train = [r for r in rows if r["end"][:10] < split]
    test = [r for r in rows if r["start"][:10] >= split]
    if len(train) < 20 or len(test) < 12:
        return None
    choices = []
    for rule in RULES:
        score = compare(train, rule)
        if better(score, 12):
            choices.append((score["pick"]["net"],score["pick"]["lower"],rule))
    if not choices:
        return None
    rule = max(choices)[2]
    holdout = compare(test, rule)
    if not better(holdout, MIN_MATCHES):
        return None
    return {"rule": rule, "split": split, "valid": holdout, "train_n":len(train)}


def review(calls, prior, now, fee_fn=None):
    """Pure transition from the previously saved trials. All timestamps are IST."""
    stamp = minute("", now)
    data, skipped, estimated = history(calls, stamp, fee_fn)
    plans, report = {}, {}
    for key, rows in data.items():
        base, last = stats(rows), stats(rows[-12:])
        weak = base["n"] >= 12 and (base["net"] <= 0 or last["net"] < 0)
        previous = (prior or {}).get(key) or {}
        record = dict(previous) if isinstance(previous, dict) else {}
        mode = record.get("mode")
        if mode not in ("TRIAL","ACTIVE","ROLLBACK") or record.get("rule") not in RULES:
            record = {}
        if record and (not minute("",record.get("since")) or not minute("",record.get("changed"))
                       or not record["since"] <= record["changed"] <= stamp):
            record = {}
        progress = None
        if record.get("mode") in ("TRIAL","ACTIVE"):
            future = [r for r in rows if r["start"] > record["since"]]
            rule = record["rule"]
            if record["mode"] == "TRIAL":
                progress = compare(future,rule)
                enough = len(future) >= MIN_FORWARD and progress["pick"]["n"] >= MIN_MATCHES and progress["pick"]["days"] >= 3
                if enough and better(progress, MIN_MATCHES):
                    record.update(mode="ACTIVE", changed=stamp, verified=progress)
                elif enough or len(future) >= 40 or (datetime.fromisoformat(stamp)-datetime.fromisoformat(record["since"])).days >= 45:
                    record.update(mode="ROLLBACK", changed=stamp, reason="Forward check failed")
            else:
                progress = compare(future[-32:], rule)
                recent = [r for r in future if r["start"] > record["changed"] and r["flags"][rule]][-8:]
                if (len(recent) >= 5 and stats(recent)["net"] <= 0) or (
                        progress["pick"]["n"] >= 8 and (progress["pick"]["net"] <= 0
                        or progress["pick"]["avg"] < progress["base"]["avg"])):
                    record.update(mode="ROLLBACK", changed=stamp, reason="Recent net or average deteriorated")
                elif (datetime.fromisoformat(stamp) - datetime.fromisoformat(record["changed"])).days >= 45:
                    record.update(mode="ROLLBACK", changed=stamp, reason="Revalidation due")
        if record.get("mode") == "ROLLBACK" and sum(r["start"] > record["changed"] for r in rows) >= 12:
            record = {}
            progress = None
        if not record and weak:
            # No provisional results from today's open session enter candidate selection.
            candidate = propose([r for r in rows if r["end"][:10] < stamp[:10]])
            if candidate:
                record = dict(candidate, mode="TRIAL", since=stamp, changed=stamp)
                progress = compare([], candidate["rule"])
        if record:
            plans[key] = record
        state = record.get("mode") or ("LEARNING" if base["n"] < 12 else "REVIEW" if weak else "BASE")
        report[key] = dict(name=key, mode=state, stats=base, recent=last["net"], rule=record.get("rule"),
                           label=RULES.get(record.get("rule")), progress=progress, holdout=record.get("valid"),
                           since=record.get("since"), reason=record.get("reason"),
                           shadow=sum(r["shadow"] for r in rows))
    return dict(time=stamp, groups=report, plans=plans, skipped=skipped, estimated=estimated,
                sample=sum(len(x) for x in data.values()))


def preference(c, report):
    g = report.get("groups", {}).get(group(c)) or {}
    if g.get("mode") != "ACTIVE" or g.get("rule") not in RULES:
        return 0
    return 1 if features(c)[g["rule"]] else -1


def current():
    report = SNAPSHOT
    return report if time.monotonic() - report.get("published", -1000) < 155 else {}


def tag(c):
    report = current()
    pref = preference(c, report)
    return {"pref":pref, "adjustment":report["groups"][group(c)]["label"]} if pref else {}


def publish(report):
    global SNAPSHOT
    order = ("ACTIVE", "TRIAL", "ROLLBACK", "REVIEW", "BASE", "LEARNING")
    rows = sorted(report["groups"].values(), key=lambda x:(order.index(x["mode"]), -x["stats"]["n"], x["name"]))
    header = {k:report[k] for k in ("sample","time","estimated","skipped")}
    header["models"] = len(report.get("models") or {})
    header["counts"] = {s:sum(r["mode"] == s for r in rows) for s in order}
    SNAPSHOT = dict(report, published=time.monotonic(), header=header, rows=rows)


def panel(day, fresh, observed):
    feed = FEED
    same = feed.get("day")==day and time.monotonic() - feed.get("published", -1000)<22
    rows = [r for r in feed.get("rows",[]) if observed(r["exch"],r["token"]) == r["ltp"]] if fresh and same else []
    return dict(summary=current().get("header"), day=day, paper=rows, guard=feed.get("guard") if same else None,
                clock=feed.get("clock") if same else None)


def paper_rows(calls, day, observed, report, nse=True):
    """All fresh, open observations, including loss-paused shadow modules. No tickets."""
    rows, seen = [], set()
    for c in calls:
        if not isinstance(c, dict) or not eligible(c) or c.get("date") != day or c.get("status") not in ("OPEN","LIVE","RUNNING"):
            continue
        if c.get("exch") != "MCX" and not nse:
            continue
        if not c.get("token") or c.get("hits") or c.get("hit"):
            continue
        p = num(observed(c.get("exch"), c["token"]))
        if not p or p < 0:
            continue
        entered = minute(day,c.get("time"))
        if not entered or entered[:10]!=day:
            continue
        sym, name = c.get("symbol") or c.get("market"), group(c)
        ident = (name, c.get("exch"), str(c.get("token")), c["side"])
        if ident in seen:
            continue
        seen.add(ident)
        entry, sl, lot = (num(c.get(k)) for k in ("entry","sl","lot"))
        targets = [num(x) for x in (c.get("targets") or [])[:3]] if isinstance(c.get("targets"),(list,tuple)) else []
        valid = bool(entry and sl and lot and lot > 0 and targets and targets[0] and 0 < sl < min(p,entry) and max(p,entry) < targets[0])
        risk = math.ceil((max(p, entry)*1.02 - sl)*lot) if valid else None
        reason = "PAPER"
        if not valid:
            reason = "Plan pending / level passed"
        elif risk > 2500:
            reason = "Risk > ₹2,500"
        elif (c.get("desk") or {}).get("verdict") == "SKIP":
            reason = "Desk SKIP"
        elif c.get("shadow") or c.get("observe"):
            reason = "Monitor"
        elif abs(p/entry-1)>0.03:
            reason = "Outside entry"
        from .learning import classify
        rank = preference(c, report)
        rows.append(dict(symbol=sym, strike=c.get("strike"), side=c["side"], name=name, time=entered[11:],
                         ltp=p, entry=entry, sl=sl, targets=targets, reason=reason, risk=risk,
                         ml=classify(c,report), pref=rank, label=(report.get("groups",{}).get(name) or {}).get("label") if rank else None,
                         token=str(c["token"]), exch=c.get("exch") or "NFO",
                         lot=lot, contract=c.get("contract"), expiry=c.get("expiry")))
    return sorted(rows, key=lambda x:(x["time"], x["pref"]), reverse=True)
