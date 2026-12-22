"""🚀 EARLY RISING DETECTOR — spots an open call whose option premium has started climbing fast, BEFORE it reaches T1.

Every cycle it samples the live premium of every open call (prices are already tracked — no extra API calls).
RISING  = premium +4% or more in the last 3 minutes · at least 2 of the last 3 steps up · still below T1 · not below entry −3%
STRONG  = +8% or more in 3 minutes (momentum burst)
One alert per call; a fresh alert only if it climbs another +8% after the last one. Push + voice + a 🚀 tag on the call.
Honest: a fast rise can reverse — it says "watch / trail the SL", not "guaranteed target".
"""
CFG = {"win_sec": 180, "rise": 4.0, "strong": 8.0, "again": 8.0, "keep_sec": 900, "build": 2.5, "burst_sec": 60, "burst": 3.0}
# v155: alerts survive a restart (saved with the calls), a 1-minute BURST (+3 % in 60 s) is caught, and besides open calls it also
#       watches World Top setups + big-player strikes (pseudo-calls with id "W|token", entry = first premium seen today).
# v124: also watches HIDDEN module calls (marked "hidden") and shows a BUILDING stage (+2.5% in 3 min) so you see it earlier,
#       plus a clear action line for each row (enter / don't chase / trail).
from .fastfeed import price

H = {}                    # call id → [(ts, ltp)]
LAST = {}                 # call id → premium at last alert
STATE = {"time": None, "alerts": [], "live": [], "day": None}


AIP = {"day": None, "seen": set()}
AI_CFG = {"min": 55, "top": 2, "jackpot": 70}


def restore(saved, day):
    """bring back today's alerts after a restart (saved = store["riser"]).
    v223 fix: at a new day this used to only change STATE["day"] — yesterday's alerts stayed on screen all day AND yesterday's
    LAST prices stayed, so a strike that alerted yesterday at ₹100 could not alert today until it passed ₹108 (missed calls).
    Now a new day always starts empty; from a saved copy only rows stamped with today's date come back."""
    if STATE.get("day") == day:
        return
    STATE.update(day=day, alerts=[], live=[], ai=[], ai_alerts=[])
    LAST.clear()
    H.clear()
    STATE.update(time=None, stamp=None)
    AIP.update(day=day, seen=set())
    if not saved or saved.get("day") != day:
        return
    keep = [a for a in (saved.get("alerts") or []) if a.get("date") == day][:50]
    STATE["alerts"] = keep
    ids = {a.get("id") for a in keep}
    LAST.update({k: v for k, v in (saved.get("last") or {}).items() if k in ids})
    STATE["ai_alerts"] = [a for a in (saved.get("ai_alerts") or []) if a.get("date") == day][:20]
    AIP["seen"] = {a.get("id") for a in STATE["ai_alerts"]}


def snapshot():
    return {"day": STATE.get("day"), "alerts": STATE["alerts"][:50], "last": dict(LAST),
            "ai_alerts": (STATE.get("ai_alerts") or [])[:20], "ai_seen": sorted(AIP["seen"])}
OPEN = ("OPEN", "T1 HIT", "T2 HIT")


def _old(L, now, sec):
    return next((v for t, v in L if (now - t).total_seconds() <= sec), None)


