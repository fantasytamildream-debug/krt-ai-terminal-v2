"""v251 FOOTDEX Auto picks + institution activity.

institutional(tape)  → STRONG BUY / STRONG SELL marks on completed 5-min candles where volume, delta,
                       big-player bursts, stacked imbalance and the close all agree (ESTIMATED order flow).
picks(engine, per)   → top 5 CE + top 5 PE setups across every live FOOTDEX symbol, plus a sector board.

Scores are rule agreement, never a win probability. Paper only.
"""
import statistics
import time

from krt import footdex as F

try:
    from krt.money import SECTOR
except Exception:                      # pragma: no cover
    SECTOR = {}

IDX = {"NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX", "MIDCPNIFTY"}
MCX = {"GOLD", "SILVER", "CRUDEOIL", "NATURALGAS", "COPPER", "GOLDM", "SILVERM", "ZINC", "ALUMINIUM", "LEAD", "NICKEL"}


def sector(sym):
    if sym in IDX:
        return "Index"
    if sym in MCX:
        return "MCX"
    return SECTOR.get(sym, "Others")


def institutional(tape, n=24):
    """Completed 5-min candles with heavy, one-sided participation. Needs ≥6 earlier candles to compare."""
    from krt import footdex_pro as FP
    bars = FP.five(tape, n + 20)
    ev = tape.__dict__.get("edge_events", [])
    out = []
    for i in range(6, len(bars)):
        b, prev = bars[i], bars[max(0, i - 20):i]
        mv = statistics.median([a.total for a in prev]) or 0
        if not mv or not b.total or b.c is None:
            continue
        vx, dp = b.total / mv, 100 * b.delta / b.total
        d = 1 if dp > 0 else -1
        rng = (b.h - b.l) or tape.width
        pos = (b.c - b.l) / rng if d > 0 else (b.h - b.c) / rng          # close near the high (buy) / low (sell)
        bursts = sum(1 for e in ev if e["kind"] == ("BIG BUYERS" if d > 0 else "BIG SELLERS") and b.start <= e["t"] < b.start + 300)
        stack = len(F.stacks(b, d, tape.cfg)[0]) if getattr(tape, "cfg", None) else 0
        why, pts = [], 0
        if vx >= 1.8:
            pts += 1 + (vx >= 3)
            why.append(f"volume {vx:.1f}× சாதாரணம்")
        if abs(dp) >= 25:
            pts += 1 + (abs(dp) >= 40)
            why.append(f"delta {dp:+.0f}%")
        if bursts:
            pts += 1
            why.append(f"🐋 பெரிய player burst ×{bursts}")
        if stack >= 3:
            pts += 1
            why.append(f"{stack} வரிசை imbalance")
        if (b.c - b.o) * d > 0 and pos >= .7:
            pts += 1
            why.append("close " + ("high" if d > 0 else "low") + " அருகில்")
        # v256 stricter (user: "STRONG BUY வந்ததும் next candle crash"): no big opposite wick (absorption at the extreme),
        # close on the right side of session VWAP, not straight into the last hour's opposite extreme, 15-min context not against.
        wick = ((b.h - max(b.o, b.c)) if d > 0 else (min(b.o, b.c) - b.l)) / rng
        upto = bars[:i + 1]
        pv = sum(((a.h + a.l + a.c) / 3) * a.total for a in upto)
        tv = sum(a.total for a in upto) or 1
        vw = pv / tv
        ctx3 = bars[max(0, i - 3):i]
        trend3 = (b.c - ctx3[0].o) * d if ctx3 else 0
        blocked = []
        if wick > .35:
            blocked.append("எதிர் பக்க wick பெரியது (மேலே seller absorption)" if d > 0 else "கீழே buyer absorption wick")
        if (b.c - vw) * d < 0:
            blocked.append("VWAP-க்கு எதிர் பக்கம் close")
        if trend3 < -(rng * .5):
            blocked.append("15 நிமிஷ trend எதிர்")
        if pts >= 4 and vx >= 1.5 and abs(dp) >= 20 and (b.c - b.o) * d > 0 and pos >= .65 and not blocked:
            up = d > 0
            # follow-through: the NEXT completed candle decides — holds above the mark's midpoint (buy) = CONFIRMED,
            # closes back through it / beyond its low = FAILED, no next candle yet = WAIT
            mid = (b.h + b.l) / 2
            nb = bars[i + 1] if i + 1 < len(bars) else None
            if nb is None:
                st = "WAIT"
            elif (nb.c - mid) * d < 0 or (d > 0 and nb.c < b.l) or (d < 0 and nb.c > b.h):
                st = "FAILED"
            else:
                st = "CONFIRMED"
            fav = None
            fw = bars[i + 1:i + 4]
            if fw:
                fav = round((max(x.h for x in fw) - b.c) if d > 0 else (b.c - min(x.l for x in fw)), 2)
            out.append(dict(t=b.start, side="CE" if up else "PE", kind="STRONG BUY" if up else "STRONG SELL", score=pts,
                            price=b.c, low=b.l, high=b.h, mid=round(mid, 2), vx=round(vx, 1), dp=round(dp, 1), why=why,
                            symbol=tape.contract.symbol, status=st, fav=fav, R=round(rng, 2),
                            ta=f"🏦 {tape.contract.symbol} {'STRONG BUY' if up else 'STRONG SELL'} @ {b.c:g} — " + " · ".join(why) +
                               (" · ✅ அடுத்த candle confirm செய்தது" if st == "CONFIRMED" else " · ❌ அடுத்த candle தோல்வி — entry வேண்டாம்"
                                if st == "FAILED" else f" · ⏳ அடுத்த 5-min candle {mid:g}-க்கு {'மேல்' if up else 'கீழ்'} close ஆனால் மட்டும் entry") +
                               " (institution மாதிரி activity, estimated)."))
        elif pts >= 4 and vx >= 1.5 and abs(dp) >= 20 and blocked:
            tape.__dict__.setdefault("_inst_skip", {})[b.start] = blocked
    return out[-n:]


