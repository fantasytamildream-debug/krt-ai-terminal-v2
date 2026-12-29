"""FOOTDEX Edge (v248) — smart alerts and extra confirmation, all read-only and ESTIMATED order flow.

1. Level-break events: a COMPLETED 5-min close across VAH / VAL / POC / VWAP / day high / low / opening range / previous
   POC / a buyer or seller zone. Each break is checked with the footprint of that candle: delta with the break AND at least
   half the candle's volume traded beyond the line → CONFIRMED BREAK, else WEAK BREAK (no buyers / sellers behind it).
2. Big-player bursts: a completed 1-minute delta ≥ 4× the median |delta| of the last 30 minutes and volume ≥ 2× median.
3. Heavyweights meter: for NIFTY / BANKNIFTY, how many heavyweight stock futures show buying vs selling in their last
   completed 5-minute footprint (needs those futures subscribed — they are in the default FOOTDEX list).
4. Session timing: opening noise, lunch chop, last hour.
5. Target reach: distance to futures T1 / T2 / T3 in ATR(14) of 5-minute candles.
Events are stored on the tape once and never recomputed (no repaint).
"""
from __future__ import annotations

import statistics

from krt import footdex as F
from krt import footdex_pro as FP

HEAVY = {"NIFTY": ["RELIANCE", "HDFCBANK", "ICICIBANK", "INFY", "TCS", "BHARTIARTL", "LT", "ITC", "SBIN", "AXISBANK"],
         "BANKNIFTY": ["HDFCBANK", "ICICIBANK", "SBIN", "AXISBANK", "KOTAKBANK"]}
CFG = {"burst_x": 4.0, "burst_vol_x": 2.0, "confirm_beyond": .5}


def _k(x):
    x = abs(x)
    return f"{x / 1e5:.1f}L" if x >= 1e5 else f"{x / 1e3:.1f}k" if x >= 1e3 else f"{x:.0f}"


def _lines(tape):
    lv = FP.levels(tape)
    out = []
    for key, name in (("vah", "VAH"), ("val", "VAL"), ("poc", "POC"), ("vwap", "VWAP"), ("or_high", "OR high"), ("or_low", "OR low")):
        if lv.get(key):
            out.append((name, lv[key]))
    if lv.get("prev"):
        for key, name in (("poc", "Prev POC"), ("high", "Prev day high"), ("low", "Prev day low"), ("vah", "Prev VAH"), ("val", "Prev VAL")):
            if lv["prev"].get(key):
                out.append((name, lv["prev"][key]))
    try:
        from krt import footdex_guide as FG
        bz, sz, _, _ = FG.clusters(tape)
        out += [("Buyers zone", z["lo"]) for z in bz] + [("Sellers zone", z["hi"]) for z in sz]
    except Exception:
        pass
    return out


def on_bar(engine, tape):
    """Called once per completed 5-minute bar (from Engine._process)."""
    bars = FP.five(tape, 3)
    if len(bars) < 2:
        return
    b, p = bars[-1], bars[-2]
    t = b.start // 300 * 300
    ev = tape.__dict__.setdefault("edge_events", [])
    if any(e["t"] == t and e["kind"].endswith("BREAK") for e in ev):
        return
    w = tape.width
    seen, hits = set(), {1: [], -1: []}
    for name, L in _lines(tape):
        for d in (1, -1):
            if (p.c - L) * d <= 0 < (b.c - L) * d and (round(L / w), d) not in seen:
                seen.add((round(L / w), d))
                beyond = sum(sum(v) for k, v in b.levels.items() if (k * w - L) * d >= 0)
                share = beyond / (b.total or 1)
                hits[d].append(dict(name=name, price=F.price(L), share=round(100 * share), ok=b.delta * d > 0 and share >= CFG["confirm_beyond"]))
    for d, H in hits.items():                      # ONE alert per candle per side (all lines broken together)
        if not H:
            continue
        H.sort(key=lambda x: x["price"] * d)
        okl = [x for x in H if x["ok"]]
        side = "CE" if d > 0 else "PE"
        key = (okl or H)[-1]
        names = " · ".join(f"{x['name']} {x['price']:g}{' ✓' if x['ok'] else ' ✗'}" for x in H)
        ok = bool(okl)
        ev.append(dict(t=t, kind=("CONFIRMED BREAK" if ok else "WEAK BREAK"), side=side, line=key["name"], price=key["price"], lines=H,
                       close=b.c, delta=b.delta, share=key["share"], symbol=tape.contract.symbol,
                       ta=(f"{tape.contract.symbol} 5-min close {b.c:g} {'மேலே' if d > 0 else 'கீழே'} உடைத்தது: {names}. " +
                           (f"Footprint {'buyers' if d > 0 else 'sellers'} உறுதி (delta {'+' if b.delta >= 0 else '−'}{_k(b.delta)}, volume {key['share']}% line-க்கு அப்பால்) → {side} பக்கம் பார்க்கலாம் (paper)."
                            if ok else f"ஆனால் footprint ஆதரவு இல்லை (delta {'+' if b.delta >= 0 else '−'}{_k(b.delta)}) — fake ஆகலாம், காத்திரு."))))
    del ev[:-40]


