"""Paper terminal gate. No broker, messaging or disk calls here.
The caller holds CALLS_LOCK for the decision and insertion. Scanner telemetry
is bounded, per process and separate from the durable per-signal record.
"""
import math
import re
import threading
from collections import Counter
from .adaptive import net

LABELS = dict(jp="Index Jackpot", money="Money Machine", flow="MCX Order Flow + Profile",
              silver="V4 ICT Silver Bullet", news="News Radar", cmd="Mannan Commodity",
              index="Index OI", orb="5-min ORB", gu="Gamma Unwind Classic",
              advance="Big Player Advance", vwap="V4 VWAP Mean Reversion",
              mom="MCX Momentum Breakout", chart="Chart Pattern", voi="Volume + OI",
              pick="My Pick", swing="Swing", breakout="Breakout/Breakdown", pre="Pre-Breakout Radar")
TRIAL = {"mom", "chart", "voi", "swing", "breakout", "pre"}
OPEN = {"OPEN", "T1 HIT", "T2 HIT", "T3 HIT", "T4 HIT", "LIVE", "RUNNING"}
KIND = dict(INDEXJP="jp", MONEYM="money", NEWS="news", ORB="orb", ADVANCE="advance",
            VOI="voi", PICK="pick", PREBRK="pre", **{"MANNAN-CMD":"cmd", "GU-CLASSIC":"gu",
            "PATTERN 5D":"chart", "SWING 5D":"swing", "SWING 10D":"swing"})
BY_NAME = {"indexoi":"index", "5minorb":"orb", "volumeoi":"voi", "breakoutbreakdown":"breakout"}
_LOCK = threading.Lock()
_events = {}


def identify(kind, source):
    if kind in KIND:
        return KIND[kind]
    name = re.sub("[^a-z0-9]", "", str(source).lower())
    if kind == "MCX":
        return {"mcxmomentumbreakout":"mom","orderflowprofile":"flow"}.get(name)
    if kind == "V4":
        return {"v4ictsilverbullet":"silver","v4vwapmeanreversion":"vwap"}.get(name)
    if kind == "INTRADAY":
        return BY_NAME.get(name)


def _event(key, now, field, message):
    if key not in LABELS:
        return
    day = str(now.date())
    with _LOCK:
        row = _events.get(key, {})
        if day < row.get("day", ""):
            return
        if row.get("day") != day:
            row = _events[key] = dict(day=day, scans=0, attempts=0, reasons=Counter())
        if field == "scan":
            row["scans"] += 1
        else:
            row["attempts"] += 1
            if message in row["reasons"] or len(row["reasons"])<24:
                row["reasons"][message] += 1
        row[field] = str(message)[:150]
        row[field+"_at"] = now.strftime("%H:%M:%S")


def scan(key, now, detail):
    _event(key, now, "scan", detail)


def note(key, now, detail):
    _event(key, now, "decision", detail)


def number(x, default=None):
    try:
        n = float(x)
        return n if math.isfinite(n) else default
    except (TypeError, ValueError, OverflowError):
        return default


def recovery(rows, now):
    """Only completed v259 forward setups known before the decision.
    Include subsequent primary results too so a strategy can return to trial.
    """
    limit = now.strftime("%Y-%m-%d %H:%M:%S")
    results = []
    for c in rows:
        if (c.get("shadow") and c.get("shadow_code")!="Q_FORWARD_259") or not c.get("guard259") or c.get("status") in OPEN | {"VOID", "CANCELLED", None}:
            continue
        end = str(c.get("exit_time") or "").replace("T", " ")[:19]
        if not re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d(:\d\d)?", end) or end[:16] >= limit[:16]:
            continue
        amount, estimated = net(c)
        if number(amount) is not None:
            results.append((end, str(c.get("id")), c["date"], amount, estimated))
    sample = sorted(results)[-30:]
    n = len(sample)
    days = len({r[2] for r in sample})
    win = sum(max(r[3], 0) for r in sample)
    loss = sum(max(-r[3], 0) for r in sample)
    last = sum(r[3] for r in sample[-10:])
    good = n >= 20 and days >= 5 and win > loss and win >= 1.25 * loss and last > 0
    return dict(n=n, days=days, net=round(win-loss,2), estimated=sum(int(r[4]) for r in sample),
                pf=round(win/loss,2) if loss else None, ready=good)


