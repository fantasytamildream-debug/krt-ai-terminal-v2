"""FOOTDEX insight layer (v245) — read-only analysis on top of the FOOTDEX engine.

Nothing here changes the FOOTDEX signal rules, risk limits or paper engine: the call itself still comes only from
footdex.setup() → Engine.consider() → Engine.manage(). This module explains the market in simple Tamil:
scanner status, main decision, buyer / seller pressure, footprint patterns, volume-profile levels, direction,
multi-timeframe, pre-alerts, top-3 developing setups, readiness score, why / why-no call, traps, paper tracking,
risk dashboard and per-setup statistics.

All order-flow numbers come from ESTIMATED classification of Angel snap-quote ticks (see footdex.py). Percentages
are shares of classified traded volume — never buyer counts and never a win probability. Scores are rule
agreement only.
"""
from __future__ import annotations

import math
import statistics
import time
from collections import defaultdict

from krt import footdex as F

TA = {   # simple Tamil lines
    "NO TRADE": "இப்போது சரியான வாய்ப்பு இல்லை.",
    "WATCHING": "Setup உருவாகிறது. காத்திருக்கவும்.",
    "CE SETUP": "வாங்கும் அழுத்தம் அதிகரிக்கிறது. இன்னும் call இல்லை — confirmation-க்கு காத்திருக்கவும்.",
    "PE SETUP": "விற்கும் அழுத்தம் அதிகரிக்கிறது. இன்னும் call இல்லை — confirmation-க்கு காத்திருக்கவும்.",
    "CONFIRMED": "Setup உறுதியாகியுள்ளது. Entry இன்னும் ஆகவில்லை.",
    "ACTIVE": "Paper Entry ஆகியுள்ளது.",
    "MISSED": "Entry வாய்ப்பு கடந்துவிட்டது.",
    "TARGET HIT": "Target அடைந்துள்ளது.",
    "SL HIT": "Stoploss அடைந்துள்ளது.",
    "EXIT": "Setup உடைந்தது / நேரம் முடிந்தது — paper exit ஆனது.",
    "STALE DATA": "பழைய தகவல். புதிய சிக்னல் நிறுத்தப்பட்டுள்ளது.",
    "CLOSED": "Market / FOOTDEX session நேரம் இல்லை.",
}
LEVEL_TA = {"POC": "அதிக Volume நடந்த விலை.", "VAH": "Value Area மேல்பகுதி.", "VAL": "Value Area கீழ்பகுதி.",
            "HVN": "அதிக வர்த்தகம் நடைபெற்ற பகுதி.", "LVN": "குறைந்த வர்த்தகம் நடைபெற்ற பகுதி.",
            "Prev POC": "முந்தைய session-ல் அதிக volume நடந்த விலை.",
            "Developing POC": "இன்று இதுவரை அதிக volume நடந்த விலை (மாறிக்கொண்டே இருக்கும்)."}
TEST_TA = {"stack": "Stacked imbalance (3+ விலை வரிசையில் ஒரே பக்க அழுத்தம்) இன்னும் இல்லை.",
           "delta": "Delta / CVD இந்த திசைக்கு உறுதியாக இல்லை.",
           "profile": "Breakout confirmation வரவில்லை — VAH / VAL / POC கடக்கவில்லை.",
           "price": "Volume / விலை expansion போதவில்லை.",
           "alignment": "15 நிமிஷ trend ஒத்துப்போகவில்லை."}
TEST_SHORT = {"stack": "Stacked imbalance", "delta": "Delta / CVD", "profile": "VAH / VAL / POC breakout",
              "price": "Volume + price expansion", "alignment": "15 min trend"}
SIDE_TA = {"CE": "CE (வாங்கும் பக்கம்)", "PE": "PE (விற்கும் பக்கம்)"}


def _fin(x, nd=2):
    return round(x, nd) if isinstance(x, (int, float)) and math.isfinite(x) else None


def _sg(x):
    return (x > 0) - (x < 0)


# ───────────────────────── bars ─────────────────────────
def aligned(tape, sec):
    """Last COMPLETED candle of `sec` seconds (exchange-aligned) and the developing one."""
    end = tape.current.start // sec * sec
    done = [a for a in tape.minutes if end - sec <= a.start < end]
    dev = [a for a in tape.minutes if a.start >= end] + [tape.current]
    full = len(done) == sec // 60 and not any(a.bad or a.c is None for a in done)
    return (F.merge(done) if done else None), full, F.merge(dev), end