_ACC = {"file": None, "rows": None}


def inst_accuracy(marks, path=None):
    """v256: follow-through record of STRONG BUY / SELL marks (CONFIRMED vs FAILED on the next candle, and ≥ 1 candle-range
    move within 3 candles = WORKED). Kept in logs/fdx_inst.json so the number is over many days, not just today."""
    import json, pathlib
    import os
    f = pathlib.Path(path or os.environ.get("FDX_INST_FILE") or pathlib.Path(__file__).resolve().parents[1] / "logs" / "fdx_inst.json")
    if _ACC["rows"] is None or _ACC["file"] != str(f):
        try:
            _ACC["rows"] = json.loads(f.read_text())
        except Exception:
            _ACC["rows"] = {}
        _ACC["file"] = str(f)
    R = _ACC["rows"]
    changed = False
    for m in marks:
        if m.get("status") in ("CONFIRMED", "FAILED") and m.get("fav") is not None:
            k = f"{m['symbol']}|{m['t']}|{m['side']}"
            v = dict(s=m["status"], w=bool(m["fav"] >= (m.get("R") or 0) and m["status"] == "CONFIRMED"), side=m["side"])
            if R.get(k) != v:
                R[k] = v
                changed = True
    if changed:
        try:
            f.parent.mkdir(parents=True, exist_ok=True)
            keep = dict(list(R.items())[-3000:])
            f.write_text(json.dumps(keep))
            _ACC["rows"] = keep
            R = keep
        except Exception:
            pass
    vals = list(R.values())
    n = len(vals)
    conf = sum(1 for v in vals if v["s"] == "CONFIRMED")
    work = sum(1 for v in vals if v["w"])
    return dict(n=n, confirmed=round(100 * conf / n) if n else None, worked=round(100 * work / n) if n else None,
                worked_after_confirm=round(100 * work / conf) if conf else None)


