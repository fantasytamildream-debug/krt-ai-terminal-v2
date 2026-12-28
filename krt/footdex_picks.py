"""v251 FOOTDEX Auto picks + institution activity.

institutional(tape)  → STRONG BUY / STRONG SELL marks on completed 5-min candles where volume, delta,
                       big-player bursts, stacked imbalance and the close all agree (ESTIMATED order flow).
picks(engine, per)   → top 5 CE + top 5 PE setups across every live FOOTDEX symbol, plus a sector board.

Scores are rule agreement, never a win probability. Paper only.
"""
import statistics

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
        if pts >= 4 and vx >= 1.5 and abs(dp) >= 20 and (b.c - b.o) * d > 0:
            up = d > 0
            out.append(dict(t=b.start, side="CE" if up else "PE", kind="STRONG BUY" if up else "STRONG SELL", score=pts,
                            price=b.c, low=b.l, high=b.h, vx=round(vx, 1), dp=round(dp, 1), why=why, symbol=tape.contract.symbol,
                            ta=f"🏦 {tape.contract.symbol} {'STRONG BUY' if up else 'STRONG SELL'} @ {b.c:g} — " + " · ".join(why) +
                               " (institution மாதிரி activity, estimated)."))
    return out[-n:]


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


def picks(engine, per, now, k=5):
    rows, secs = [], {}
    for sym, x in per.items():
        if x.get("error") or not x.get("fresh"):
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
        inst = [i for i in tape.__dict__.get("_inst", []) if now - i["t"] <= 1800]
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
    ce = sorted([r for r in rows if r["side"] == "CE"], key=lambda r: -r["rank"])[:k]
    pe = sorted([r for r in rows if r["side"] == "PE"], key=lambda r: -r["rank"])[:k]
    board = []
    for s in secs.values():
        b = round(statistics.mean(s["bp"]), 1) if s["bp"] else None
        board.append(dict(sector=s["sector"], n=s["n"], buy_pct=b, chg=round(statistics.mean(s["chg"]), 2) if s["chg"] else 0,
                          up=s["up"], dn=s["dn"], mood="BUYERS" if b and b >= 55 else "SELLERS" if b and b <= 45 else "MIXED"))
    board.sort(key=lambda r: -(r["buy_pct"] or 50))
    return dict(ce=ce, pe=pe, sectors=board, scanned=sum(1 for x in per.values() if x.get("fresh") and not x.get("error")),
                t=now, note="Auto picks = rules agreeing right now (estimated order flow + Angel prices). "
                            "Rank / score ≠ win %. Click = footprint திறக்கும். Paper only.")