def five_bars(tape, n=14):
    """Completed 5-minute bars, oldest first (gap bars excluded)."""
    groups = defaultdict(list)
    for a in tape.minutes:
        groups[a.start // 300 * 300].append(a)
    out = []
    for t in sorted(groups)[-n - 1:]:
        rows = groups[t]
        if len(rows) == 5 and t + 300 <= tape.current.start:
            b = F.merge(rows)
            if b.c is not None and not b.bad:
                out.append(b)
    return out[-n:]


def bar_dir(b):
    if b is None or b.c is None:
        return "Neutral"
    s = _sg(b.c - b.o) + _sg(b.delta)
    return "Bullish" if s >= 1 and b.c >= b.o else "Bearish" if s <= -1 and b.c <= b.o else "Neutral"


def pressure(bars, prev_bars=None):
    buy = sell = unk = tot = 0
    for b in bars:
        for v in b.levels.values():
            sell += v[0]; buy += v[1]; unk += v[2]
        tot += b.total
    unk += max(0, tot - (buy + sell + unk))
    cls = buy + sell
    bp = round(100 * buy / cls) if cls else None
    out = dict(buy_pct=bp, sell_pct=(100 - bp) if bp is not None else None,
               classified=cls, unclassified=unk, coverage=round(100 * cls / tot, 1) if tot else None)
    if bp is None:
        return dict(out, control="NO DATA", strength="–", momentum="–")
    out["control"] = "BUYERS" if bp >= 55 else "SELLERS" if bp <= 45 else "BALANCED"
    out["strength"] = "STRONG" if abs(bp - 50) >= 15 else "MODERATE" if abs(bp - 50) >= 5 else "WEAK"
    if prev_bars:
        pp = pressure(prev_bars).get("buy_pct")
        if pp is not None:
            d = bp - pp
            lead = 1 if bp >= 50 else -1
            out["momentum"] = "INCREASING" if d * lead >= 5 else "DECREASING" if d * lead <= -5 else "STEADY"
    out.setdefault("momentum", "STEADY")
    return out


# ─────────────────── footprint patterns / traps ───────────────────
def patterns(tape, cfg, bars, vp):
    """Patterns on the last completed 5-min bar. All ESTIMATED (snap-quote classification)."""
    out, traps = [], []
    if len(bars) < 2:
        return out, traps
    b, p, w = bars[-1], bars[-2], tape.width
    rng = max(w, (b.h or 0) - (b.l or 0))
    pos = ((b.c - b.l) / rng) if rng else .5
    add = lambda k, side, ta: out.append(dict(k=k, side=side, ta=ta))
    run_b, rb = F.stacks(b, 1, cfg)
    run_s, rs = F.stacks(b, -1, cfg)
    singles_b = sum(1 for k in b.levels if b.levels.get(k - 1, (0, 0, 0))[0] > 0 and b.levels[k][1] >= cfg.min_volume
                    and b.levels[k][1] >= cfg.ratio * b.levels[k - 1][0])
    singles_s = sum(1 for k in b.levels if b.levels.get(k + 1, (0, 0, 0))[1] > 0 and b.levels[k][0] >= cfg.min_volume
                    and b.levels[k][0] >= cfg.ratio * b.levels[k + 1][1])
    if singles_b:
        add("Buy Imbalance", "CE", f"{singles_b} விலை வரிசையில் வாங்குதல் ≥{cfg.ratio:g}× விற்பனை.")
    if singles_s:
        add("Sell Imbalance", "PE", f"{singles_s} விலை வரிசையில் விற்பனை ≥{cfg.ratio:g}× வாங்குதல்.")
    if len(run_b) >= cfg.stack:
        add("Stacked Buy Imbalance", "CE", f"{len(run_b)} வரிசை தொடர்ந்து வாங்கும் அழுத்தம் ({rb:g}×) — buyers ஆதிக்கம்.")
    if len(run_s) >= cfg.stack:
        add("Stacked Sell Imbalance", "PE", f"{len(run_s)} வரிசை தொடர்ந்து விற்கும் அழுத்தம் ({rs:g}×) — sellers ஆதிக்கம்.")
    keys = sorted(b.levels)
    if keys:
        top, bot = keys[-2:], keys[:2]
        buy_top = sum(b.levels[k][1] for k in top); sell_bot = sum(b.levels[k][0] for k in bot)
        buy_all = sum(v[1] for v in b.levels.values()) or 1; sell_all = sum(v[0] for v in b.levels.values()) or 1
        if buy_top >= .3 * buy_all and pos < .45:
            add("Absorption", "PE", "வாங்கும் அழுத்தம் மேலே அதிகமாக உள்ளது. ஆனால் விலை மேலே செல்லவில்லை. "
                                    "Selling absorption இருக்க வாய்ப்பு உள்ளது. Confirmation வரும்வரை காத்திருக்கவும்.")
        if sell_bot >= .3 * sell_all and pos > .55:
            add("Absorption", "CE", "விற்கும் அழுத்தம் கீழே அதிகமாக உள்ளது. ஆனால் விலை கீழே போகவில்லை. "
                                    "Buying absorption இருக்க வாய்ப்பு உள்ளது. Confirmation வரும்வரை காத்திருக்கவும்.")
        ext = b.levels[keys[-1]]; exb = b.levels[keys[0]]
        if b.c > b.o and b.total and sum(ext) <= .03 * b.total and b.h > p.h:
            add("Exhaustion", "PE", "உச்சியில் volume மிகக் குறைவு — வாங்குபவர்கள் சோர்வு அடையலாம்.")
        if b.c < b.o and b.total and sum(exb) <= .03 * b.total and b.l < p.l:
            add("Exhaustion", "CE", "அடியில் volume மிகக் குறைவு — விற்பவர்கள் சோர்வு அடையலாம்.")
    if b.total and p.total and _sg(b.delta) != _sg(p.delta) and abs(b.delta) >= .15 * b.total and abs(p.delta) >= .15 * p.total:
        add("Delta Reversal", "CE" if b.delta > 0 else "PE", "Delta திசை மாறியது — அழுத்தம் " + ("buyers பக்கம்" if b.delta > 0 else "sellers பக்கம்") + " திரும்பியது.")
    if b.h > p.h and b.delta < p.delta and p.delta > 0:
        add("Delta Divergence", "PE", "விலை புதிய உச்சம், ஆனால் delta குறைகிறது — மேலே ஏற்றம் பலவீனம்.")
        traps.append(dict(k="Price-Delta Divergence", side="PE", ta="விலை ஏறுது, ஆனால் வாங்கும் அழுத்தம் குறையுது."))
    if b.l < p.l and b.delta > p.delta and p.delta < 0:
        add("Delta Divergence", "CE", "விலை புதிய தாழ்வு, ஆனால் delta உயர்கிறது — கீழே இறக்கம் பலவீனம்.")
        traps.append(dict(k="Price-Delta Divergence", side="CE", ta="விலை இறங்குது, ஆனால் விற்கும் அழுத்தம் குறையுது."))
    if b.h > p.h and b.delta > 0 and b.c < b.o and pos < .35:
        add("Possible Trapped Buyers", "PE", "மேலே வாங்கியவர்கள் சிக்கியிருக்கலாம் — விலை திரும்பி கீழே மூடியது.")
    if b.l < p.l and b.delta < 0 and b.c > b.o and pos > .65:
        add("Possible Trapped Sellers", "CE", "கீழே விற்றவர்கள் சிக்கியிருக்கலாம் — விலை திரும்பி மேலே மூடியது.")
    if b.total and b.delta >= .25 * b.total:
        add("Aggressive Buying", "CE", "Market விலைக்கே வாங்குகிறார்கள் (ask-ல்) — வேகமான buying.")
    if b.total and b.delta <= -.25 * b.total:
        add("Aggressive Selling", "PE", "Market விலைக்கே விற்கிறார்கள் (bid-ல்) — வேகமான selling.")
    vols = [x.total for x in bars[:-1]]
    med = statistics.median(vols) if len(vols) >= 4 else 0
    if med and b.total >= 2 * med:
        add("Unusual Volume Activity", "CE" if b.c >= b.o else "PE", f"இந்த 5 நிமிஷ volume சாதாரணத்தை விட {b.total / med:.1f}× அதிகம்.")
        if (b.h - b.l) <= 3 * w:
            traps.append(dict(k="High Volume Without Price Movement", side="", ta="Volume அதிகம், ஆனால் விலை நகரவில்லை — பெரிய order absorb ஆகிறது."))
    if b.h > p.h and b.c < p.h:
        add("Possible Liquidity Sweep", "PE", "முந்தைய உச்சத்துக்கு மேலே போய் திரும்பியது — stop-களை எடுத்திருக்கலாம்.")
        traps.append(dict(k="Stop Hunt / Liquidity Sweep (high)", side="PE", ta="மேலே stop hunt நடந்திருக்கலாம் — CE chase வேண்டாம்."))
    if b.l < p.l and b.c > p.l:
        add("Possible Liquidity Sweep", "CE", "முந்தைய தாழ்வுக்கு கீழே போய் திரும்பியது — stop-களை எடுத்திருக்கலாம்.")
        traps.append(dict(k="Stop Hunt / Liquidity Sweep (low)", side="CE", ta="கீழே stop hunt நடந்திருக்கலாம் — PE chase வேண்டாம்."))
    if vp:
        if p.c > vp["vah"] >= b.c:
            traps.append(dict(k="Bull Trap / Fake Breakout", side="PE", ta=f"VAH {vp['vah']:g} மேல் breakout ஆகி மீண்டும் உள்ளே வந்தது — fake breakout சாத்தியம்."))
        if p.c < vp["val"] <= b.c:
            traps.append(dict(k="Bear Trap / False Breakdown", side="CE", ta=f"VAL {vp['val']:g} கீழ் breakdown ஆகி மீண்டும் உள்ளே வந்தது — false breakdown சாத்தியம்."))
    for x in out + traps:
        x["estimated"] = True
    return out, traps


# ───────────────────────── volume profile ─────────────────────────
def profile_info(tape, ltp, bars):
    m = list(tape.minutes)
    hist = F.histogram([a for a in m + [tape.current] if a.start > tape.current.start - 3600])
    vp = F.profile(hist, tape.width) or {}
    dev = F.profile(tape.session, tape.width) or {}
    out = dict(vp=vp, developing_poc=dev.get("poc"), path=list(tape.path)[-12:])
    prev = tape.previous or {}
    out["prev_poc"] = prev.get("poc") if prev.get("poc") else None
    out["prev_day"] = prev.get("day")
    out["naked_poc"] = bool(prev.get("poc") and not tape.poc_touched)
    a = F.profile(F.histogram([x for x in m if x.start >= tape.current.start - 1800]), tape.width) or {}
    bq = F.profile(F.histogram([x for x in m if tape.current.start - 3600 <= x.start < tape.current.start - 1800]), tape.width) or {}
    if a.get("poc") and bq.get("poc"):
        d = a["poc"] - bq["poc"]
        out["migration"] = ("UP", "Value area மேலே நகர்கிறது — buyers கட்டுப்பாடு.") if d >= tape.width else \
                           ("DOWN", "Value area கீழே நகர்கிறது — sellers கட்டுப்பாடு.") if d <= -tape.width else \
                           ("FLAT", "Value area ஒரே இடத்தில் — sideways.")
    if vp and ltp:
        lv = [("VAH", vp["vah"]), ("POC", vp["poc"]), ("VAL", vp["val"])]
        if out["prev_poc"]:
            lv.append(("Prev POC", out["prev_poc"]))
        if out["developing_poc"]:
            lv.append(("Developing POC", out["developing_poc"]))
        out["levels"] = [dict(name=k, price=v, ta=LEVEL_TA[k], dist=_fin(ltp - v), dist_pct=_fin(100 * (ltp - v) / v, 3)) for k, v in lv]
        last3 = [x.c for x in m[-3:] if x.c is not None]
        if len(last3) == 3 and all(c > vp["vah"] for c in last3):
            out["acceptance"] = ("ABOVE", "VAH மேல் 3 நிமிஷம் நிலைத்திருக்கிறது — மேலே acceptance.")
        elif len(last3) == 3 and all(c < vp["val"] for c in last3):
            out["acceptance"] = ("BELOW", "VAL கீழ் 3 நிமிஷம் நிலைத்திருக்கிறது — கீழே acceptance.")
        else:
            out["acceptance"] = ("INSIDE", "விலை Value Area-க்குள் — பெரிய திசை இன்னும் இல்லை.") if vp["val"] <= ltp <= vp["vah"] else \
                                ("TESTING", "விலை Value Area-க்கு வெளியே, இன்னும் நிலைக்கவில்லை.")
        out["location"] = "VAH மேல்" if ltp > vp["vah"] else "VAL கீழ்" if ltp < vp["val"] else ("POC மேல் (value-க்குள்)" if ltp >= vp["poc"] else "POC கீழ் (value-க்குள்)")
        if len(bars) >= 2:
            b, p = bars[-1], bars[-2]
            ev = []
            if b.h > vp["vah"] > b.c:
                ev.append(("Volume Rejection", "VAH மேல் போய் rejection — மேலே ஏற்றுக்கொள்ளப்படவில்லை."))
            if b.l < vp["val"] < b.c:
                ev.append(("Volume Rejection", "VAL கீழ் போய் rejection — கீழே ஏற்றுக்கொள்ளப்படவில்லை."))
            if p.c > vp["vah"] and b.l <= vp["vah"] + tape.width and b.c > vp["vah"]:
                ev.append(("Breakout and Retest", "VAH breakout-க்கு பிறகு retest நடந்து மேலே நிலைத்தது."))
            if p.c < vp["val"] and b.h >= vp["val"] - tape.width and b.c < vp["val"]:
                ev.append(("Breakout and Retest", "VAL breakdown-க்கு பிறகு retest நடந்து கீழே நிலைத்தது."))
            if p.c > vp["vah"] >= b.c or p.c < vp["val"] <= b.c:
                ev.append(("Failed Breakout", "Breakout தோல்வி — விலை மீண்டும் value-க்குள் வந்தது."))
            out["events"] = [dict(k=k, ta=t) for k, t in ev]
    out["hvn"], out["lvn"] = (vp.get("hvn") or [])[:6], (vp.get("lvn") or [])[:6]
    return out


# ───────────────────────── direction / MTF ─────────────────────────
def mtf(tape):
    rows = []
    for label, sec, role in ((1, 60, "Momentum"), (3, 180, "Order Flow"), (5, 300, "Entry Confirmation"),
                             (15, 900, "Trend Confirmation"), (30, 1800, "Higher Timeframe Bias")):
        done, full, dev, end = aligned(tape, sec)
        rows.append(dict(tf=f"{label} Min", role=role, dir=bar_dir(done) if full else "Neutral",
                         complete=bool(full), developing=bar_dir(dev) if dev.c is not None else "Neutral",
                         delta=done.delta if done else None))
    return rows


def direction(tape, bars, prof, press, mt, pats, traps):
    ltp = tape.latest.ltp
    vp = prof.get("vp") or {}
    sc, why = 0, []
    m = {r["tf"]: r["dir"] for r in mt}
    for tf in ("5 Min", "15 Min", "30 Min"):
        sc += {"Bullish": 1, "Bearish": -1}.get(m.get(tf), 0)
    cvd10 = sum(a.delta for a in list(tape.minutes)[-10:])
    sc += _sg(cvd10)
    if vp:
        sc += 1 if ltp > vp["poc"] else -1 if ltp < vp["poc"] else 0
    bp = press.get("buy_pct")
    if bp is not None:
        sc += 1 if bp >= 55 else -1 if bp <= 45 else 0
    lab = "Strong Bullish" if sc >= 4 else "Bullish" if sc >= 2 else "Strong Bearish" if sc <= -4 else "Bearish" if sc <= -2 else "Sideways"
    side = 1 if sc > 0 else -1 if sc < 0 else 0
    if side and any(t["k"].startswith("Bull Trap" if side > 0 else "Bear Trap") for t in traps):   # trap AGAINST the current side
        lab = "Possible Fake Breakout"
    elif side and any(p["k"] in ("Delta Divergence", "Absorption", "Exhaustion", "Possible Trapped Buyers", "Possible Trapped Sellers")
                      and p["side"] == ("PE" if side > 0 else "CE") for p in pats):
        lab = "Possible Reversal"
    ta = {"Strong Bullish": "5/15/30 நிமிஷம், CVD, POC, வாங்கும் அழுத்தம் — எல்லாம் மேலே. Buyers வலுவாக உள்ளனர்.",
          "Bullish": "பெரும்பாலான அளவுகள் மேலே — buyers கொஞ்சம் முன்னிலை.",
          "Sideways": "Buyers, sellers சமம் — தெளிவான திசை இல்லை. Trade தவிர்க்கவும்.",
          "Bearish": "பெரும்பாலான அளவுகள் கீழே — sellers கொஞ்சம் முன்னிலை.",
          "Strong Bearish": "5/15/30 நிமிஷம், CVD, POC, விற்கும் அழுத்தம் — எல்லாம் கீழே. Sellers வலுவாக உள்ளனர்.",
          "Possible Reversal": "Trend இருக்கு, ஆனால் எதிர் பக்க அறிகுறி (absorption / divergence) வந்துள்ளது — திரும்பலாம்.",
          "Possible Fake Breakout": "Value area breakout தோல்வியடைந்தது — fake breakout சாத்தியம், chase வேண்டாம்."}[lab]
    return dict(label=lab, score=sc, ta=ta, cvd10=cvd10)


# ───────────────────────── option / readiness ─────────────────────────
def best_option(engine, tape, side, now):
    cfg, best = engine.cfg, None
    und = tape.latest.ltp
    for c in engine.catalog.values():
        if c.symbol != tape.contract.symbol or c.side != side or c.exchange != tape.contract.exchange:
            continue
        if not und or abs(c.strike / und - 1) > .05:
            continue
        q = engine.quotes.get(c.key)
        if not F.liquid(c, q, now, cfg):
            continue
        pl = F.plan(c, q, engine.samples[c.key], {}, cfg)
        k = (pl is None, c.expiry, abs(c.strike - und), q.ask - q.bid)
        if best is None or k < best[0]:
            best = (k, c, q, pl)
    return best


def readiness(engine, tape, bars, prof, press, mt, dirn, now):
    cfg = engine.cfg
    side = "CE" if dirn["score"] > 0 else "PE" if dirn["score"] < 0 else ("CE" if bars and bars[-1].c >= bars[-1].o else "PE")
    d = 1 if side == "CE" else -1
    rows = []
    add = lambda name, pts, ok, ta: rows.append(dict(name=name, pts=pts, max=10, ok=ok, ta=ta))
    bp = press.get("buy_pct")
    if bp is None:
        add("Order Flow Strength", 0, False, "Classified volume இல்லை")
    else:
        edge = (bp - 50) * d
        add("Order Flow Strength", 10 if edge >= 10 else 5 if edge >= 5 else 0, edge >= 10, f"{bp}% buy / {100 - bp}% sell")
    b = bars[-1] if bars else None
    run = F.stacks(b, d, cfg)[0] if b else []
    add("Stacked Imbalance", 10 if len(run) >= cfg.stack else 5 if len(run) == 2 else 0, len(run) >= cfg.stack, f"{len(run)} வரிசை")
    if b and b.total:
        dp = d * b.delta / b.total
        add("Delta Confirmation", 10 if dp >= .12 else 5 if dp > 0 else 0, dp >= .12, f"5m delta {b.delta:+,}")
    else:
        add("Delta Confirmation", 0, False, "5m bar இல்லை")
    cvd = dirn.get("cvd10", 0)
    add("CVD Confirmation", 10 if cvd * d > 0 else 0, cvd * d > 0, f"10m CVD {cvd:+,}")
    vp, ltp = prof.get("vp") or {}, tape.latest.ltp
    if vp:
        far = vp["vah"] if d > 0 else vp["val"]
        beyond, pocside = (ltp - far) * d > 0, (ltp - vp["poc"]) * d > 0
        add("Volume Profile Location", 10 if beyond else 5 if pocside else 0, beyond, prof.get("location", ""))
    else:
        add("Volume Profile Location", 0, False, "Profile இன்னும் இல்லை")
    if b:
        rng = max(tape.width, b.h - b.l)
        good = (b.c - b.o) * d >= tape.width and (abs((b.h if d > 0 else b.l) - b.c) <= .35 * rng)
        add("Price Action Confirmation", 10 if good else 5 if (b.c - b.o) * d > 0 else 0, good, "5m close திசையில்" if good else "5m close பலவீனம்")
    else:
        add("Price Action Confirmation", 0, False, "5m bar இல்லை")
    want = "Bullish" if d > 0 else "Bearish"
    agree = sum(1 for r in mt if r["tf"] in ("5 Min", "15 Min", "30 Min") and r["dir"] == want)
    add("Multi-Timeframe Alignment", 10 if agree == 3 else 5 if agree == 2 else 0, agree == 3, f"{agree}/3 timeframe")
    bo = best_option(engine, tape, side, now)
    add("Option Liquidity", 10 if bo else 0, bool(bo), (bo[1].contract if bo else "Liquid near-ATM option இல்லை"))
    pl = bo[3] if bo else None
    add("Risk Reward", 10 if pl else 0, bool(pl), f"R:R {pl['rr']} · risk ₹{pl['risk']:,.0f}" if pl else "Risk / premium history fit இல்லை")
    fresh = not (engine.delay(tape, now) if hasattr(engine, "delay") else not 0 <= now - tape.latest.t <= cfg.stale)
    cov = press.get("coverage") or 0
    gaps = any(a.bad for a in list(tape.minutes)[-20:])
    dq = 10 if fresh and cov >= 60 and not gaps else 5 if fresh else 0
    add("Data Quality", dq, dq == 10, ("Fresh" if fresh else "STALE") + f" · coverage {cov:.0f}%" + (" · gap" if gaps else ""))
    total = sum(r["pts"] for r in rows)
    opt = None
    if bo:
        c, q = bo[1], bo[2]
        opt = dict(contract=c.contract, strike=c.strike, expiry=c.expiry, ltp=q.ltp, bid=q.bid, ask=q.ask, lot=c.lot, plan=pl)
    return dict(side=side, score=total, rows=rows, option=opt)


# ───────────────────────── pre-alerts ─────────────────────────
def prealerts(tape, bars, prof, press, pats, now):
    out, w, ltp = [], tape.width, tape.latest.ltp
    vp = prof.get("vp") or {}
    _, _, dev, end = aligned(tape, 300)
    sym = tape.contract.symbol
    add = lambda k, side, ta: out.append(dict(key=f"{sym}|{k}|{side}|{end}", symbol=sym, k=k, side=side, ta=ta, t=end))
    bp = press.get("buy_pct")
    if vp and ltp:
        if 0 < vp["vah"] - ltp <= 2 * w and (bp or 0) >= 55:
            add("Breakout approaching", "CE", f"VAH {vp['vah']:g} அருகில், வாங்கும் அழுத்தம் {bp}% — breakout நெருங்குகிறது.")
        if 0 < ltp - vp["val"] <= 2 * w and bp is not None and bp <= 45:
            add("Breakout approaching", "PE", f"VAL {vp['val']:g} அருகில், விற்கும் அழுத்தம் {100 - bp}% — breakdown நெருங்குகிறது.")
        if dev.o is not None and (dev.o - vp["poc"]) * (ltp - vp["poc"]) < 0:
            add("POC crossing", "CE" if ltp > vp["poc"] else "PE",
                f"விலை POC {vp['poc']:g}-க்கு " + ("மேலே ஏறியது ▲" if ltp > vp["poc"] else "கீழே இறங்கியது ▼") + ".")
        if len(bars) >= 1 and bars[-1].c > vp["vah"] and 0 <= ltp - vp["vah"] <= w:
            add("Retest approaching", "CE", f"VAH breakout-க்கு பிறகு VAH {vp['vah']:g} retest நெருங்குகிறது.")
        if len(bars) >= 1 and bars[-1].c < vp["val"] and 0 <= vp["val"] - ltp <= w:
            add("Retest approaching", "PE", f"VAL breakdown-க்கு பிறகு VAL {vp['val']:g} retest நெருங்குகிறது.")
    el = max(1, (tape.current.start - end) // 60 + 1)
    vols = [b.total for b in bars]
    if len(vols) >= 4 and dev.total:
        pace = dev.total * 5 / el
        med = statistics.median(vols)
        if med and pace >= 1.5 * med and el >= 2:
            add("Volume expansion", "CE" if (dev.c or 0) >= (dev.o or 0) else "PE", f"இந்த 5 நிமிஷம் volume வேகம் {pace / med:.1f}× சாதாரணம்.")
    if press.get("momentum") == "INCREASING" and press.get("control") in ("BUYERS", "SELLERS"):
        s = "CE" if press["control"] == "BUYERS" else "PE"
        add("Buying pressure increasing" if s == "CE" else "Selling pressure increasing", s,
            ("வாங்கும்" if s == "CE" else "விற்கும்") + " அழுத்தம் கடந்த 5 நிமிஷத்தை விட அதிகரிக்கிறது.")
    if dev.c is not None:
        for d, s in ((1, "CE"), (-1, "PE")):
            if len(F.stacks(dev, d, tape.cfg)[0]) >= 2:
                add("Imbalance forming", s, "உருவாகும் candle-ல் " + ("buy" if d > 0 else "sell") + " imbalance வரிசை உருவாகிறது.")
    for p in pats:
        if p["k"] in ("Absorption", "Exhaustion", "Delta Reversal", "Possible Trapped Buyers", "Possible Trapped Sellers"):
            add("Possible reversal", p["side"], p["ta"])
            break
    return _confirm_pre(out, tape, dev, press, bars)


def _confirm_pre(out, tape, dev, press, bars):
    """v251: a pre-alert is kept only when price move AND buyers/sellers agree with its side.
    One side per symbol: CE and PE alerts never show together (the weaker side is dropped)."""
    if not out:
        return out
    bp = press.get("buy_pct")
    day_o = tape.minutes[0].o if tape.minutes and tape.minutes[0].o else (dev.o or tape.latest.ltp)
    ltp = tape.latest.ltp
    chg = (ltp / day_o - 1) * 100 if day_o else 0
    mv = (dev.c - dev.o) if dev.c is not None and dev.o is not None else 0
    delta = getattr(dev, "delta", 0) or 0
    vote = {"CE": 0, "PE": 0}
    if bp is not None:
        vote["CE"] += bp >= 55
        vote["PE"] += bp <= 45
    vote["CE"] += mv > 0
    vote["PE"] += mv < 0
    vote["CE"] += delta > 0
    vote["PE"] += delta < 0
    keep = []
    for a in out:
        v = vote[a["side"]]
        if a["k"] == "Possible reversal":
            v += 1                                     # reversal alerts go against the move by design
        if v >= 2:
            a.update(conf=v, buy_pct=bp, chg=round(chg, 2),
                     move="ஏறுது ▲" if mv > 0 else "இறங்குது ▼" if mv < 0 else "சமம்",
                     ta=a["ta"] + f" · {('ஏறுது ▲' if mv > 0 else 'இறங்குது ▼' if mv < 0 else 'சமம்')} · buyers {bp if bp is not None else '—'}% · இன்று {chg:+.2f}%")
            keep.append(a)
    if not keep:
        return []
    sc = {s: sum(a["conf"] for a in keep if a["side"] == s) for s in ("CE", "PE")}
    if sc["CE"] == sc["PE"]:
        return []                                      # mixed — no pre-alert
    win = "CE" if sc["CE"] > sc["PE"] else "PE"
    return [a for a in keep if a["side"] == win]


# ───────────────────────── paper / risk / stats ─────────────────────────
def tracking(r, now):
    if not r:
        return None
    st, rsn = r.get("status"), r.get("reason") or ""
    stage = {"CONFIRMED": "Waiting for Entry", "ACTIVE": "Entry Triggered"}.get(st)
    if st == "CLOSED":
        stage = {"SL": "Stoploss Hit", "STRUCTURE": "Setup Invalidated", "SESSION": "Early Exit"}.get(rsn) or \
                (f"Target {rsn[1:]} Hit" if rsn.startswith("T") else "Trade Closed")
    if st == "EXPIRED":
        stage = "Missed Entry" if ("skipped" in rsn or "invalidated" in rsn) else "Expired Signal"
    if st == "UNRESOLVED":
        stage = "Unresolved (feed gap)"
    hits = r.get("hits") or []
    return dict(stage=stage or st, status=st, reason=rsn, entry=r.get("entry"), ltp=r.get("ltp"),
                mark=r.get("mark") if st == "ACTIVE" else r.get("net"),
                elapsed=round(now - (r.get("entered") or r.get("created") or now)),
                targets=[dict(n=i + 1, price=p, hit=len(hits) > i, tracked=i + 1 <= (r.get("target_no") or 1))
                         for i, p in enumerate(r.get("targets") or [])],
                target_no=r.get("target_no") or 1, exit=r.get("exit"), exited=r.get("exited"), entered=r.get("entered"))


def risk_box(engine, rows_today, live, now):
    cfg = engine.cfg
    p = F.perf(rows_today)
    closed = p["net"]
    run = (live or {}).get("mark") if (live or {}).get("status") == "ACTIVE" else None
    need = round(((live or {}).get("ceiling") or 0) * ((live or {}).get("lot") or 0) + cfg.costs, 2) if live else None
    used = max(0, -(closed + (run or 0)))
    return dict(capital=cfg.capital, capital_required=need, planned_risk=(live or {}).get("risk") or cfg.risk,
                max_daily_loss=cfg.daily_loss, remaining=round(max(0, cfg.daily_loss - used), 2),
                active=bool(live), running=run, closed_pnl=closed, trades=p["closed"], wins=p["wins"], losses=p["losses"],
                win_rate=p["win_rate"], drawdown=p["drawdown"], entries=p["entries"],
                entries_left=max(0, cfg.daily_entries - p["entries"]), paused=engine.restricted(now))


def strategy_stats(rows, period, today):
    import datetime as dt
    if period != "all":
        days = {"today": 0, "7": 6, "30": 29}.get(period, 0)
        lo = (dt.date.fromisoformat(today) - dt.timedelta(days=days)).isoformat()
        rows = [r for r in rows if r.get("day", "") >= lo]
    by = defaultdict(list)
    for r in rows:
        by[r.get("setup") or "–"].append(r)
    out = []
    for name, rs in by.items():
        done = sorted([r for r in rs if r.get("status") == "CLOSED"], key=lambda r: r.get("exited") or 0)
        vals = [r.get("net") or 0 for r in done]
        win, loss = [v for v in vals if v > 0], [v for v in vals if v < 0]
        streak = best = 0
        curve = hi = dd = 0
        for v in vals:
            streak = streak + 1 if v < 0 else 0
            best = max(best, streak)
            curve += v; hi = max(hi, curve); dd = max(dd, hi - curve)
        inst, hours = defaultdict(float), defaultdict(float)
        for r in done:
            inst[r.get("symbol")] += r.get("net") or 0
            hours[F.clock(r.get("created") or 0).strftime("%H:00")] += r.get("net") or 0
        n = len(done)
        flag = "Sample குறைவு (10 trade-க்கு கீழ்) — promote இல்லை" if n < 10 else \
               ("Review — நஷ்டம் / PF < 1" if (sum(vals) < 0 or (loss and sum(win) / -sum(loss) < 1)) else "OK")
        out.append(dict(setup=name, signals=len(rs), entries=sum(bool(r.get("entered")) for r in rs), wins=len(win),
                        losses=len(loss), win_rate=round(100 * len(win) / n, 1) if n else None,
                        avg_rr=round(statistics.mean(r.get("rr") or 0 for r in done), 2) if done else None,
                        net=round(sum(vals), 2), pf=round(sum(win) / -sum(loss), 2) if loss else None,
                        max_dd=round(dd, 2), max_consec_losses=best,
                        best_instruments=[k for k, v in sorted(inst.items(), key=lambda x: -x[1]) if v > 0][:3],
                        best_hour=max(hours.items(), key=lambda x: x[1])[0] if hours and max(hours.values()) > 0 else None,
                        flag=flag))
    return sorted(out, key=lambda x: -x["signals"])


# ───────────────────────── why / decision ─────────────────────────
def why_call(r):
    t = r.get("tests") or {}
    rows = [("Volume Expansion", t.get("price")), ("Order Flow", t.get("stack")), ("Delta", t.get("delta")),
            ("CVD", (r.get("cvd") or 0) * (1 if r.get("side") == "CE" else -1) > 0), ("Breakout", t.get("profile")),
            ("Trend Alignment", t.get("alignment")), ("Option Liquidity", True), ("Risk Management", (r.get("risk") or 0) <= 2500)]
    side = "வாங்கும்" if r.get("side") == "CE" else "விற்கும்"
    ta = (f"{r.get('symbol')} futures-ல் {r.get('setup')} ({r.get('level')}) நடந்தது. {side} அழுத்தம் footprint-ல் "
          f"வரிசையாக உள்ளது, delta அதே திசையில். அதனால் {r.get('contract')} — ask ₹{r.get('trigger')} தொட்டால் மட்டும் paper entry. "
          f"Score {r.get('score')}/100 = rule agreement, win % இல்லை.")
    return dict(rows=[dict(k=k, ok=bool(v)) for k, v in rows], ta=ta)


def why_no(engine, tape, ev, rd, press, now, dirn):
    cfg, out, need = engine.cfg, [], []
    if tape is None:
        return dict(reasons=["தேவையான data இன்னும் கிடைக்கவில்லை."], need=["Angel feed-ல் futures tick வர வேண்டும்."])
    _dl = engine.delay(tape, now) if hasattr(engine, "delay") else ("" if 0 <= now - tape.latest.t <= cfg.stale else "late")
    if _dl:
        out.append("Angel One data தாமதம் (" + _dl + ") — signal நிறுத்தம்.")
    sess = F.market(now, tape.contract.exchange, cfg)
    if sess != "OPEN":
        out.append("Entry நேரம் இல்லை (" + ("market மூடியுள்ளது" if sess == "CLOSED" else "session கடைசி நிமிஷங்கள்") + ").")
    blk = engine.restricted(now)
    if blk:
        out.append({"One setup already in progress": "ஏற்கனவே ஒரு setup நடக்கிறது (ஒரே நேரத்தில் 1 மட்டும்).",
                    "Daily trade cap": "இன்றைய entry limit முடிந்தது.", "Daily loss limit": "Risk limit exceed ஆகியுள்ளது — இன்றைய loss limit.",
                    "Stoploss cooldown": "SL-க்கு பிறகு 15 நிமிஷ ஓய்வு.", "Unresolved fill today. Entries suspended": "Feed gap — entries நிறுத்தம்."}.get(blk, blk))
    st, rsn = ev.get("status"), ev.get("reason") or ""
    if st == "WARMING":
        out.append("தேவையான data இன்னும் கிடைக்கவில்லை (" + {"Waiting for 20+ complete minutes": "20+ நிமிஷம் வேண்டும்",
                    "Insufficient classified volume or prints": "Volume போதுமானதாக இல்லை",
                    "Gap or partial candle in confirmation window": "data gap", "Collecting a clean profile after a gap": "gap-க்கு பிறகு profile சேர்க்கிறது",
                    "Delayed close or gap": "candle close தாமதம்"}.get(rsn, rsn) + ").")
    if st == "WATCH":
        for k in [x.strip() for x in rsn.split(",")]:
            if k in TEST_TA:
                out.append(TEST_TA[k]); need.append(TEST_SHORT[k])
        if "Needs fresh near-ATM depth" in rsn:
            out.append("Option liquidity குறைவு / premium history போதவில்லை / risk limit-க்குள் இல்லை.")
        if "Underlying moved away" in rsn:
            out.append("Futures confirmation level-ஐ விட்டு விலகிவிட்டது — Premium அதிகமாக இருக்கலாம்.")
    if press.get("control") == "BALANCED":
        out.append("Buying மற்றும் Selling pressure சமமாக உள்ளது.")
    if dirn.get("label") == "Sideways":
        out.append("Market sideways நிலையில் உள்ளது.")
    for r in rd.get("rows", []):
        if r["name"] == "Option Liquidity" and not r["ok"]:
            out.append("Option liquidity குறைவாக உள்ளது.")
        if r["name"] == "Risk Reward" and not r["ok"] and rd.get("option"):
            out.append("Risk / R:R fit இல்லை (premium அதிகம் அல்லது SL தூரம்).")
    if not need:
        need = [r["name"] for r in rd.get("rows", []) if not r["ok"]][:4]
    seen, uniq = set(), []
    for x in out:
        if x not in seen:
            seen.add(x); uniq.append(x)
    return dict(reasons=uniq or ["இப்போது சரியான வாய்ப்பு இல்லை."], need=need)


def decision(engine, live, history, tops, pre, stale_all, market_on, now):
    if live and live.get("status") in ("ACTIVE", "CONFIRMED") and not live.get("stale"):
        k = live["status"]
        return dict(status=k, ta=TA[k], side=live.get("side"), symbol=live.get("symbol"))
    for r in history[:3]:
        t = r.get("exited") or r.get("ended") or r.get("created") or 0
        if now - t <= 900 and r.get("status") in ("CLOSED", "EXPIRED"):
            rsn = r.get("reason") or ""
            k = "SL HIT" if rsn == "SL" else "TARGET HIT" if rsn.startswith("T") else "EXIT" if r["status"] == "CLOSED" else "MISSED"
            return dict(status=k, ta=TA[k], side=r.get("side"), symbol=r.get("symbol"))
    if not market_on:
        return dict(status="CLOSED", ta=TA["CLOSED"])
    if stale_all:
        return dict(status="STALE DATA", ta=TA["STALE DATA"])
    if tops and tops[0]["score"] >= 70:
        k = tops[0]["side"] + " SETUP"
        return dict(status=k, ta=TA[k], side=tops[0]["side"], symbol=tops[0]["symbol"])
    if tops or pre:
        return dict(status="WATCHING", ta=TA["WATCHING"], symbol=(tops[0]["symbol"] if tops else pre[0]["symbol"]))
    return dict(status="NO TRADE", ta=TA["NO TRADE"])


# ───────────────────────── main ─────────────────────────
def build(engine, now, focus="", period="today"):
    """Called inside engine.lock (from Engine.state)."""
    cfg = engine.cfg
    per = {}
    for sym, tape in engine.tapes.items():
        try:
            bars = five_bars(tape)
            prev5 = bars[-2:-1]
            press = pressure(bars[-1:], prev5) if bars else pressure([tape.current])
            prof = profile_info(tape, tape.latest.ltp, bars)
            pats, traps = patterns(tape, cfg, bars, prof.get("vp"))
            mt = mtf(tape)
            dirn = direction(tape, bars, prof, press, mt, pats, traps)
            rd = readiness(engine, tape, bars, prof, press, mt, dirn, now)
            fresh = not (engine.delay(tape, now) if hasattr(engine, "delay") else not 0 <= now - tape.latest.t <= cfg.stale)
            pre = prealerts(tape, bars, prof, press, pats, now) if fresh else []
            k5 = tape.current.start // 300
            k1 = tape.current.start // 60
            if tape.__dict__.get("_adv_k") != k1:          # v253: advance buy / sell level, once a minute
                tape._adv_k = k1
                try:
                    from krt import footdex_picks as FX
                    tape._adv = FX.advance(tape, now)
                except Exception:
                    tape._adv = None
            if tape.__dict__.get("_inst_k") != k5:          # v251: institution marks, once per 5-min close
                tape._inst_k = k5
                try:
                    from krt import footdex_picks as FX
                    tape._inst = FX.institutional(tape)
                except Exception:
                    tape._inst = []
            per[sym] = dict(tape=tape, bars=bars, press=press, prof=prof, pats=pats, traps=traps, mtf=mt, dir=dirn,
                            rd=rd, fresh=fresh, pre=pre)
        except Exception as exc:                       # one bad tape never blanks the screen
            per[sym] = dict(tape=tape, error=type(exc).__name__, fresh=False, pre=[], rd=dict(score=0, rows=[], side="CE"))
    live = engine.live
    tops = []
    for sym, x in per.items():
        if not x.get("fresh") or x.get("error"):
            continue
        ev = x["tape"].evaluation or {}
        if ev.get("status") == "SIGNAL" or (live and live.get("symbol") == sym):
            continue
        rd = x["rd"]
        if rd["score"] >= 50:
            tops.append(dict(symbol=sym, side=rd["side"], score=rd["score"], ltp=x["tape"].latest.ltp,
                             pending=[r["name"] for r in rd["rows"] if not r["ok"]][:4], tf="5 Min",
                             age=round(now - x["tape"].latest.t, 1), option=(rd.get("option") or {}).get("contract")))
    tops.sort(key=lambda r: -r["score"])
    tops = tops[:3]
    pre_all = sorted([p for x in per.values() for p in x.get("pre", [])], key=lambda p: -p["t"])[:12]
    if not focus or focus not in per:
        focus = (live or {}).get("symbol") or (tops[0]["symbol"] if tops else (pre_all[0]["symbol"] if pre_all else next(iter(per), "")))
    on = [s for s, x in per.items() if F.market(now, x["tape"].contract.exchange, cfg) != "CLOSED"]
    stale_all = bool(on) and not any(per[s].get("fresh") for s in on)
    lat = [now - x["tape"].latest.t for x in per.values() if x.get("fresh")]
    covs = [x["press"].get("coverage") for x in per.values() if x.get("press") and x["press"].get("coverage") is not None]
    scanner = dict(monitored=len(getattr(engine, "monitored", []) or per), scanning=sum(1 for x in per.values() if x.get("fresh")),
                   tapes=len(per), feed=engine.error or engine.info, last=max((x["tape"].latest.t for x in per.values()), default=None),
                   next_candle=int(300 - now % 300), missing=engine.missing, latency=_fin(max(lat), 1) if lat else None,
                   latency_avg=_fin(statistics.mean(lat), 1) if lat else None,
                   quality=("GOOD" if covs and min(covs) >= 60 else "PARTIAL" if covs else "NO DATA") + " · ESTIMATED flow",
                   coverage=_fin(statistics.mean(covs), 1) if covs else None,
                   list=[dict(symbol=s, fresh=x.get("fresh"), ltp=x["tape"].latest.ltp, status=(x["tape"].evaluation or {}).get("status"),
                              score=(x.get("rd") or {}).get("score"), side=(x.get("rd") or {}).get("side"),
                              dir=(x.get("dir") or {}).get("label")) for s, x in per.items()])
    dec = decision(engine, live if not (live or {}).get("stale") else None, engine.history, tops, pre_all, stale_all, bool(on), now)
    f = per.get(focus)
    detail = None
    if f and not f.get("error"):
        tape = f["tape"]
        detail = dict(symbol=focus, contract=tape.contract.contract, ltp=tape.latest.ltp, fresh=f["fresh"],
                      press=f["press"], profile=f["prof"], patterns=f["pats"], traps=f["traps"], mtf=f["mtf"],
                      direction=f["dir"], readiness=f["rd"],
                      why_no=why_no(engine, tape, tape.evaluation or {}, f["rd"], f["press"], now, f["dir"]),
                      delta_bars=[dict(t=b.start, delta=b.delta, vol=b.total) for b in f["bars"]])
    elif not per:
        detail = dict(symbol="", why_no=why_no(engine, None, {}, {}, {}, now, {}))
    today_rows = [r for r in engine.history if r.get("day") == engine.today]
    try:
        from krt import footdex_picks as FX
        auto = FX.picks(engine, per, now)
    except Exception as exc:
        auto = dict(ce=[], pe=[], sectors=[], error=type(exc).__name__)
    try:
        auto["auto"] = FX.auto_call(engine, auto, now)              # v265 🤖 one auto-selected paper call, tracked live
    except Exception as exc:
        auto["auto"] = dict(error=f"{type(exc).__name__}: {str(exc)[:80]}")
    return dict(scanner=scanner, decision=dec, focus=focus, detail=detail, top3=tops, prealerts=pre_all, picks=auto,
                call=dict(why=why_call(live)) if live and live.get("status") in ("CONFIRMED", "ACTIVE") else None,
                tracking=tracking(live or (engine.history[0] if engine.history else None), now),
                risk=risk_box(engine, today_rows, live, now),
                strategies=strategy_stats(engine.log.rows() if period != "today" else today_rows, period, engine.today),
                period=period, events=[dict(id=r["id"], status=r.get("status"), reason=r.get("reason"), hits=len(r.get("hits") or []),
                                            entered=bool(r.get("entered")), label=r.get("label"), contract=r.get("contract"),
                                            symbol=r.get("symbol"), side=r.get("side"), net=r.get("net"), strong=bool(r.get("strong")), strategy=r.get("strategy"),
                                            break_state=r.get("break_state"), break_t=(r.get("break_hist") or [[None]])[-1][0], trail_n=r.get("trail_n") or 0,
                                            t=r.get("exited") or r.get("ended") or r.get("entered") or r.get("created"))
                                       for r in today_rows[:20]])