def _pace(tape, bars):
    """Volume of the forming 5-min candle projected to 5 min ÷ median completed candle."""
    vols = [b.total for b in bars[-20:]]
    if len(vols) < 4:
        return None
    med = statistics.median(vols) or 0
    cur = [a for a in list(tape.minutes) + [tape.current] if a.start >= tape.current.start // 300 * 300 and a.c is not None]
    el = len(cur)
    tot = sum(a.total for a in cur)
    if el >= 2 and med:
        return round(tot * 5 / el / med, 1)
    return round(bars[-1].total / med, 1) if med and bars else None


def nse_hours(now):
    t = time.gmtime(now + 19800)
    m = t.tm_hour * 60 + t.tm_min
    return t.tm_wday < 5 and 555 <= m < 930


def session_ok(sym, now):
    """v253 user rule: 09:15–15:30 → Indian market symbols only · after 15:30 / weekends → MCX only."""
    return (sym in MCX) != nse_hours(now)


def picks(engine, per, now, k=5):
    rows, secs = [], {}
    for sym, x in per.items():
        if x.get("error") or not x.get("fresh") or not session_ok(sym, now):
            continue
        tape, rd, press = x["tape"], x.get("rd") or {}, x.get("press") or {}
        if F.market(now, tape.contract.exchange, engine.cfg) != "OPEN":
            continue
        bars = x.get("bars") or []
        bp = press.get("buy_pct")
        ltp = tape.latest.ltp
        day_o = next((a.o for a in tape.minutes if a.o), None) or ltp
        chg = (ltp / day_o - 1) * 100 if day_o else 0
        mv5 = (bars[-1].c - bars[-1].o) if bars else 0
        vx = _pace(tape, bars)
        inst = [i for i in tape.__dict__.get("_inst", []) if now - i["t"] <= 1800 and i.get("status") != "FAILED"]
        sec = sector(sym)
        s = secs.setdefault(sec, dict(sector=sec, n=0, bp=[], chg=[], up=0, dn=0))
        s["n"] += 1
        if bp is not None:
            s["bp"].append(bp)
        s["chg"].append(chg)
        side = rd.get("side") or ("CE" if (bp or 50) >= 50 else "PE")
        d = 1 if side == "CE" else -1
        agree = []
        if bp is not None and (bp - 50) * d >= 5:
            agree.append(f"buyers {bp}%" if d > 0 else f"sellers {100 - bp}%")
        if mv5 * d > 0:
            agree.append("5m candle " + ("பச்சை" if d > 0 else "சிவப்பு"))
        if chg * d > 0:
            agree.append(f"இன்று {chg:+.2f}%")
        if vx and vx >= 1.3:
            agree.append(f"volume {vx}×")
        ins = [i for i in inst if i["side"] == side]
        if ins:
            agree.append("🏦 " + ins[-1]["kind"])
        if (x.get("dir") or {}).get("label"):
            pass
        against = [i for i in inst if i["side"] != side]
        if len(agree) < 3 or against and not ins:
            continue                                     # needs price, flow and day move on the same side
        if d > 0:
            s["up"] += 1
        else:
            s["dn"] += 1
        score = (rd.get("score") or 0)
        rank = round(score * .55 + min(vx or 0, 3) / 3 * 15 + min(abs((bp or 50) - 50), 30) / 30 * 15 + (15 if ins else 0), 1)
        st = (tape.evaluation or {}).get("status")
        rows.append(dict(symbol=sym, side=side, score=score, rank=rank, ltp=ltp, chg=round(chg, 2), buy_pct=bp, vx=vx,
                         sector=sec, inst=bool(ins), why=agree, option=(rd.get("option") or {}).get("contract"),
                         status=st, pending=[r["name"] for r in rd.get("rows", []) if not r.get("ok")][:3],
                         dir=(x.get("dir") or {}).get("label")))
    board = []
    for s in secs.values():
        b = round(statistics.mean(s["bp"]), 1) if s["bp"] else None
        board.append(dict(sector=s["sector"], n=s["n"], buy_pct=b, chg=round(statistics.mean(s["chg"]), 2) if s["chg"] else 0,
                          up=s["up"], dn=s["dn"], mood="BUYERS" if b and b >= 55 else "SELLERS" if b and b <= 45 else "MIXED"))
    board.sort(key=lambda r: -(r["buy_pct"] or 50))
    mood = {x["sector"]: x["mood"] for x in board}
    mo = market_mood(engine, per, now)
    for r in rows:                                     # v252: lights + tier + strike + plan
        r["_mood"] = (mo or {}).get("mood")
        x = per[r["symbol"]]
        sec_ok = mood.get(r["sector"]) == ("BUYERS" if r["side"] == "CE" else "SELLERS")
        _finish(engine, r, x["tape"], x.get("bars") or [], x.get("rd") or {}, sec_ok, now)
    order = {"BEST": 0, "GOOD": 1, "WATCH": 2}
    key = lambda r: (order[r["tier"]], -r["rank"])
    ce = sorted([r for r in rows if r["side"] == "CE"], key=key)[:k]
    pe = sorted([r for r in rows if r["side"] == "PE"], key=key)[:k]
    for r in ce + pe:
        r["adv"] = per[r["symbol"]]["tape"].__dict__.get("_adv")
    for r in rows:
        r.pop("_mood", None)
    return dict(ce=ce, pe=pe, sectors=board, breakouts=breakouts(engine, per, now), mood=mo,
                advance=[a for a in (x["tape"].__dict__.get("_adv") for s_, x in per.items() if session_ok(s_, now)) if a][:6], scanned=sum(1 for x in per.values() if x.get("fresh") and not x.get("error")),
                t=now, note="Auto picks = rules agreeing right now (estimated order flow + Angel prices). "
                            "Rank / score ≠ win %. Click = footprint திறக்கும். Paper only.")


def _vwap(tape):
    num = den = 0.0
    for a in list(tape.minutes) + [tape.current]:
        if a.c is not None and a.total:
            num += (a.h + a.l + a.c) / 3 * a.total
            den += a.total
    return num / den if den else None


def _option(engine, tape, side, rd):
    """Strike to take: the liquid near-ATM option FOOTDEX already priced; else the nearest-expiry ATM contract."""
    o = rd.get("option")
    if o and o.get("contract"):
        pl = o.get("plan") or {}
        ask = o.get("ask") or o.get("ltp")
        return dict(contract=o["contract"], strike=o.get("strike"), expiry=o.get("expiry"), premium=ask, lot=o.get("lot"),
                    cost=round(ask * o["lot"]) if ask and o.get("lot") else None, sl=pl.get("sl"), targets=pl.get("targets"),
                    liquid=True)
    und, best = tape.latest.ltp, None
    for c in engine.catalog.values():
        if c.symbol != tape.contract.symbol or c.side != side or c.exchange != tape.contract.exchange or not und:
            continue
        k = (c.expiry, abs(c.strike - und))
        if best is None or k < best[0]:
            best = (k, c)
    if not best:
        return None
    c = best[1]
    q = engine.quotes.get(c.key)
    px = (q.ask or q.ltp) if q else None
    return dict(contract=c.contract, strike=c.strike, expiry=c.expiry, premium=px, lot=c.lot,
                cost=round(px * c.lot) if px and c.lot else None, sl=None, targets=None, liquid=False)


def FP_levels(tape):
    try:
        from krt import footdex_pro as FP
        return FP.levels(tape) or {}
    except Exception:
        return {}


def _finish(engine, r, tape, bars, rd, sec_ok, now):
    d = 1 if r["side"] == "CE" else -1
    bp, ltp = r.get("buy_pct"), tape.latest.ltp
    vw = _vwap(tape)
    b = bars[-1] if bars else None
    L = [("Flow", bp is not None and (bp - 50) * d >= 10, f"{'buyers' if d > 0 else 'sellers'} {bp if d > 0 else 100 - (bp or 50)}%"),
         ("5m candle", bool(b) and (b.c - b.o) * d > 0, "5m candle " + ("பச்சை" if d > 0 else "சிவப்பு")),
         ("Today", r["chg"] * d > 0, f"இன்று {r['chg']:+.2f}%"),
         ("Volume", (r.get("vx") or 0) >= 1.3, f"volume {r.get('vx') or '–'}×"),
         ("VWAP", vw is not None and (ltp - vw) * d > 0, f"VWAP {vw:,.1f} " + ("மேலே" if d > 0 else "கீழே") if vw else "VWAP"),
         ("Institution", bool(r.get("inst")), "🏦 institution"),
         ("Sector", sec_ok, r["sector"] + (" buyers" if d > 0 else " sellers")),
         ("Score", (r.get("score") or 0) >= 70, f"score {r.get('score')}"),
         ("Option", bool((rd.get("option") or {}).get("contract")), "liquid option")]
    # v255: 10th light = history (how often this kind of break reached 1R on this symbol, ~20 days)
    try:
        from krt import footdex_reach as FR
        od = (FR._C.get(tape.contract.symbol) or (0, {}))[1].get("UP" if d > 0 else "DN") or {}
    except Exception:
        od = {}
    hp = (od.get("p") or [None])[0] if od.get("enough") else None
    L.append(("History", hp is not None and hp >= 55, f"history T1 {hp}% (n {od.get('n')})" if hp is not None else "history குறைவு"))
    lit = sum(1 for x in L if x[1])
    r["lights"] = [dict(k=k, ok=bool(ok), ta=ta) for k, ok, ta in L]
    r["lit"] = lit
    # v255 quality gates — BEST only when nothing important is against the trade (user: Auto picks were losing)
    gates = []
    mood_k = (r.get("_mood") or "")
    if (d > 0 and mood_k in ("FEAR", "PANIC")) or (d < 0 and mood_k in ("HAPPY", "EUPHORIA")):
        gates.append(f"market mood {mood_k} — எதிர் பக்கம்")
    two = bars[-2:] if len(bars) >= 2 else []
    if len(two) < 2 or not all((x.c - x.o) * d > 0 for x in two):
        gates.append("கடைசி 2 × 5-min candles ஒரே பக்கம் இல்லை")
    tm = time.gmtime(now + 19800)
    hm = tm.tm_hour * 60 + tm.tm_min
    if tape.contract.exchange != "MCX" and (hm < 570 or 720 <= hm < 810 or hm >= 885):
        gates.append("நேரம்: 9:30 முன் / lunch 12:00–13:30 / 14:45 பின்")
    lv = FP_levels(tape)
    orh, orl = lv.get("or_high"), lv.get("or_low")
    if orh and orl and not ((d > 0 and ltp > orh) or (d < 0 and ltp < orl)):
        gates.append("Opening range (15 min) இன்னும் உடைக்கவில்லை")
    atr = (sum(x.h - x.l for x in bars[-14:]) / len(bars[-14:])) if bars else 0
    if vw is not None and atr and (ltp - vw) * d > 2.5 * atr:
        gates.append("VWAP-இலிருந்து ரொம்ப தூரம் — late, chase வேண்டாம்")
    if hp is not None and hp < 40:
        gates.append(f"history: இதே மாதிரி break {hp}% தான் T1 போனது")
    r["gates"] = gates
    sc_ = r.get("score") or 0
    r["tier"] = "BEST" if lit >= 7 and sc_ >= 70 and not gates else "GOOD" if lit >= 6 and len(gates) <= 1 and not any("mood" in g or "history" in g for g in gates) else "WATCH"
    r["opt"] = _option(engine, tape, r["side"], rd)
    if b:
        w = tape.width
        trig = (b.h + w) if d > 0 else (b.l - w)
        sl = (b.l - w) if d > 0 else (b.h + w)
        R = abs(trig - sl) or w
        r["plan"] = dict(trigger=round(trig, 2), sl=round(sl, 2), t1=round(trig + d * 1.5 * R, 2), t2=round(trig + d * 2.5 * R, 2),
                         ta=(f"5-min close {trig:,.2f} " + ("மேலே" if d > 0 else "கீழே") + f" → {r['side']} வாங்கு · SL {sl:,.2f} · "
                             f"T1 {trig + d * 1.5 * R:,.2f}"))


def breakouts(engine, per, now, vx_min=2.0):
    """Strong-volume BREAKOUT / BREAKDOWN of today's range on a completed 5-min candle (last 15 min)."""
    out = []
    for sym, x in per.items():
        if x.get("error") or not x.get("fresh") or not session_ok(sym, now):
            continue
        tape, bars = x["tape"], x.get("bars") or []
        if len(bars) < 7:
            continue
        for i in range(len(bars) - 1, max(5, len(bars) - 4), -1):
            b, prev = bars[i], bars[:i]
            if now - (b.start + 300) > 900:
                break
            med = statistics.median([a.total for a in prev[-20:]]) or 0
            if not med or not b.total:
                continue
            vx, dp = b.total / med, 100 * b.delta / b.total
            hi, lo = max(a.h for a in prev), min(a.l for a in prev)
            kind = "BREAKOUT" if b.c > hi and dp > 10 else "BREAKDOWN" if b.c < lo and dp < -10 else None
            if kind and vx >= vx_min:
                up = kind == "BREAKOUT"
                out.append(dict(symbol=sym, kind=kind, side="CE" if up else "PE", t=b.start, price=b.c, level=hi if up else lo,
                                vx=round(vx, 1), dp=round(dp, 1),
                                ta=f"⚡ STRONG VOLUME {'BREAKOUT ▲' if up else 'BREAKDOWN ▼'} {sym} {b.c:,.2f} — இன்றைய "
                                   f"{'high' if up else 'low'} {(hi if up else lo):,.2f} உடைந்தது · volume {vx:.1f}× · delta {dp:+.0f}%"))
                break
    out.sort(key=lambda z: (-z["t"], -z["vx"]))
    return out[:8]


def advance(tape, now):
    """v253 ADVANCE BUY / SELL level — big players absorbing BEFORE the move: the last 6 completed minutes trade in a tight
    range (≤ 0.6 × 5-min ATR) while cumulative delta is strongly one-sided (≥ 2.5 × median |1-min delta| and ≥ 20 % of the
    volume) and price has NOT yet broken the last hour's high (low). Level = range high (low) + 1 tick; zone = the range.
    ESTIMATED order flow — a level to watch, not an order."""
    from krt import footdex_pro as FP
    m = [a for a in list(tape.minutes)[-36:] if a.c is not None and not a.bad]
    b5 = FP.five(tape, 20)
    if len(m) < 18 or len(b5) < 13:
        return None
    w6 = m[-6:]
    hi, lo = max(a.h for a in w6), min(a.l for a in w6)
    trs = [max(b.h - b.l, abs(b.h - a.c), abs(b.l - a.c)) for a, b in zip(b5[-15:-1], b5[-14:])]
    atr = sum(trs) / len(trs) if trs else 0
    med = statistics.median([abs(a.delta) for a in m[:-6]]) or 0
    cd, vol = sum(a.delta for a in w6), sum(a.total for a in w6) or 1
    if not atr or not med or hi - lo > .6 * atr or abs(cd) < 2.5 * med or abs(cd) < .2 * vol:
        return None
    d = 1 if cd > 0 else -1
    hh, ll = max(b.h for b in b5[-12:]), min(b.l for b in b5[-12:])
    ltp, w = tape.latest.ltp, tape.width
    if (d > 0 and ltp > hh) or (d < 0 and ltp < ll):
        return None                                        # already broke out — not "advance" any more
    ev = [e for e in tape.__dict__.get("edge_events", []) if e["kind"] == ("BIG BUYERS" if d > 0 else "BIG SELLERS") and now - e["t"] <= 900]
    trig = round((hi + w) if d > 0 else (lo - w), 2)
    sl = round((lo - w) if d > 0 else (hi + w), 2)
    up = d > 0
    return dict(symbol=tape.contract.symbol, side="CE" if up else "PE", kind="ADVANCE BUY" if up else "ADVANCE SELL", t=w6[-1].start,
                zone=[round(lo, 2), round(hi, 2)], trigger=trig, sl=sl, cd=round(cd), share=round(100 * cd / vol), bursts=len(ev),
                ta=(f"🟠 {'ADVANCE BUY' if up else 'ADVANCE SELL'} {tape.contract.symbol}: கடைசி 6 நிமிஷம் விலை {lo:g}–{hi:g}-க்குள் "
                    f"நிற்கிறது, ஆனால் {'buyers' if up else 'sellers'} delta {cd:+.0f} ({100 * cd / vol:+.0f}% volume)"
                    + (f" · 🐋 burst ×{len(ev)}" if ev else "") + f" — பெரிய player முன்கூட்டியே {'வாங்குகிறார்' if up else 'விற்கிறார்'}. "
                    f"Zone {lo:g}–{hi:g} · {trig:g} {'மேலே' if up else 'கீழே'} போனால் move தொடங்கும் · SL {sl:g}. (estimated, paper)"))


_MOOD = {}
MOODS = {
    "EUPHORIA": ("🤩", "#22c55e", "மிக மகிழ்ச்சி — எல்லாம் ஏறுது. Late entry ஆபத்து; pullback-ல் மட்டும் CE."),
    "HAPPY": ("😊", "#4ade80", "மகிழ்ச்சி — buyers முன்னிலை. CE setups-க்கு ஆதரவு; dips-ல் வாங்கலாம்."),
    "CONFUSED": ("😕", "#eab308", "குழப்பம் — signals ஒன்றுக்கொன்று எதிர். Range trade / காத்திரு; size குறை."),
    "FEAR": ("😨", "#f97316", "பயம் — sellers முன்னிலை. PE setups-க்கு ஆதரவு; CE-ல் கவனம்."),
    "PANIC": ("😱", "#ef4444", "பீதி / crash — வேகமான விற்பனை. PE மட்டும்; CE வேண்டாம். SL கண்டிப்பா."),
}


def market_mood(engine, per, now):
    """v253 Market Mood from live FOOTDEX data: index move, breadth (up vs down symbols), buyers % (last 5 min),
    institution STRONG BUY vs SELL (30 min). Indian market 09:15–15:30, MCX after."""
    nse = nse_hours(now)
    rows = [(s, x) for s, x in per.items() if not x.get("error") and x.get("fresh") and session_ok(s, now)]
    if not rows:
        return None
    chg = {}
    for s, x in rows:
        t = x["tape"]
        o = next((a.o for a in t.minutes if a.o), None) or t.latest.ltp
        chg[s] = (t.latest.ltp / o - 1) * 100 if o else 0
    lead = [s for s in (("NIFTY", "BANKNIFTY", "SENSEX") if nse else ("CRUDEOIL", "GOLD", "SILVER")) if s in chg]
    idx = statistics.mean([chg[s] for s in lead]) if lead else statistics.mean(chg.values())
    up = sum(1 for v in chg.values() if v > .05)
    dn = sum(1 for v in chg.values() if v < -.05)
    br = round(100 * up / max(1, up + dn))
    bps = [x["press"].get("buy_pct") for s, x in rows if (x.get("press") or {}).get("buy_pct") is not None]
    bp = round(statistics.mean(bps), 1) if bps else 50
    ib = sum(1 for s, x in rows for i in x["tape"].__dict__.get("_inst", []) if now - i["t"] <= 1800 and i["side"] == "CE" and i.get("status") != "FAILED")
    isl = sum(1 for s, x in rows for i in x["tape"].__dict__.get("_inst", []) if now - i["t"] <= 1800 and i["side"] == "PE" and i.get("status") != "FAILED")
    votes = (1 if idx > .15 else -1 if idx < -.15 else 0) + (1 if br >= 60 else -1 if br <= 40 else 0) + \
            (1 if bp >= 55 else -1 if bp <= 45 else 0) + (1 if ib > isl + 1 else -1 if isl > ib + 1 else 0)
    # v255 smoothing: votes averaged over ~10 min (EMA) and a new mood must hold 3 minutes before it shows → no flip-flop
    M = _MOOD.setdefault("NSE" if nse else "MCX", dict(ema=float(votes), t=now, k=None, cand=None, since=now))
    a = min(1.0, max(0.0, (now - M["t"]) / 600.0))
    M["ema"], M["t"] = M["ema"] + a * (votes - M["ema"]), now
    v = M["ema"]
    if idx <= -.8 or (br <= 20 and isl >= 3) or (idx <= -.5 and v <= -2.5):
        k = "PANIC"
    elif idx >= .8 and br >= 80:
        k = "EUPHORIA"
    elif v >= 1.5:
        k = "HAPPY"
    elif v <= -1.5:
        k = "FEAR"
    else:
        k = "CONFUSED"
    if M["k"] is None or k in ("PANIC",):
        M["k"], M["cand"] = k, None
    elif k != M["k"]:
        if M["cand"] != k:
            M["cand"], M["since"] = k, now
        elif now - M["since"] >= 180:
            M["k"], M["cand"] = k, None
    else:
        M["cand"] = None
    k = M["k"]
    em, col, ta = MOODS[k]
    parts = [dict(k=("Index " + "/".join(lead)) if lead else "Average", v=f"{idx:+.2f}%", ok=idx > .15, bad=idx < -.15),
             dict(k="Breadth", v=f"{up}↑ / {dn}↓ ({br}%)", ok=br >= 60, bad=br <= 40),
             dict(k="Buyers (5 min)", v=f"{bp}%", ok=bp >= 55, bad=bp <= 45),
             dict(k="🏦 Institution 30 min", v=f"{ib} buy / {isl} sell", ok=ib > isl + 1, bad=isl > ib + 1)]
    nxt = (f"→ {M['cand']} ஆக மாறலாம் ({int(now - M['since'])} s)" if M.get("cand") else None)
    return dict(mood=k, emoji=em, color=col, ta=ta, parts=parts, votes=votes, avg=round(v, 2), next=nxt, session="NSE" if nse else "MCX", n=len(rows),
                note="Mood = live rule summary of FOOTDEX symbols (estimated order flow). Not a prediction.")


# ═══════════════ v265 🤖 FOOTDEX AUTO CALL — the system picks ONE call from the Auto picks and paper-tracks it live ═══════════════
import json as _json
import os as _os
import pathlib as _pl

AUTO = {"day": None, "list": [], "loaded": False}
AUTO_FILE = _pl.Path(_os.environ.get("FDX_AUTO_FILE") or _pl.Path(__file__).resolve().parents[1] / "logs" / "fdx_auto.json")
AUTO_CFG = dict(min_lit=6, cool_s=600, max_day=10, nse_exit=920, mcx_exit=1400)      # 15:20 NSE · 23:20 MCX


def _auto_load():
    if AUTO["loaded"]:
        return
    AUTO["loaded"] = True
    try:
        AUTO["all"] = _json.loads(AUTO_FILE.read_text())
    except Exception:
        AUTO["all"] = []


def _auto_save():
    try:
        AUTO_FILE.parent.mkdir(parents=True, exist_ok=True)
        keep = [x for x in AUTO.get("all", []) if x.get("day") != AUTO["day"]][-300:] + AUTO["list"]
        tmp = AUTO_FILE.with_suffix(".tmp")
        tmp.write_text(_json.dumps(keep, ensure_ascii=False))
        tmp.replace(AUTO_FILE)
        AUTO["all"] = keep
    except Exception:
        pass


def _quote_of(engine, contract):
    for c in engine.catalog.values():
        if c.contract == contract:
            q = engine.quotes.get(c.key)
            return (q.ltp or None) if q else None, c
    return None, None


def auto_call(engine, P, now):
    """every poll: (1) track the open auto call on FOOTDEX's own option quotes — SL · T1 (SL → entry) · T2 · 15:20 / 23:20 exit;
    (2) if nothing is open and the cooldown passed, take the best BEST / GOOD pick (≥ 6 lights, option priced, plan ready).
    Premium SL / targets = chart plan × delta 0.5. Paper only, saved to logs/fdx_auto.json."""
    _auto_load()
    tm = time.gmtime(now + 19800)
    day, hm = time.strftime("%Y-%m-%d", tm), tm.tm_hour * 60 + tm.tm_min
    if AUTO["day"] != day:
        AUTO["day"] = day
        AUTO["list"] = [x for x in AUTO.get("all", []) if x.get("day") == day]
    ch = False
    for x in AUTO["list"]:
        if x["status"] not in ("OPEN", "T1 HIT"):
            continue
        lt, c = _quote_of(engine, x["contract"])
        if not lt:
            continue
        x["ltp"], x["pnl"] = lt, round((lt - x["entry"]) * x["lot"])
        x["hi"] = max(x.get("hi") or lt, lt)
        st = None
        end = AUTO_CFG["mcx_exit"] if x.get("exch") == "MCX" else AUTO_CFG["nse_exit"]
        if lt <= x["sl"]:
            st = "T1 → SL (cost)" if x["status"] == "T1 HIT" else "SL HIT"
        elif lt >= x["t2"]:
            st = "T2 DONE ✓"
        elif hm >= end:
            st = "TIME EXIT"
        elif lt >= x["t1"] and x["status"] == "OPEN":
            x["status"], x["sl"], x["t1_at"] = "T1 HIT", x["entry"], time.strftime("%H:%M", tm)
            ch = True
        if st:
            x.update(status=st, exit=lt, closed=time.strftime("%H:%M", tm), closed_t=now, pnl=round((lt - x["entry"]) * x["lot"]))
            x["net"] = x["pnl"] - 60
            ch = True
    opn = [x for x in AUTO["list"] if x["status"] in ("OPEN", "T1 HIT")]
    last = max([x.get("closed_t") or x.get("t") or 0 for x in AUTO["list"]] or [0])
    if not opn and len(AUTO["list"]) < AUTO_CFG["max_day"] and now - last >= AUTO_CFG["cool_s"]:
        cand = [r for r in (P.get("ce") or []) + (P.get("pe") or []) if r.get("tier") in ("BEST", "GOOD") and (r.get("lit") or 0) >= AUTO_CFG["min_lit"]
                and (r.get("opt") or {}).get("premium") and (r.get("opt") or {}).get("lot") and r.get("plan")]
        cand.sort(key=lambda r: ({"BEST": 0, "GOOD": 1}[r["tier"]], -(r.get("lit") or 0), -(r.get("rank") or 0)))
        for r in cand[:1]:
            o, pl = r["opt"], r["plan"]
            R = abs(r["ltp"] - pl["sl"]) or abs(pl["trigger"] - pl["sl"])
            prem = float(o["premium"])
            x = dict(day=day, t=now, time=time.strftime("%H:%M", tm), symbol=r["symbol"], side=r["side"], contract=o["contract"], strike=o.get("strike"),
                     expiry=o.get("expiry"), lot=int(o["lot"]), entry=round(prem, 2), sl=round(max(.05, prem - .5 * R), 2),
                     t1=round(prem + .5 * abs(pl["t1"] - r["ltp"]), 2), t2=round(prem + .5 * abs(pl["t2"] - r["ltp"]), 2),
                     spot=r["ltp"], spot_sl=pl["sl"], spot_t1=pl["t1"], spot_t2=pl["t2"], tier=r["tier"], lit=r.get("lit"), score=r.get("score"),
                     why=r.get("why") or [], gates=r.get("gates") or [], status="OPEN", ltp=round(prem, 2), pnl=0,
                     exch=getattr(_quote_of(engine, o["contract"])[1], "exchange", None))
            x["sl0"] = x["sl"]
            AUTO["list"].append(x)
            ch = True
    if ch:
        _auto_save()
    L = AUTO["list"]
    cl = [x for x in L if x["status"] not in ("OPEN", "T1 HIT")]
    hist = [x for x in AUTO.get("all", []) if x.get("day") != day][-40:]
    return dict(open=[x for x in L if x["status"] in ("OPEN", "T1 HIT")], today=list(reversed(L)), closed=len(cl),
                wins=sum(1 for x in cl if (x.get("pnl") or 0) > 0), net=sum(x.get("net", x.get("pnl") or 0) for x in cl),
                past=list(reversed(hist)), past_net=sum(x.get("net", x.get("pnl") or 0) for x in hist if x["status"] not in ("OPEN", "T1 HIT")))