def on_minute(engine, tape):
    """Called when a new minute starts: checks the minute that just completed for a big-player burst."""
    m = [a for a in list(tape.minutes)[-31:] if a.c is not None and not a.bad]
    if len(m) < 12:
        return
    last, prev = m[-1], m[:-1]
    md = statistics.median([abs(a.delta) for a in prev]) or 0
    mv = statistics.median([a.total for a in prev]) or 0
    ev = tape.__dict__.setdefault("edge_events", [])
    if any(e["t"] == last.start and e["kind"].startswith("BIG") for e in ev):
        return
    if md and mv and abs(last.delta) >= CFG["burst_x"] * md and last.total >= CFG["burst_vol_x"] * mv:
        up = last.delta > 0
        ev.append(dict(t=last.start, kind="BIG BUYERS" if up else "BIG SELLERS", side="CE" if up else "PE", price=last.c, delta=last.delta,
                       x=round(abs(last.delta) / md, 1), symbol=tape.contract.symbol,
                       ta=f"🐋 {tape.contract.symbol}: 1 நிமிஷத்தில் {'buyers' if up else 'sellers'} {_k(last.delta)} delta ({abs(last.delta) / md:.1f}× normal) @ {last.c:g} — "
                          f"பெரிய player {'வாங்குகிறார்' if up else 'விற்கிறார்'} (estimated). அடுத்த 5-min close-ஐ பார்."))
        del ev[:-40]


def heavyweights(engine, sym, now):
    names = HEAVY.get(sym)
    if not names:
        return None
    rows = []
    for s in names:
        tp = engine.tapes.get(s)
        if not tp or now - tp.latest.t > 60:
            rows.append(dict(symbol=s, state="NO DATA"))
            continue
        bars = FP.five(tp, 2)
        if not bars:
            rows.append(dict(symbol=s, state="WARMING"))
            continue
        b = bars[-1]
        buy = sum(v[1] for v in b.levels.values())
        sell = sum(v[0] for v in b.levels.values())
        cls = buy + sell or 1
        st = "BUYING" if b.delta > 0 and b.c >= b.o and buy / cls >= .55 else "SELLING" if b.delta < 0 and b.c <= b.o and sell / cls >= .55 else "MIXED"
        rows.append(dict(symbol=s, state=st, buy_pct=round(100 * buy / cls), chg=round((b.c / b.o - 1) * 100, 2) if b.o else None))
    live = [r for r in rows if r["state"] in ("BUYING", "SELLING", "MIXED")]
    nb = sum(r["state"] == "BUYING" for r in rows)
    ns = sum(r["state"] == "SELLING" for r in rows)
    verdict = ("BUYING" if nb >= max(3, ns + 2) else "SELLING" if ns >= max(3, nb + 2) else "MIXED") if live else "NO DATA"
    ta = {"BUYING": f"Heavyweights {nb}/{len(names)} வாங்கும் பக்கம் — {sym} CE-க்கு ஆதரவு.",
          "SELLING": f"Heavyweights {ns}/{len(names)} விற்கும் பக்கம் — {sym} PE-க்கு ஆதரவு.",
          "MIXED": f"Heavyweights கலவை ({nb} buy / {ns} sell) — index move-க்கு முழு ஆதரவு இல்லை.",
          "NO DATA": "Heavyweight futures data இன்னும் வரவில்லை."}[verdict]
    return dict(rows=rows, buying=nb, selling=ns, total=len(names), verdict=verdict, ta=ta)