def _setup(key, c, r):
    score = number(r.get("score"), 0)
    volume = number(r.get("vol_ratio"), 0)
    spread = number(c.get("spread_pct"))
    if key in TRIAL and (spread is None or not 0 <= spread <= 2):
        return "Need two-sided spread ≤2%"
    if spread is not None and not 0 <= spread <= 3:
        return "Option spread outside 0–3%"
    if key in {"flow", "mom"} and r.get("stage") != "CONFIRMED":
        return "Waiting for confirmed MCX setup"
    if key == "mom" and (score < 85 or not r.get("momentum_ok")):
        return "Need 5m break, volume ≥1.5× and 15m trend / VWAP"
    if key == "chart" and (r.get("status") != "CONFIRMED" or score < 85 or volume < 2):
        return "Need confirmed pattern, score ≥85 and volume ≥2×"
    if key == "swing" and (score < 85 or volume < 2 or c.get("time","") < "15:00"):
        return "Need 15:00 close window, score ≥85 and volume ≥2×"
    if key == "voi" and (score < 75 or volume < 2 or
            r.get("oi_tag") != ("Long Built Up" if c["side"] == "CE" else "Short Built Up")):
        return "Need matching fresh OI buildup, score ≥75 and volume ≥2×"
    if key == "breakout" and (r.get("status") != "CONFIRMED" or score < 75 or volume < 2
                              or abs(number(r.get("ext"), 99)) > 1.2):
        return "Need close confirmation, score ≥75, volume ≥2× and extension ≤1.2%"
    if key == "pre" and (score < 80 or volume < 2):
        return "Need breaking setup, score ≥80 and volume ≥2×"
    if key == "orb" and (r.get("status") != "CONFIRMED" or volume < 1.5):
        return "Need confirmed opening range break and volume ≥1.5×"
    if key == "money" and (score < 75 or volume < 1.5):
        return "Need score ≥75 and volume ≥1.5×"
    if key == "gu" and not r.get("classic_valid"):
        return "Waiting for Classic checks and falling OI"