def ai_rank(rows, ctx=None):
    """🩷 v161: which rising card to TAKE. 30 Nov lesson: most losing paper trades were CE buys on rising / big-buyer strikes while the
    market was falling. Score = move strength + real lots traded + source quality + not late + market & stock direction agree."""
    ctx = ctx or {}
    mkt, spct = ctx.get("mkt"), ctx.get("pct") or {}
    for r in rows:
        ce = r.get("side") == "CE"
        sc, why = {"STRONG": 30, "RISING": 22, "BUILDING": 8}.get(r.get("state"), 0), []
        if r.get("burst"):
            sc += 8
            why.append("⚡ burst")
        lots = price(r.get("lots3m"))
        if lots:
            sc += min(20, int(lots / 50) * 4)
            if lots >= 200:
                why.append(f"{int(lots):,} lots in 3 min")
        src = str(r.get("source") or "")
        if not r.get("watch"):
            sc += 15 if not r.get("hidden") else 4
            why.append("module call" if not r.get("hidden") else "hidden module")
        elif "World Top" in src:
            sc += 12
            why.append("🌍 World Top setup")
        elif "Big move" in src or "Index ATM" in src:
            sc += 8
            why.append(src)
        elif "buyer" in src:
            sc += 5
        fe = r.get("from_entry") or 0
        if fe > 15:
            sc -= 25
            why.append(f"late +{fe:.0f}%")
        elif fe > 5:
            sc -= 8
        else:
            sc += 10
            why.append("near entry")
        mcx = r.get("exch") == "MCX"
        if mkt and not mcx:
            agree = (mkt == "UP") == ce
            sc += 12 if agree else -30
            why.append(f"market {mkt} {'✓' if agree else '✗ against'}")
        p_ = None if mcx else spct.get(r.get("symbol"))
        if p_ is not None:
            if (ce and p_ <= -0.5) or (not ce and p_ >= 0.5):
                sc -= 15
                why.append(f"stock {p_:+.1f}% ✗")
            elif (ce and p_ >= 0.3) or (not ce and p_ <= -0.3):
                sc += 8
                why.append(f"stock {p_:+.1f}% ✓")
        if (r.get("to_t1") or 0) >= 8:
            sc += 5
        if r.get("t1") and r.get("from_entry") is not None and r.get("to_t1") is not None and r["to_t1"] <= 0:
            sc -= 10
        r["ai"], r["ai_why"], r["ai_pick"] = max(0, min(100, int(sc))), why, False
        r["ai_against"] = bool(not mcx and mkt and (mkt == "UP") != ce)
        # 🎰 v162 JACKPOT CHANCE: strong + real size + early + with the market (the kind of card that runs +30–100 %)
        r["jackpot"] = bool(not r.get("preview") and sc >= AI_CFG["jackpot"] and not r["ai_against"] and fe <= 8 and (r.get("state") == "STRONG" or r.get("burst"))
                            and (lots >= 100 or not r.get("watch")))
    ok = sorted([r for r in rows if not r.get("preview") and r["ai"] >= AI_CFG["min"] and not r["ai_against"] and r.get("state") != "BUILDING"], key=lambda r: -r["ai"])
    for r in ok[:AI_CFG["top"]]:
        r["ai_pick"] = True
    return [r for r in rows if r["ai_pick"]]