def timing(now, exch="NFO"):
    z = F.clock(now)
    hm = z.hour * 60 + z.minute
    if exch == "MCX":
        if hm < 9 * 60 + 15:
            return dict(state="CAUTION", ta="MCX open முதல் 15 நிமிஷம் — spread அதிகம்.")
        if 17 * 60 + 15 <= hm < 18 * 60 + 45:
            return dict(state="GOOD", ta="US data / Europe நேரம் — MCX-ல் நல்ல move வரும் நேரம் (spread பார்).")
        if hm >= 23 * 60:
            return dict(state="AVOID", ta="MCX கடைசி நிமிஷங்கள் — புதிய trade வேண்டாம்.")
        return dict(state="OK", ta="MCX session.")
    if hm < 9 * 60 + 30:
        return dict(state="CAUTION", ta="9:15–9:30 opening noise — முதல் 15 நிமிஷம் fake move அதிகம். காத்திரு.")
    if 12 * 60 <= hm < 13 * 60 + 30:
        return dict(state="CAUTION", ta="12:00–1:30 lunch chop — sideways ஆகும் நேரம், target சிறியதாக வை.")
    if hm >= 15 * 60:
        return dict(state="AVOID", ta="3 மணிக்கு பிறகு — theta + square-off, புதிய option buy வேண்டாம்.")
    return dict(state="GOOD", ta="நல்ல trading நேரம் (9:30–12:00, 1:30–3:00).")


def reach(tape, plan):
    if not plan:
        return None
    bars = FP.five(tape, 15)
    if len(bars) < 5:
        return None
    trs = []
    for i in range(1, len(bars)):
        b, p = bars[i], bars[i - 1]
        trs.append(max(b.h - b.l, abs(b.h - p.c), abs(b.l - p.c)))
    atr = statistics.mean(trs[-14:])
    if not atr:
        return None
    px = tape.latest.ltp
    out = []
    for t in plan.get("targets") or []:
        k = abs(t["price"] - px) / atr
        out.append(dict(n=t["n"], price=t["price"], atr=round(k, 1), ta="எளிது" if k <= 2 else "சாத்தியம்" if k <= 4 else "தூரம்"))
    return dict(atr=F.price(atr), targets=out, ta=f"5-min ATR {atr:.1f} pts. T1 {out[0]['atr']} ATR தூரம் — {out[0]['ta']}." if out else "")


def build(engine, sym, now):
    tape = engine.tapes.get(sym)
    allev = []
    for s, tp in engine.tapes.items():
        for e in tp.__dict__.get("edge_events", []):
            if now - e["t"] <= 3600:
                allev.append(e)
    allev.sort(key=lambda e: -e["t"])
    mine = [e for e in allev if e["symbol"] == sym][:12]
    others = [e for e in allev if e["symbol"] != sym and (e["kind"] == "CONFIRMED BREAK" or e["kind"].startswith("BIG"))][:8]
    live = engine.live if engine.live and engine.live.get("symbol") == sym else None
    inst = list(tape.__dict__.get("_inst", [])) if tape else []
    try:
        from krt import footdex_picks as FX
        acc = FX.inst_accuracy([i for tp in engine.tapes.values() for i in tp.__dict__.get("_inst", [])])
    except Exception:
        acc = None
    inst_others = sorted([i for s, tp in engine.tapes.items() if s != sym for i in tp.__dict__.get("_inst", []) if now - i["t"] <= 1800],
                         key=lambda i: -i["t"])[:6]
    adv = tape.__dict__.get("_adv") if tape else None
    return dict(events=mine, others=others, inst=inst, inst_others=inst_others, adv=adv, inst_acc=acc, heavy=heavyweights(engine, sym, now),
                timing=timing(now, tape.contract.exchange if tape else "NFO"),
                reach=reach(tape, (live or {}).get("fut_plan")) if tape and live else None,
                note="ESTIMATED order flow. Alerts are conditions to watch, not orders. Paper only.")