def check(key, c, r, calls, now, risk):
    """Return a hard stop reason, or tag an eligible alert / shadow trial."""
    day = str(now.date())
    if c["date"] != day or now.weekday() >= 5:
        return "Outside current session"
    e, sl, lot = [number(c.get(f), 0) for f in ("entry", "sl", "lot")]
    lots = number(r.get("lots", 1), 0)
    targets = [number(v,0) for v in (c.get("targets") or [])]
    if not (0 < sl < e and lot > 0 and lots >= 1 and lots == int(lots) and targets
            and all(b > a for a,b in zip([e]+targets, targets)) and c.get("side") in ("CE", "PE")):
        return "Invalid stop, targets, direction or quantity"
    cap = min(2500, abs(number(risk.get("max_risk_per_trade"), 2500)))
    if c.get("hold_until"):
        cap = min(cap, abs(number(risk.get("max_risk_holding"), cap)))
    amount = (e-sl)*lot*lots
    warn = []
    if amount > cap + 1e-7:
        if key != "pick":
            return "Planned risk over cap (all lots)"
        warn.append(f"⚠ Risk ₹{amount:,.0f} > ₹{cap:,.0f} cap (all lots)")   # v261: your own paper pick is recorded, only warned
    if key == "pick" and (e-sl)/e < 0.08-1e-8:
        warn.append(f"⚠ SL மிக நெருக்கம் ({(e-sl)/e*100:.1f}% < 8%)")
    if warn:
        rw = c.get("risk_warn")
        c["risk_warn"] = (rw if isinstance(rw, list) else ([rw] if rw else [])) + warn
    if key in TRIAL and (targets[0]-e)+1e-7 < e-sl:
        return "T1 reward below initial risk"
    why = _setup(key, c, r)
    if why:
        return why
    if key != "pick":                                  # v260 🩺 validated loss filter (older days chose it, newer days confirmed it)
        try:
            from . import doctor as _DOC
            why = _DOC.gate(key, c, calls)
        except Exception:
            why = None
        if why:
            return why
    if key != "pick" and (set(c.get("force_codes") or []) & {"T1_UNREALISTIC","RISK_CAP","SL_TIGHT"}):
        return "Plan failed risk, stop width or target check"
    own = [x for x in calls if x.get("guard259") == key]
    report = recovery(own, now) if key in TRIAL else {}
    trial = key in TRIAL and not report["ready"]
    same = []
    for x in calls:
        if x.get("status") in ("VOID", "CANCELLED"):
            continue
        active = x.get("status") in OPEN
        if x.get("date") != day and not active and not str(x.get("exit_time","")).startswith(day):
            continue
        other = x.get("guard259") or identify(x.get("kind"),x.get("source"))
        if other == key and (not x.get("shadow") or x.get("shadow_code") == "Q_FORWARD_259"):
            if key != "pick" and (active or x.get("date")==day) and x.get("symbol")==c["symbol"] and x.get("side")==c["side"]:
                return "Already tracked for this symbol and side"
            if not active and str(x.get("exit_time") or x["date"]).startswith(day):
                amt, _ = net(x)
                same.append(number(amt,0)*number(x.get("lots"),1))
        if key != "pick" and not trial and x.get("kind") != "PICK" and not x.get("shadow") and (
                active or x.get("date")==day) and x.get("contract")==c.get("contract") and (
                x.get("exch") or "NFO")== (c.get("exch") or "NFO"):
            return "Same contract already tracked by another setup"
    if sum(p < 0 for p in same) >= 2 or (same and sum(same) <= -abs(number(risk.get("daily_loss_limit"),5000))):
        return "Strategy day stop reached"
    c.update(guard259=key, risk=round((e-sl)*lot,2), risk_ok=True, planned_risk=round(amount,2))
    if key in {"orb","voi","breakout"}:
        c["guard_evidence"] = {f:r.get(f) for f in ("status","score","vol_ratio","oi_tag","ext")}
    if trial:
        c.update(shadow=True, shadow_code="Q_FORWARD_259", shadow_why="v259 forward paper trial",
                 variant="TEST259_"+key, id=c["id"]+"|TEST259_"+key)
    return None


def open_keys(calls, day):
    """Only unfiltered, still-open primary records can feed secondary alerts."""
    return {(x.get("guard259"),x.get("symbol"),x.get("side")) for x in calls
            if x.get("guard259") and x.get("date")==day and x.get("status")=="OPEN"
            and not x.get("shadow") and not x.get("hits")}


def panel(calls, now):
    day = str(now.date())
    with _LOCK:
        today = {k:dict(v,reasons=dict(v["reasons"])) for k,v in _events.items() if v["day"]==day}
    by = {k:[] for k in LABELS}
    for c in calls:
        key = c.get("guard259") or identify(c.get("kind"),c.get("source"))
        if key and key in by and c.get("status") not in ("VOID","CANCELLED"):
            by[key].append(c)
    result = []
    for key, label in LABELS.items():
        rows = by[key]
        main = [c for c in rows if not c.get("shadow")]
        tested = [c for c in rows if c.get("shadow_code") == "Q_FORWARD_259"]
        report = recovery(rows, now) if key in TRIAL else None
        mode = "Paper picks" if key=="pick" else "Forward paper" if report and not report["ready"] else "Alert eligible"
        result.append(dict(key=key,name=label,mode=mode,report=report,
                     alerts=sum(c.get("date")==day for c in main), trial=sum(c.get("date")==day for c in tested),
                     last=max((c.get("date") or "" for c in main),default=""), **today.get(key,{})))
    return dict(day=day, rows=result)