def scan(calls, now, send=None, extra=None, ctx=None):
    day = str(now.date())
    if STATE.get("day") != day:
        restore(None, day)
    live, new = [], []
    seen = set()
    for c in list(calls) + list(extra or []):
        if c.get("date") != day or c.get("status") not in OPEN or c.get("kind") == "PICK" or "|IMM" in str(c.get("id")):
            continue
        if c.get("shadow") and ("already called today" in str(c.get("shadow_why") or "") or c.get("shadow_code") == "Q_DUP_ANY"):
            continue
        ltp, e = price(c.get("ltp")), price(c.get("entry"))
        if not (ltp and e and c.get("id") and c.get("symbol")):
            continue
        cid = c["id"]
        seen.add(cid)
        L = H.setdefault(cid, [])
        if L and not 0 <= (now - L[-1][0]).total_seconds() <= 60:
            L.clear()
        if not L or L[-1][1] != ltp or (now - L[-1][0]).total_seconds() >= 20:
            L.append((now, ltp))
        while L and (now - L[0][0]).total_seconds() > CFG["win_sec"]:
            L.pop(0)
        base = _old(L, now, CFG["win_sec"])
        if not base or len(L) < 2:
            continue
        chg = (ltp / base - 1) * 100
        steps = [L[i][1] > L[i - 1][1] for i in range(max(1, len(L) - 3), len(L))]
        b1 = _old(L, now, CFG["burst_sec"])
        burst = bool(b1 and (ltp / b1 - 1) * 100 >= CFG["burst"] and L[-1][1] > L[-2][1])
        targets = [price(x) for x in (c.get("targets") or []) if price(x)]
        t1 = targets[0] if targets else None
        hit = bool(c.get("hits"))
        state = None
        if chg >= CFG["build"] and sum(steps) >= 2 and ltp >= e * 0.97 and not (t1 and ltp >= t1 and not hit):
            state = "STRONG" if chg >= CFG["strong"] else "RISING" if chg >= CFG["rise"] else "BUILDING"
        if burst and state in (None, "BUILDING") and ltp >= e * 0.97 and not (t1 and ltp >= t1 and not hit):
            state = "RISING"                  # v155: +3 % inside one minute = buyers rushing in
        if not state:
            continue
        fe = (ltp / e - 1) * 100
        sl = price(c.get("sl"))
        preview = len(L) < 3 or hit or c.get("status") != "OPEN" or bool(c.get("observe")) or bool(c.get("shadow")) or (c.get("desk") or {}).get("verdict") == "SKIP"
        if hit:
            act = f"T1 done — hold half, SL at entry ₹{e:g}."
        elif preview or c.get("kind") == "WATCH":
            act = "WATCH · premium movement only · Spider confirmation pending"
        elif fe > 15:
            act = f"Already +{fe:.0f}% from entry — don't chase. In the trade? trail SL to ₹{round(max(e, ltp * 0.9), 2):g}."
        elif fe <= 5:
            act = f"Still near entry (₹{e:g}) — can enter up to ₹{round(e * 1.05, 2):g}, SL ₹{sl:g}."
        else:
            act = f"Up {fe:.0f}% — only enter on a dip to ≈₹{round(e * 1.03, 2):g}; in the trade? move SL to ₹{e:g}."
        row = {"id": cid, "date": day, "symbol": c["symbol"], "strike": c.get("strike"), "side": c.get("side"), "ltp": ltp, "entry": e, "chg3m": round(chg, 1),
               "from_entry": round((ltp / e - 1) * 100, 1), "t1": t1, "to_t1": round((t1 / ltp - 1) * 100, 1) if t1 else None, "state": state,
               "time": now.strftime("%H:%M:%S"), "source": c.get("source_label") or c.get("source"), "act": act,
               "preview": preview, "targets": targets, "hidden": bool(c.get("shadow")), "sl": sl, "burst": burst, "watch": str(cid).startswith("W|"),
               "token": c.get("token"), "exch": c.get("exch"), "expiry": c.get("expiry"), "lot": c.get("lot"), "contract": c.get("contract"),
               "lots3m": c.get("lots3m"), "lots_x": c.get("lots_x"), "lots_base": c.get("lots_base")}
        live.append(row)
        if state == "BUILDING" or preview:
            continue                              # building rows are shown, not pushed
        # v136: hidden-module calls ALSO alert now (most module calls are hidden by the quality gate → riser stayed silent)
        last = LAST.get(cid)
        if last is None or ltp >= last * (1 + CFG["again"] / 100):
            LAST[cid] = ltp
            STATE["alerts"].insert(0, row)
            new.append(row)
            if send:
                try:
                    send(f"🚀 {'STRONG MOVE' if state == 'STRONG' else 'RISING'} · {row['symbol']} {row['strike']:g} {row['side']}{' (hidden module call)' if row['hidden'] else ''}\n"
                         f"Premium ₹{ltp:g} · +{row['chg3m']}% in 3 min · {row['from_entry']:+}% from entry ₹{e:g}"
                         + (f" · T1 ₹{t1:g} ({row['to_t1']:+}%)" if t1 else "") + "\nWATCH · Spider confirmation pending.",
                         f"rise|{cid}|{round(ltp)}", True)
                except Exception:
                    pass
    try:
        picks = ai_rank(live, ctx)
        lv_ = {r["id"]: r for r in live}
        for a in STATE.get("alerts") or []:                # v162: today's alert cards carry the CURRENT AI answer + jackpot flag
            r = lv_.get(a.get("id"))
            if r:
                a.update(ai=r["ai"], ai_against=r["ai_against"], jackpot=r["jackpot"], ai_pick=r["ai_pick"], now=r.get("ltp"),
                         lots3m=r.get("lots3m"), lots_x=r.get("lots_x"))
    except Exception:
        picks = []
    if AIP["day"] != day:
        AIP.update(day=day, seen=set())
    STATE["ai"] = [dict(r) for r in picks]
    for r in picks:
        if r["id"] in AIP["seen"]:
            continue
        AIP["seen"].add(r["id"])
        a = dict(r, ai_alert=True)
        STATE.setdefault("ai_alerts", []).insert(0, a)
        del STATE["ai_alerts"][20:]
        if send:
            try:
                send(f"{'🎰 JACKPOT · ' if r.get('jackpot') else ''}🩷 AI PICK (Rising) · {r['symbol']} {r['strike']:g} {r['side']} · score {r['ai']}\n"
                     f"Premium ₹{r['ltp']:g} · +{r['chg3m']}% in 3 min · {' · '.join(r['ai_why'][:4])}\n👉 {r['act']}",
                     f"aipick|{r['id']}", True)
            except Exception:
                pass
    for k in [k for k in H if k not in seen and (not H[k] or (now - H[k][-1][0]).total_seconds() > 60)]:
        H.pop(k, None)
    del STATE["alerts"][50:]
    STATE.update(stamp=now, time=now.strftime("%I:%M:%S %p"), live=sorted(live, key=lambda r: -r["chg3m"]))
    return new


def report(day, now=None):
    from .fastfeed import recent
    if STATE.get("day") != day:
        return dict(time=None, live=[], alerts=[], ai=[], ai_alerts=[])
    if now is not None and not recent(STATE.get("stamp"), now, 25):
        return dict(time=STATE["time"], live=[], alerts=STATE["alerts"][:30], ai=[], ai_alerts=STATE.get("ai_alerts", [])[:10], stale=True)
    return {"time": STATE["time"], "live": STATE["live"], "alerts": [a for a in STATE["alerts"]][:30],
            "ai": STATE.get("ai") or [], "ai_alerts": (STATE.get("ai_alerts") or [])[:10]}
