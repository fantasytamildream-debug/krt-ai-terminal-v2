"""FOOTDEX Pro (v246) — volume-profile strategies, 25 order-flow detections, STRONG BUY / SELL rules, break-level
tracking, multi-timeframe numeric footprint, session levels and the 100-point rule-agreement score.

Data honesty
- Angel One snap quote gives LTP, best-5 depth, cumulative volume and last trade size per tick — not exchange trade-by-trade
  aggressor data. Every bid × ask number here is ESTIMATED (quote rule / tick rule, see footdex.py). Nothing is verified.
- Iceberg, institutional activity and stop hunting are INFERRED patterns only.
- STRONG needs the thresholds below; `strong_requires_verified` is False because Angel cannot give verified flow — the card
  says "ESTIMATED" next to every STRONG label. Set it True to forbid STRONG on estimated data.
- All thresholds are starting test parameters, not proven settings. Override with env FOOTDEX_RULES='{"strong_delta_pct":25}'.

Signals from strategies A/B/C go through Engine.consider() — the same option choice, risk limits, lot sizing and paper engine
as FOOTDEX Core. Confirmed signals are stored in the ledger and never recomputed (no repaint).
"""
from __future__ import annotations

import json
import math
import os
import statistics
import threading
import time
from collections import Counter, defaultdict

from krt import footdex as F

CFG = {
    # STRONG BUY / STRONG SELL (reverse for BUY)
    "strong_stack": 3, "strong_ratio": 3.0, "strong_delta_pct": 20.0, "strong_coverage": 90.0,
    "strong_close_zone": .35, "strong_requires_verified": False,
    # detections
    "imb_ratio": 3.0, "imb_min": 10, "absorb_share": .30, "exhaust_share": .03, "delta_rev_pct": 15.0,
    "aggr_pct": 25.0, "vol_x": 2.0, "climax_x": 3.0, "climax_range_x": 2.0, "iceberg_x": 4.0, "iceberg_hits": 3,
    "inst_tick_x": 10.0, "cvd_bars": 3,
    # strategies
    "poc_touch_bins": 1, "rej_expire_bars": 3, "retest_expire_bars": 6,
    # score weights (total 100)
    "w": {"Footprint imbalance": 20, "Delta and CVD": 15, "Volume profile": 15, "Price action": 15,
          "Options OI": 10, "Multi-timeframe trend": 10, "Volume confirmation": 10, "Liquidity and spread": 5},
}
try:
    CFG.update(json.loads(os.getenv("FOOTDEX_RULES", "{}") or "{}"))
except Exception:
    pass

GRADE = [(90, "Exceptional setup"), (80, "Strong setup"), (70, "Confirmed setup"), (60, "Watchlist"), (0, "No trade")]
TF = {"1": 60, "3": 180, "5": 300, "15": 900, "30": 1800, "60": 3600, "D": 86400}


def bucket(start, sec, exch="NFO"):
    """v253: candle start aligned like Angel's: NSE/BSE sessions from 09:15 IST, MCX from 09:00, daily at IST midnight."""
    if sec <= 900:
        return start // sec * sec
    ist = start + 19800
    origin = 0 if sec >= 86400 else (32400 if exch == "MCX" else 33300)
    return start - ((ist - origin) % sec)


def grade(score):
    return next(g for lo, g in GRADE if score >= lo)


def _bars(tape, sec, n=120):
    groups = defaultdict(list)
    ex = getattr(tape.contract, "exchange", "NFO")
    for a in list(tape.minutes) + ([tape.current] if tape.current.c is not None else []):   # v249: + the forming minute
        groups[bucket(a.start, sec, ex)].append(a)
    out = []
    for t in sorted(groups)[-n:]:
        b = F.merge(groups[t])
        if b.c is not None:
            full = t + sec <= tape.current.start and (sec >= 3600 or len(groups[t]) == sec // 60)
            out.append((t, b, full))
    return out


def five(tape, n=40):
    return [b for t, b, full in _bars(tape, 300, n + 1) if full and not b.bad][-n:]


def diag(bar, d, ratio, vmin):
    """Diagonal imbalance levels: buy ask[k] vs sell bid[k-1] (d=+1) / sell bid[k] vs buy ask[k+1] (d=-1)."""
    out = []
    for k in sorted(bar.levels):
        a = bar.levels[k][1 if d > 0 else 0]
        b = bar.levels.get(k - d, (0, 0, 0))[0 if d > 0 else 1]
        if a >= vmin and b > 0 and a >= ratio * b:
            out.append((k, a / b))
    return out


def run_len(keys):
    best = cur = 0
    prev = None
    for k in keys:
        cur = cur + 1 if prev is not None and k == prev + 1 else 1
        best, prev = max(best, cur), k
    return best


def poc_of(bar, w):
    if not bar.levels:
        return None
    k = max(bar.levels, key=lambda k: sum(bar.levels[k]))
    return F.price(k * w)


# ───────────────────────── numeric footprint (any timeframe) ─────────────────────────
def footprint(engine, tape, tf="5", n=40):
    sec = TF.get(str(tf), 300)
    rows = _bars(tape, sec, n)
    w = tape.width
    cvd = 0
    out = []
    for t, b, full in rows:
        cvd += b.delta
        di_b, di_s = diag(b, 1, CFG["imb_ratio"], CFG["imb_min"]), diag(b, -1, CFG["imb_ratio"], CFG["imb_min"])
        buy = sum(v[1] for v in b.levels.values())
        sell = sum(v[0] for v in b.levels.values())
        out.append(dict(t=t, o=b.o, h=b.h, l=b.l, c=b.c, complete=full, gap=b.bad, total=b.total, buy=buy, sell=sell,
                        delta=b.delta, delta_pct=round(100 * b.delta / b.total, 1) if b.total else None, cvd=cvd,
                        max_imb=round(max([r for _, r in di_b + di_s] or [0]), 2), poc=poc_of(b, w),
                        buy_imb=[F.price(k * w) for k, _ in di_b], sell_imb=[F.price(k * w) for k, _ in di_s],
                        cells=[[F.price(k * w), v[0], v[1], v[2]] for k, v in sorted(b.levels.items(), reverse=True)]))
    vp = {}
    hist = Counter()
    for _, b, _ in rows:
        for k, v in b.levels.items():
            hist[k] += sum(v)
    vp = F.profile(hist, w) or {}
    arrows = []
    for r in engine.history:
        if r.get("symbol") == tape.contract.symbol and r.get("bar_t") is not None:
            arrows.append(dict(t=bucket(r["bar_t"], sec, getattr(tape.contract, "exchange", "NFO")), side=r.get("side"), label=("BUY" if r.get("side") == "CE" else "SELL"),
                               strong=bool(r.get("strong")), id=r.get("id"), level=r.get("break_level"), state=r.get("break_state")))
    return dict(symbol=tape.contract.symbol, contract=tape.contract.contract, tf=str(tf), width=w, candles=out,
                profile=[[F.price(k * w), v] for k, v in sorted(hist.items())], vp=vp, arrows=arrows,
                note="ESTIMATED bid × ask from Angel snap quotes (quote / tick rule) — not exchange trade-by-trade data.")


# ───────────────────────── session levels ─────────────────────────
def levels(tape):
    w = tape.width
    m = [a for a in list(tape.minutes) + [tape.current] if a.c is not None]
    prev = tape.previous or {}
    out = dict(prev=dict(poc=prev.get("poc"), vah=prev.get("vah"), val=prev.get("val"), high=prev.get("high"), low=prev.get("low"),
                         day=prev.get("day"), source=prev.get("source") or ("live ticks" if prev else None)) if prev.get("poc") else None)
    dev = F.profile(tape.session, w) or {}
    out["developing_poc"] = dev.get("poc")
    out["session_vah"], out["session_val"] = dev.get("vah"), dev.get("val")
    hv = F.profile(F.histogram(m[-60:]), w) or {}
    out.update(poc=hv.get("poc"), vah=hv.get("vah"), val=hv.get("val"), hvn=(hv.get("hvn") or [])[:6], lvn=(hv.get("lvn") or [])[:6])
    pv = sum(((a.h + a.l + a.c) / 3) * a.total for a in m)
    vol = sum(a.total for a in m)
    out["vwap"] = F.price(pv / vol) if vol else None
    if m:
        hi = max(range(len(m)), key=lambda i: m[i].h)
        lo = min(range(len(m)), key=lambda i: m[i].l)
        for name, i in (("avwap_high", hi), ("avwap_low", lo)):
            seg = m[i:]
            v = sum(a.total for a in seg)
            out[name] = F.price(sum(((a.h + a.l + a.c) / 3) * a.total for a in seg) / v) if v else None
        start = m[0].start
        orb = [a for a in m if a.start < start + 900]
        out["or_high"], out["or_low"] = max(a.h for a in orb), min(a.l for a in orb)
        out["day_high"], out["day_low"] = max(a.h for a in m), min(a.l for a in m)
    bars = five(tape, 40)
    piv_h, piv_l = [], []
    for i in range(2, len(bars) - 2):
        if bars[i].h >= max(bars[j].h for j in range(i - 2, i + 3)):
            piv_h.append(bars[i].h)
        if bars[i].l <= min(bars[j].l for j in range(i - 2, i + 3)):
            piv_l.append(bars[i].l)
    zones = []
    for kind, piv in (("Equal highs / sell-side liquidity above", piv_h), ("Equal lows / buy-side liquidity below", piv_l)):
        piv = sorted(piv)
        for i in range(len(piv) - 1):
            if abs(piv[i + 1] - piv[i]) <= w:
                zones.append(dict(kind=kind, price=F.price((piv[i] + piv[i + 1]) / 2)))
    for x in out["hvn"]:
        zones.append(dict(kind="HVN (acceptance zone)", price=x))
    out["swing_highs"], out["swing_lows"], out["liquidity"] = piv_h[-4:], piv_l[-4:], zones[:10]
    return out


# ───────────────────────── 25 detections ─────────────────────────
def detections(tape, bars, vp, now=None):
    """All 25 modules, each with its rule. on=True only when the rule passed on the last COMPLETED 5-min bar."""
    C, w = CFG, tape.width
    res = []
    add = lambda n, k, on, side, rule, ta, inferred=False: res.append(dict(n=n, k=k, on=bool(on), side=side if on else "", rule=rule, ta=ta if on else "", estimated=True, inferred=inferred))
    if len(bars) < 2:
        return [dict(n=i + 1, k=k, on=False, side="", rule="needs 2 completed 5-min bars", ta="", estimated=True, inferred=False) for i, k in enumerate(NAMES)]
    b, p = bars[-1], bars[-2]
    rng = max(w, b.h - b.l)
    pos = (b.c - b.l) / rng
    tot = b.total or 1
    db, ds = diag(b, 1, C["imb_ratio"], C["imb_min"]), diag(b, -1, C["imb_ratio"], C["imb_min"])
    rb, rs = run_len([k for k, _ in db]), run_len([k for k, _ in ds])
    keys = sorted(b.levels)
    top, bot = keys[-2:], keys[:2]
    buy_all = sum(v[1] for v in b.levels.values()) or 1
    sell_all = sum(v[0] for v in b.levels.values()) or 1
    buy_top = sum(b.levels[k][1] for k in top)
    sell_bot = sum(b.levels[k][0] for k in bot)
    vols = [x.total for x in bars[:-1]]
    med = statistics.median(vols) if len(vols) >= 4 else 0
    rngs = [x.h - x.l for x in bars[:-1]]
    medr = statistics.median(rngs) if len(rngs) >= 4 else 0
    add(1, "Stacked buying imbalance", rb >= C["strong_stack"], "CE", f"≥{C['strong_stack']} consecutive diagonal buy levels, ask ≥ {C['imb_ratio']}× bid below, ask ≥ {C['imb_min']}", f"{rb} வரிசை தொடர் வாங்கும் imbalance.")
    add(2, "Stacked selling imbalance", rs >= C["strong_stack"], "PE", f"≥{C['strong_stack']} consecutive diagonal sell levels, bid ≥ {C['imb_ratio']}× ask above", f"{rs} வரிசை தொடர் விற்கும் imbalance.")
    add(3, "Buyer absorption", sell_bot >= C["absorb_share"] * sell_all and pos > .55, "CE", f"bottom-2 sell vol ≥ {int(C['absorb_share']*100)}% of bar sell vol AND close in top 45%", "கீழே விற்பனையை buyers உள்வாங்கினர் — விலை கீழே போகவில்லை.")
    add(4, "Seller absorption", buy_top >= C["absorb_share"] * buy_all and pos < .45, "PE", f"top-2 buy vol ≥ {int(C['absorb_share']*100)}% of bar buy vol AND close in bottom 45%", "மேலே வாங்குதலை sellers உள்வாங்கினர் — விலை மேலே போகவில்லை.")
    ex_h = sum(b.levels[keys[-1]]) if keys else 0
    ex_l = sum(b.levels[keys[0]]) if keys else 0
    add(5, "Buying exhaustion", b.c > b.o and b.h > p.h and ex_h <= C["exhaust_share"] * tot, "PE", f"up bar, new high, volume at the high ≤ {C['exhaust_share']*100:.0f}% of bar", "உச்சியில் volume மிகக் குறைவு — buyers சோர்வு.")
    add(6, "Selling exhaustion", b.c < b.o and b.l < p.l and ex_l <= C["exhaust_share"] * tot, "CE", f"down bar, new low, volume at the low ≤ {C['exhaust_share']*100:.0f}% of bar", "அடியில் volume மிகக் குறைவு — sellers சோர்வு.")
    add(7, "Trapped buyers", b.h > p.h and b.delta > 0 and b.c < b.o and pos < .35, "PE", "new high with +delta but red close in bottom 35%", "மேலே வாங்கியவர்கள் சிக்கியிருக்கலாம்.")
    add(8, "Trapped sellers", b.l < p.l and b.delta < 0 and b.c > b.o and pos > .65, "CE", "new low with −delta but green close in top 35%", "கீழே விற்றவர்கள் சிக்கியிருக்கலாம்.")
    dd_bear = b.h > p.h and b.delta < p.delta and p.delta > 0
    dd_bull = b.l < p.l and b.delta > p.delta and p.delta < 0
    add(9, "Delta divergence", dd_bear or dd_bull, "PE" if dd_bear else "CE", "price higher high but delta lower (or lower low with delta higher)", "விலையும் delta-வும் எதிர் திசை.")
    nb = C["cvd_bars"]
    cv_div, cvs = False, ""
    if len(bars) >= nb + 1:
        seg = bars[-(nb + 1):]
        cum, c0 = [], 0
        for x in seg:
            c0 += x.delta
            cum.append(c0)
        if seg[-1].h > max(x.h for x in seg[:-1]) and cum[-1] < max(cum[:-1]):
            cv_div, cvs = True, "PE"
        elif seg[-1].l < min(x.l for x in seg[:-1]) and cum[-1] > min(cum[:-1]):
            cv_div, cvs = True, "CE"
    add(10, "CVD divergence", cv_div, cvs, f"{nb}-bar price extreme not confirmed by CVD extreme", "CVD விலையை உறுதிப்படுத்தவில்லை.")
    sw_h, sw_l = b.h > p.h and b.c < p.h, b.l < p.l and b.c > p.l
    add(11, "Liquidity sweep", sw_h or sw_l, "PE" if sw_h else "CE", "bar trades beyond prior bar extreme, closes back inside it", "முந்தைய உச்சம் / தாழ்வை தாண்டி திரும்பியது.")
    add(12, "Stop-loss hunting pattern", (sw_h and b.total >= 1.5 * (med or tot)) or (sw_l and b.total >= 1.5 * (med or tot)), "PE" if sw_h else "CE",
        "sweep + bar volume ≥ 1.5× median (INFERRED)", "Stop hunt சாத்தியம் (உறுதி இல்லை).", True)
    fa_h = b.h > p.h and ex_h <= C["exhaust_share"] * tot and b.c < b.h - 2 * w
    fa_l = b.l < p.l and ex_l <= C["exhaust_share"] * tot and b.c > b.l + 2 * w
    add(13, "Failed auction", fa_h or fa_l, "PE" if fa_h else "CE", "new extreme with almost no volume there and close ≥ 2 bins away", "புதிய உச்சத்தில் பங்கேற்பு இல்லை — auction தோல்வி.")
    uh = bool(keys) and b.levels[keys[-1]][0] > 0 and b.levels[keys[-1]][1] > 0
    ul = bool(keys) and b.levels[keys[0]][0] > 0 and b.levels[keys[0]][1] > 0
    add(14, "Unfinished auction", uh or ul, "CE" if uh else "PE", "both bid and ask volume at the bar extreme (auction may revisit)", "Extreme-ல் இரு பக்க volume — விலை மீண்டும் வரலாம்.")
    pocs = [poc_of(x, w) for x in bars[-4:]]
    mig = len(pocs) >= 3 and all(pocs[i] is not None for i in range(len(pocs))) and (all(pocs[i + 1] > pocs[i] for i in range(len(pocs) - 1)) or all(pocs[i + 1] < pocs[i] for i in range(len(pocs) - 1)))
    add(15, "POC migration", mig, ("CE" if pocs[-1] > pocs[0] else "PE") if mig else "", "candle POC rising (or falling) 3 bars in a row", "Candle POC ஒரே திசையில் நகர்கிறது.")
    add(16, "Volume expansion", med and b.total >= C["vol_x"] * med, "CE" if b.c >= b.o else "PE", f"bar volume ≥ {C['vol_x']}× median of last bars", "Volume சாதாரணத்தை விட அதிகம்.")
    add(17, "Aggressive buyer dominance", b.delta >= C["aggr_pct"] / 100 * tot, "CE", f"delta ≥ +{C['aggr_pct']:.0f}% of bar volume", "Ask-ல் வேகமாக வாங்குகிறார்கள்.")
    add(18, "Aggressive seller dominance", b.delta <= -C["aggr_pct"] / 100 * tot, "PE", f"delta ≤ −{C['aggr_pct']:.0f}% of bar volume", "Bid-ல் வேகமாக விற்கிறார்கள்.")
    fb_up = vp and p.c > vp.get("vah", 1e18) >= b.c
    fb_dn = vp and p.c < vp.get("val", -1) <= b.c
    add(19, "False breakout detection", fb_up or fb_dn, "PE" if fb_up else "CE", "previous bar closed beyond VAH/VAL, this bar closed back inside value", "Breakout தோல்வி — fake breakout.")
    mc = len(bars) >= 3 and all(x.c > x.o for x in bars[-3:]) and bars[-1].delta > bars[-2].delta > 0
    mcs = len(bars) >= 3 and all(x.c < x.o for x in bars[-3:]) and bars[-1].delta < bars[-2].delta < 0
    add(20, "Momentum continuation", mc or mcs, "CE" if mc else "PE", "3 same-colour bars with growing delta", "வேகம் தொடர்கிறது.")
    ice = False
    lv_avg = statistics.mean([sum(v) for v in b.levels.values()]) if b.levels else 0
    hits = sum(1 for x in bars[-4:] for k, v in x.levels.items() if lv_avg and sum(v) >= C["iceberg_x"] * lv_avg)
    ice = hits >= C["iceberg_hits"] and (b.h - b.l) <= 4 * w
    add(21, "Possible iceberg activity", ice, "", f"≥{C['iceberg_hits']} levels with ≥{C['iceberg_x']}× average volume while range ≤ 4 bins (INFERRED)", "ஒரே விலையில் மறைந்த பெரிய order இருக்கலாம் (உறுதி இல்லை).", True)
    rev = b.total and p.total and (b.delta > 0) != (p.delta > 0) and abs(b.delta) >= C["delta_rev_pct"] / 100 * b.total and abs(p.delta) >= C["delta_rev_pct"] / 100 * p.total
    add(22, "Delta reversal", rev, "CE" if b.delta > 0 else "PE", f"delta sign flips, both bars |delta| ≥ {C['delta_rev_pct']:.0f}%", "Delta திசை மாறியது.")
    clim = med and medr and b.total >= C["climax_x"] * med and (b.h - b.l) >= C["climax_range_x"] * medr
    add(23, "Volume climax", clim, "PE" if b.c > b.o else "CE", f"volume ≥ {C['climax_x']}× and range ≥ {C['climax_range_x']}× median", "Climax volume — move முடியும் நிலை இருக்கலாம்.")
    big = getattr(tape, "big_ticks", 0)
    add(24, "Institutional activity indicators", big >= 3, "", f"≥3 ticks this bar with volume jump ≥ {C['inst_tick_x']}× median tick (INFERRED)", "பெரிய ஒரே-tick volume — பெரிய player இருக்கலாம் (உறுதி இல்லை).", True)
    from krt import footdex_insight as FI
    mt = {r["tf"]: r["dir"] for r in FI.mtf(tape)}
    up_ = sum(1 for k in ("5 Min", "15 Min", "30 Min") if mt.get(k) == "Bullish")
    dn_ = sum(1 for k in ("5 Min", "15 Min", "30 Min") if mt.get(k) == "Bearish")
    add(25, "Multi-timeframe confirmation", up_ == 3 or dn_ == 3, "CE" if up_ == 3 else "PE", "5 / 15 / 30 min completed candles all same direction", "எல்லா timeframe-ம் ஒரே திசை.")
    return res


NAMES = ["Stacked buying imbalance", "Stacked selling imbalance", "Buyer absorption", "Seller absorption", "Buying exhaustion",
         "Selling exhaustion", "Trapped buyers", "Trapped sellers", "Delta divergence", "CVD divergence", "Liquidity sweep",
         "Stop-loss hunting pattern", "Failed auction", "Unfinished auction", "POC migration", "Volume expansion",
         "Aggressive buyer dominance", "Aggressive seller dominance", "False breakout detection", "Momentum continuation",
         "Possible iceberg activity", "Delta reversal", "Volume climax", "Institutional activity indicators", "Multi-timeframe confirmation"]


# ───────────────────────── STRONG BUY / STRONG SELL ─────────────────────────
def strong(engine, tape, bars, side, now):
    C, w = CFG, tape.width
    d = 1 if side == "CE" else -1
    if not bars:
        return dict(side=side, ok=False, rows=[["Completed confirmation candle", False, "no bar"]])
    b = bars[-1]
    tot = b.total or 1
    di = diag(b, d, C["strong_ratio"], C["imb_min"])
    op = diag(b, -d, C["strong_ratio"], C["imb_min"])
    n_run, n_op = run_len([k for k, _ in di]), run_len([k for k, _ in op])
    dp = 100 * d * b.delta / tot
    cov = 100 * b.coverage
    rng = max(w, b.h - b.l)
    zone = ((b.h - b.c) if d > 0 else (b.c - b.l)) / rng
    fresh = now - tape.latest.t <= engine.cfg.entry_stale
    rows = [[f"{C['strong_stack']}+ consecutive diagonal {'buy' if d > 0 else 'sell'} imbalances", n_run >= C["strong_stack"], f"{n_run}"],
            [f"Imbalance ratio ≥ {C['strong_ratio']:g}:1", bool(di), f"max {max([r for _, r in di] or [0]):.1f}:1"],
            [f"{'Positive' if d > 0 else 'Negative'} delta ≥ {C['strong_delta_pct']:.0f}% of volume", dp >= C["strong_delta_pct"], f"{dp:+.0f}%"],
            [f"Classified volume ≥ {C['strong_coverage']:.0f}%", cov >= C["strong_coverage"], f"{cov:.0f}%"],
            [f"{'Bullish' if d > 0 else 'Bearish'} price confirmation", (b.c - b.o) * d > 0 and zone <= C["strong_close_zone"], f"close in {'top' if d > 0 else 'bottom'} {zone*100:.0f}%"],
            ["No conflicting strong opposite stack", n_op < C["strong_stack"], f"{n_op}"],
            ["Fresh data (≤ %gs)" % engine.cfg.entry_stale, fresh, f"{now - tape.latest.t:.1f}s"],
            ["Verified order flow" + ("" if C["strong_requires_verified"] else " (not required — Angel = ESTIMATED)"),
             (not C["strong_requires_verified"]) or not b.estimated, "ESTIMATED" if b.estimated else "verified"],
            ["Completed confirmation candle", True, F.clock(tape.current.start // 300 * 300).strftime("%H:%M")]]
    return dict(side=side, ok=all(r[1] for r in rows), rows=rows)


# ───────────────────────── score (spec weights) ─────────────────────────
def score(engine, tape, bars, side, vp, oi=None, now=None):
    from krt import footdex_insight as FI
    W, C = CFG["w"], CFG
    d = 1 if side == "CE" else -1
    rows = []
    add = lambda k, frac, why: rows.append(dict(name=k, pts=round(W[k] * max(0, min(1, frac))), max=W[k], ok=frac >= 1, ta=why))
    b = bars[-1] if bars else None
    if b:
        di = diag(b, d, C["imb_ratio"], C["imb_min"])
        n = run_len([k for k, _ in di])
        add("Footprint imbalance", n / C["strong_stack"], f"{n} stacked {'buy' if d > 0 else 'sell'} levels")
        dp = d * b.delta / (b.total or 1)
        cv = d * sum(a.delta for a in list(tape.minutes)[-10:])
        add("Delta and CVD", (dp >= .12) * .6 + (cv > 0) * .4, f"5m delta {b.delta:+,} · 10m CVD {'with' if cv > 0 else 'against'}")
        ltp = tape.latest.ltp
        if vp:
            far = vp["vah"] if d > 0 else vp["val"]
            add("Volume profile", 1 if (ltp - far) * d > 0 else .5 if (ltp - vp["poc"]) * d > 0 else 0, "beyond value" if (ltp - far) * d > 0 else "POC side" if (ltp - vp["poc"]) * d > 0 else "wrong side of POC")
        else:
            add("Volume profile", 0, "no profile yet")
        rng = max(tape.width, b.h - b.l)
        good = (b.c - b.o) * d >= tape.width and abs((b.h if d > 0 else b.l) - b.c) <= .35 * rng
        add("Price action", 1 if good else .5 if (b.c - b.o) * d > 0 else 0, "strong close" if good else "weak / opposite close")
        vols = [x.total for x in bars[:-1]]
        med = statistics.median(vols) if len(vols) >= 4 else 0
        add("Volume confirmation", (b.total / med / 1.5) if med else 0, f"{b.total / med:.1f}× median" if med else "need 5 bars")
    else:
        for k in ("Footprint imbalance", "Delta and CVD", "Volume profile", "Price action", "Volume confirmation"):
            add(k, 0, "no completed 5-min bar")
    if oi and oi.get("ok"):
        sup = oi.get("bias") == ("BULLISH" if d > 0 else "BEARISH")
        add("Options OI", 1 if sup else .4 if oi.get("bias") == "NEUTRAL" else 0, f"OI bias {oi.get('bias')} · PCR {oi.get('pcr')}")
    else:
        add("Options OI", 0, "OI data இல்லை (section திறந்தால் load ஆகும்)")
    mt = {r["tf"]: r["dir"] for r in FI.mtf(tape)}
    want = "Bullish" if d > 0 else "Bearish"
    agree = sum(1 for k in ("5 Min", "15 Min", "30 Min") if mt.get(k) == want)
    add("Multi-timeframe trend", agree / 3, f"{agree}/3")
    bo = FI.best_option(engine, tape, side, now or time.time())
    if bo:
        q = bo[2]
        spr = (q.ask - q.bid) / q.ask if q.ask else 1
        add("Liquidity and spread", 1 if spr <= .006 else .5 if spr <= engine.cfg.spread else 0, f"{bo[1].contract} spread {spr*100:.2f}%")
    else:
        add("Liquidity and spread", 0, "liquid near-ATM option இல்லை")
    total = sum(r["pts"] for r in rows)
    block = None
    dl = engine.delay(tape, now) if now is not None and hasattr(engine, "delay") else ""
    if dl:
        block = "DATA DELAY • " + dl
    elif engine.restricted(now or time.time()) and not engine.live:
        block = "RISK BLOCK • " + engine.restricted(now or time.time())
    return dict(side=side, score=total, grade=("BLOCKED • " + block) if block else grade(total), block=block, rows=rows,
                note="Rule agreement only — not a win probability.")


# ───────────────────────── strategies A / B / C ─────────────────────────
def _cand(tape, b, side, name, level, invalidation, tests, end, prof):
    w = tape.width
    m = list(tape.minutes)
    ref = F.profile(F.histogram(m[-65:-5] or m), w) or dict(poc=level, vah=level, val=level, hvn=[], lvn=[], volume=0)
    sc = 50 + 10 * sum(1 for v in tests.values() if v)
    return dict(status="CANDIDATE", reason="Checking premium", t=end, side=side, score=min(90, sc), tests=tests, setup=name,
                level=level, ref=ref, quality="ESTIMATED", delta=b.delta, delta_pct=round(100 * b.delta / (b.total or 1), 1),
                stack=[], ratio=0, sweep=False, absorption=False, exhaustion=False, divergence=False, underlying=b.c,
                invalidation=F.price(invalidation), coverage=round(100 * b.coverage, 1), bar_h=b.h, bar_l=b.l, bar_t=end - 300,
                strategy=name, prev_profile=dict(poc=prof.get("poc"), vah=prof.get("vah"), val=prof.get("val"), source=prof.get("source")))


def on_close(engine, tape, f, now):
    """Called once per completed 5-min bar. Returns candidate dicts for Engine.consider()."""
    P = tape.previous or {}
    if not P.get("poc") or not P.get("vah") or not P.get("val"):
        return []
    bars = five(tape, 20)
    if len(bars) < 3:
        return []
    b, p = bars[-1], bars[-2]
    w, C, end = tape.width, CFG, f.get("t") or (tape.current.start // 300 * 300)
    st = tape.__dict__.setdefault("pro", {})
    out = []
    db, ds = diag(b, 1, C["imb_ratio"], C["imb_min"]), diag(b, -1, C["imb_ratio"], C["imb_min"])
    # A. POC BOUNCE — rejection at previous session POC, confirmed by a LATER completed candle breaking the rejection candle
    poc = P["poc"]
    touch = b.l <= poc + C["poc_touch_bins"] * w and b.h >= poc - C["poc_touch_bins"] * w
    rng = max(w, b.h - b.l)
    rej = st.get("rej")
    if rej and end - rej["t"] > C["rej_expire_bars"] * 300:
        st["rej"] = rej = None
    if rej:
        d = 1 if rej["side"] == "CE" else -1
        if (b.c - (rej["h"] if d > 0 else rej["l"])) * d > 0:
            out.append(_cand(tape, b, rej["side"], "A · POC Bounce", rej["h"] if d > 0 else rej["l"],
                             (rej["l"] - w) if d > 0 else (rej["h"] + w),
                             dict(poc_test=True, rejection=True, delta=rej["delta_ok"], imbalance=rej["imb_ok"], break_confirm=True), end, P))
            st["rej"] = None
    if touch:
        if b.c >= poc + w and (b.c - b.l) / rng >= .5 and b.delta > 0 and db:
            st["rej"] = dict(side="CE", h=b.h, l=b.l, t=end, delta_ok=True, imb_ok=True)
        elif b.c <= poc - w and (b.h - b.c) / rng >= .5 and b.delta < 0 and ds:
            st["rej"] = dict(side="PE", h=b.h, l=b.l, t=end, delta_ok=True, imb_ok=True)
    # B. VALUE AREA REVERSAL — sweep beyond previous VAH / VAL, close back inside with order-flow confirmation
    if b.h > P["vah"] and P["val"] < b.c < P["vah"] and b.delta < 0 and ds:
        out.append(_cand(tape, b, "PE", "B · Value Area Reversal", P["vah"], b.h + w,
                         dict(sweep_above_vah=True, close_inside=True, negative_delta=True, sell_imbalance=True), end, P))
    if b.l < P["val"] and P["val"] < b.c < P["vah"] and b.delta > 0 and db:
        out.append(_cand(tape, b, "CE", "B · Value Area Reversal", P["val"], b.l - w,
                         dict(sweep_below_val=True, close_inside=True, positive_delta=True, buy_imbalance=True), end, P))
    # C. BREAKOUT AND RETEST
    brk = st.get("brk")
    if brk and end - brk["t"] > C["retest_expire_bars"] * 300:
        st["brk"] = brk = None
    if brk:
        d = 1 if brk["side"] == "CE" else -1
        L = brk["level"]
        vols = [x.total for x in bars[:-1]]
        med = statistics.median(vols) if len(vols) >= 4 else 0
        if (b.c - L) * d < 0:
            st["brk"] = None                                            # closed back inside → failed breakout
        elif ((b.l <= L + w) if d > 0 else (b.h >= L - w)) and (b.c - L) * d > 0 and b.delta * d > 0 and (db if d > 0 else ds):
            out.append(_cand(tape, b, brk["side"], "C · Breakout and Retest", L, (L - 2 * w) if d > 0 else (L + 2 * w),
                             dict(breakout=True, retest=True, delta=True, imbalance=True, volume=bool(med and b.total >= med)), end, P))
            st["brk"] = None
    elif p.c > P["vah"] and (b.c > P["vah"]):
        st["brk"] = dict(side="CE", level=P["vah"], t=end)
    elif p.c < P["val"] and (b.c < P["val"]):
        st["brk"] = dict(side="PE", level=P["val"], t=end)
    for c in out:
        c["strong"] = strong(engine, tape, bars, c["side"], now)["ok"]
    return out


# ───────────────────────── break / breakdown level tracking (no repaint) ─────────────────────────
STATES = ["WAITING FOR BREAK", "LEVEL TESTED", "BREAK CONFIRMED", "RETEST CONFIRMED", "CONTINUATION", "FAKE BREAKOUT", "SIGNAL INVALIDATED"]


def track_levels(engine, tape):
    bars5 = [(t, b) for t, b, full in _bars(tape, 300, 80) if full]
    w = tape.width
    for r in engine.history:
        if r.get("symbol") != tape.contract.symbol or r.get("break_level") is None or r.get("day") != engine.today:
            continue
        if r.get("break_state") in ("FAKE BREAKOUT", "SIGNAL INVALIDATED", "CONTINUATION"):
            continue
        d = 1 if r["side"] == "CE" else -1
        L, st, seen = r["break_level"], r.get("break_state") or "WAITING FOR BREAK", r.get("break_seen") or 0
        objs = r.get("objectives") or []
        for t, b in bars5:
            if t <= (r.get("bar_t") or 0) or t <= seen:
                continue
            seen = t
            if (b.c - r["invalidation"]) * d <= 0:
                st = "SIGNAL INVALIDATED"
            elif st in ("WAITING FOR BREAK", "LEVEL TESTED"):
                if (b.c - L) * d > 0:
                    st = "BREAK CONFIRMED"
                elif ((b.h if d > 0 else b.l) - L) * d >= 0:
                    st = "LEVEL TESTED"
            elif st in ("BREAK CONFIRMED", "RETEST CONFIRMED"):
                if (b.c - L) * d < 0:
                    st = "FAKE BREAKOUT"
                elif objs and (b.c - objs[0]) * d >= 0:
                    st = "CONTINUATION"
                elif st == "BREAK CONFIRMED" and abs((b.l if d > 0 else b.h) - L) <= w:
                    st = "RETEST CONFIRMED"
            if st in ("FAKE BREAKOUT", "SIGNAL INVALIDATED", "CONTINUATION"):
                break
        if st != r.get("break_state") or seen != r.get("break_seen"):
            hist = r.setdefault("break_hist", [])
            if st != r.get("break_state"):
                hist.append([seen, st])
            r.update(break_state=st, break_seen=seen)
            try:
                engine.log.save(r, "LVL_" + st.replace(" ", "_"), seen)
                engine._note(r, "LEVEL " + st)
            except Exception:
                pass


# ───────────────────────── previous-session profile backfill (candles) ─────────────────────────
_BF = {"q": [], "done": set(), "busy": False, "lk": threading.Lock()}


def backfill_profile(engine, tape, candles_fn):
    """If no previous-session profile is stored (first day), build one from Angel 1-minute FUTURES candles of the previous
    trading day: each candle's volume spread evenly over its high–low bins. Labelled 'candles (estimated)'. One request per
    symbol per day, run in the background, never during a candle pause."""
    sym = tape.contract.symbol
    key = (engine.today, sym)
    if tape.previous or key in _BF["done"] or not candles_fn:
        return
    with _BF["lk"]:
        if key in _BF["done"] or any(k == key for k, _ in _BF["q"]):
            return
        _BF["q"].append((key, tape))
        if _BF["busy"]:
            return
        _BF["busy"] = True
    threading.Thread(target=_bf_worker, args=(engine, candles_fn), name="FOOTDEX-backfill", daemon=True).start()


def _bf_worker(engine, candles_fn):
    import pandas as pd
    try:
        while True:
            with _BF["lk"]:
                if not _BF["q"]:
                    return
                key, tape = _BF["q"].pop(0)
                _BF["done"].add(key)
            c = tape.contract
            try:
                end = pd.Timestamp(F.clock(time.time()).replace(tzinfo=None)).floor("min")
                df = candles_fn(c.exchange, c.token, "ONE_MINUTE", end - pd.Timedelta(days=6), end)
            except Exception:
                df = None
            if df is None or len(df) == 0:
                time.sleep(2)
                continue
            days = sorted({ix.date() for ix in df.index if ix.date().isoformat() < engine.today})
            if not days:
                continue
            dd = df[[ix.date() == days[-1] for ix in df.index]]
            hist = Counter()
            w = tape.width
            for _, row in dd.iterrows():
                lo, hi, v = float(row["low"]), float(row["high"]), float(row.get("volume") or 0)
                if v <= 0 or not hi >= lo > 0:
                    continue
                ks = range(math.floor(lo / w + 1e-7), math.floor(hi / w + 1e-7) + 1)
                for k in ks:
                    hist[k] += v / len(ks)
            vp = F.profile(hist, w)
            if vp:
                vp.update(high=float(dd["high"].max()), low=float(dd["low"].min()), source="candles (estimated)", day=days[-1].isoformat())
                with engine.lock:
                    if not tape.previous:
                        tape.previous = vp
                    with engine.log.db:
                        engine.log.db.execute("INSERT OR IGNORE INTO footdex_profiles VALUES(?,?,?,?)",
                                              (days[-1].isoformat(), c.symbol, c.contract, json.dumps(vp)))
            time.sleep(2)
    finally:
        with _BF["lk"]:
            _BF["busy"] = False


# ───────────────────────── top signal card ─────────────────────────
def card(engine, tape, bars, ins_detail, pre, now):
    """STRONG BUY / BUY / STRONG SELL / SELL / PRE-ALERT / WAIT FOR CONFIRMATION / FALSE BREAKOUT / EXIT NOW / NO TRADE."""
    r = engine.live
    if r and not r.get("stale") and r.get("status") in ("CONFIRMED", "ACTIVE"):
        d = 1 if r["side"] == "CE" else -1
        exit_why = []
        if r["status"] == "ACTIVE" and bars:
            b = bars[-1]
            if b.total and d * b.delta <= -.15 * b.total and b.start + 300 > (r.get("entered") or 0):
                exit_why.append("Momentum weakening — opposite delta ≥ 15%")
            op = strong(engine, tape, bars, "PE" if d > 0 else "CE", now)
            if op["ok"]:
                exit_why.append("Opposite STRONG signal")
            if r.get("stop_pending"):
                exit_why.append("Futures invalidation reached")
        base = "BUY" if d > 0 else "SELL"
        status = "EXIT NOW" if exit_why else (("STRONG " if r.get("strong") else "") + base)
        refs = r.get("objectives") or []
        return dict(status=status, side=r["side"], symbol=r["symbol"], live=True, exit_why=exit_why,
                    break_label=("BREAK ABOVE " if d > 0 else "BREAK BELOW ") + str(r.get("break_level")),
                    next_label=("NEXT RESISTANCE " if d > 0 else "NEXT SUPPORT ") + (" / ".join(str(x) for x in refs[:3]) or "–"),
                    break_state=r.get("break_state"), strategy=r.get("strategy"))
    det = (ins_detail or {}).get("traps") or []
    if any(t["k"].startswith(("Bull Trap", "Bear Trap")) for t in det):
        return dict(status="FALSE BREAKOUT", symbol=tape.contract.symbol if tape else None, live=False)
    if pre:
        return dict(status="PRE-ALERT", symbol=pre[0]["symbol"], side=pre[0]["side"], live=False)
    rd = (ins_detail or {}).get("readiness") or {}
    if rd.get("score", 0) >= 60:
        return dict(status="WAIT FOR CONFIRMATION", symbol=(ins_detail or {}).get("symbol"), side=rd.get("side"), live=False)
    return dict(status="NO TRADE", live=False)


# ───────────────────────── Telegram (optional, OFF) ─────────────────────────
_TG = {"sent": set()}


def telegram_notify(r, event):
    """Disabled unless FOOTDEX_TELEGRAM=1 and FOOTDEX_TG_TOKEN + FOOTDEX_TG_CHAT are set in the Render environment."""
    if os.getenv("FOOTDEX_TELEGRAM") != "1":
        return
    tok, chat = os.getenv("FOOTDEX_TG_TOKEN"), os.getenv("FOOTDEX_TG_CHAT")
    if not tok or not chat:
        return
    key = (r.get("id"), event)
    if key in _TG["sent"]:
        return
    _TG["sent"].add(key)
    text = (f"FOOTDEX · PAPER · {event}\n{r.get('label')} · {r.get('contract')}\nEntry above ₹{r.get('trigger')} · SL ₹{r.get('sl')}"
            f" · T1 ₹{(r.get('targets') or [None])[0]}\nScore {r.get('score')}/100 (rule agreement) · ESTIMATED order flow")

    def go():
        import urllib.parse
        import urllib.request
        try:
            urllib.request.urlopen(urllib.request.Request(f"https://api.telegram.org/bot{tok}/sendMessage",
                                   data=urllib.parse.urlencode({"chat_id": chat, "text": text}).encode()), timeout=6).read()
        except Exception:
            pass
    threading.Thread(target=go, daemon=True).start()


# ───────────────────────── payload for the FOOTDEX screen ─────────────────────────
_PS = {"t": 0, "v": None}


def build(engine, now, sym, ins):
    from krt import footdex_bt as FB
    tape = engine.tapes.get(sym)
    L = engine.lat
    out = dict(symbol=sym, ws=engine.ws, latency=dict(feed_ms=round(L["feed"] * 1000) if L["feed"] is not None else None,
               proc_ms=L["proc"], last_tick=L["last_rx"], exchange_time=L["last_exch"], ticks=L["ticks"], rejected=L["rejected"]),
               rules=CFG, universe=engine.universe, want=sorted(engine.want))
    if now - _PS["t"] > 30:
        _PS.update(t=now, v=FB.paper_stats(engine.log.rows()))
    out["paper_stats"] = _PS["v"]
    bt = FB.RUN.get(sym)
    out["backtest"] = {k: v for k, v in (bt or {}).items() if k != "trades"} if bt else None
    if not tape:
        out.update(data_age=None, data_delay=False, card=dict(status="NO TRADE", live=False))
        try:
            from krt import footdex_edge as FE
            out["edge"] = FE.build(engine, sym, now)
        except Exception:
            pass
        return out
    age = now - tape.latest.t
    sess = F.market(now, tape.contract.exchange, engine.cfg)
    out.update(contract=tape.contract.contract, exchange=tape.contract.exchange, ltp=tape.latest.ltp, data_age=round(age, 1),
               session=sess, width=tape.width)
    _dl = engine.delay(tape, now) if hasattr(engine, "delay") else ("late" if age > engine.cfg.entry_stale else "")
    try:
        out["block_info"] = engine.block_info(now)
    except Exception:
        out["block_info"] = None
    out.update(data_delay=sess in ("OPEN", "MANAGE") and bool(_dl), delay_why=_dl,
               feed_age=round(now - engine.lat["last_rx"], 1) if getattr(engine, "lat", {}).get("last_rx") else None,
               quiet=sess in ("OPEN", "MANAGE") and not _dl and age > engine.cfg.entry_stale)
    bars = five(tape, 40)
    lv = levels(tape)
    vp = {k: lv.get(k) for k in ("poc", "vah", "val")} if lv.get("poc") else None
    out["levels"] = lv
    out["detections"] = detections(tape, bars, vp, now)
    out["strong"] = {s: strong(engine, tape, bars, s, now) for s in ("CE", "PE")}
    det = (ins or {}).get("detail") or {}
    live = engine.live if engine.live and engine.live.get("symbol") == sym else None
    side = (live or {}).get("side") or ((det.get("readiness") or {}).get("side")) or "CE"
    out["score"] = score(engine, tape, bars, side, vp, engine.oi.get(sym), now)
    pre = [p for p in (ins or {}).get("prealerts", []) if p["symbol"] == sym]
    c = card(engine, tape, bars, det if det.get("symbol") == sym else {}, pre, now)
    if out["data_delay"] and not c.get("live"):
        c = dict(status="NO TRADE", live=False, delay=True)
    out["card"] = c
    out["pro_state"] = {k: v for k, v in (tape.__dict__.get("pro") or {}).items()}
    try:
        from krt import footdex_edge as FE
        out["edge"] = FE.build(engine, sym, now)
    except Exception as exc:
        out["edge"] = {"error": type(exc).__name__}
    return out


# ───────────────────────── futures plan (break → T1 / T2 / T3) — fixed when the signal is created ─────────────────────────
def fut_plan(tape, side, brk, inval, nodes, opt=None, now=None):
    """Futures targets after the break: T_n = first real level (VP node / swing) at least n × R beyond the break,
    else the plain n × R projection. R = break − invalidation (min 2 bins). Premium at each target ≈ entry premium +
    option delta × futures move (modelled delta, gamma ignored → an estimate). Stored once, never recomputed."""
    if brk is None or inval is None:
        return None
    d = 1 if side == "CE" else -1
    w = tape.width
    R = max(2 * w, abs(brk - inval))
    lv = sorted({x for x in nodes if (x - brk) * d > 0}, reverse=d < 0)
    out, used = [], set()
    for n_ in (1, 2, 3):
        want = brk + d * n_ * R
        hit = next((x for x in lv if (x - want) * d >= 0 and x not in used and (not out or (x - out[-1]["price"]) * d >= w)), None)
        if hit is not None and abs(hit - want) <= R:
            used.add(hit)
            out.append(dict(n=n_, price=F.price(hit), src="volume-profile / swing level", r=round(abs(hit - brk) / R, 2)))
        else:
            px = F.price(want if not out or (want - out[-1]["price"]) * d >= w else out[-1]["price"] + d * R)
            out.append(dict(n=n_, price=px, src=f"{n_}R projection", r=round(abs(px - brk) / R, 2)))
    delta = None
    if opt and opt.get("ltp"):
        try:
            import pandas as pd
            from krt.command import _greeks
            g = _greeks(opt["ltp"], tape.latest.ltp, opt["strike"], opt["expiry"], side, pd.Timestamp(F.clock(now or time.time()).replace(tzinfo=None)))
            delta = g.get("delta")
        except Exception:
            delta = None
    if delta:
        for t in out:
            t["premium"] = F.price(max(0.05, opt["ltp"] + abs(delta) * abs(t["price"] - tape.latest.ltp) * (1 if (t["price"] - tape.latest.ltp) * d > 0 else -1)))
    return dict(side=side, entry=F.price(brk), sl=F.price(inval), R=F.price(R), targets=out, delta=delta,
                note="Futures points. Premium ≈ entry premium + delta × futures move (modelled delta, estimate).")


# ───────────────────────── Angel One candles for the FOOTDEX futures contract ─────────────────────────
AIV = {"1": ("ONE_MINUTE", 1), "3": ("THREE_MINUTE", 2), "5": ("FIVE_MINUTE", 3), "15": ("FIFTEEN_MINUTE", 7), "30": ("THIRTY_MINUTE", 12),
       "60": ("ONE_HOUR", 30), "D": ("ONE_DAY", 400)}
_CH = {}
_CH_GOOD = {}          # v253: last successful Angel rows per (sym, tf) — reused when the candle lane is busy
_CH_TTL = {"1": 60, "3": 90, "5": 120, "15": 300, "30": 300, "60": 600, "D": 1800}


def fut_contract(engine, sym):
    tape = engine.tapes.get(sym)
    if tape:
        c = tape.contract
        return dict(exch=c.exchange, token=c.token, contract=c.contract, expiry=c.expiry)
    if not engine.inst_fn:
        return None
    inst = engine.inst_fn()
    for key in ("fut", "xfut", "sfut", "mcx_fut"):
        row = (inst.get(key) or {}).get(sym)
        if row:
            return dict(exch="MCX" if key == "mcx_fut" else str(row[3]), token=str(row[0]), contract=str(row[1]), expiry=str(row[2]))
    return None


_DISK = None
_CAP = {"1": 1200, "3": 900, "5": 1600, "15": 1200, "30": 900, "60": 900, "D": 500}


def _disk_dir():
    global _DISK
    if _DISK is None:
        import pathlib
        _DISK = pathlib.Path(__file__).resolve().parents[1] / "data" / "cache" / "fdx_chart"
        try:
            _DISK.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
    return _DISK


def _disk_load(sym, tf):
    import json
    try:
        return json.loads((_disk_dir() / f"{sym}_{tf}.json").read_text())
    except Exception:
        return []


def _disk_save(sym, tf, rows):
    """v255: Angel candles kept on disk (merged by time) → yesterday's / last month's candles survive restarts and
    rate-limit pauses; 1h / 1D show history, not one candle."""
    import json
    try:
        old = {int(r[0]): r for r in _disk_load(sym, tf)}
        for r in rows:
            old[int(r[0])] = r
        keep = [old[k] for k in sorted(old)][-_CAP.get(tf, 900):]
        f = _disk_dir() / f"{sym}_{tf}.json"
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(keep, separators=(",", ":")))
        tmp.replace(f)
        return keep
    except Exception:
        return rows


def _derive(rows, sec, exch):
    """Higher timeframe candles from lower ones (IST-shifted times)."""
    out = {}
    for r in rows:
        k = int(bucket(int(r[0]) - 19800, sec, exch) + 19800)
        if k in out:
            o = out[k]
            out[k] = [k, o[1], max(o[2], r[2]), min(o[3], r[3]), r[4], o[5] + (r[5] or 0)]
        else:
            out[k] = [k, r[1], r[2], r[3], r[4], r[5] or 0]
    return [out[k] for k in sorted(out)]


def _base(engine, sym, tf, now, fc):
    import pandas as pd
    key = (sym, tf)
    hit = _CH.get(key)
    if hit and now - hit[0] < (_CH_TTL.get(tf, 120) if hit[1].get("rows") else 45):   # v253: was 15 s → burned the Angel candle quota
        return hit[1]
    rows, src = [], "Angel One candles"
    if engine.candles:
        iv, days = AIV[tf]
        end = pd.Timestamp(F.clock(now).replace(tzinfo=None)).floor("min")
        try:
            df = engine.candles(fc["exch"], fc["token"], iv, end - pd.Timedelta(days=days), end)
        except Exception:
            df = None
        if df is not None and len(df):
            for ix, r in df.tail(_CAP.get(tf, 900)).iterrows():
                t = int(pd.Timestamp(ix).tz_localize("UTC").timestamp())      # IST wall clock shown as-is on the chart
                rows.append([t, float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"]), float(r.get("volume") or 0)])
    if rows:
        rows = _disk_save(sym, tf, rows)
        _CH_GOOD[key] = (now, rows)
    elif key in _CH_GOOD and now - _CH_GOOD[key][0] < 6 * 3600:          # candle lane busy → last good Angel rows + live ticks
        rows, src = [list(x) for x in _CH_GOOD[key][1]], "Angel One candles (cached %d min ago)" % ((now - _CH_GOOD[key][0]) // 60)
    else:
        rows = _disk_load(sym, tf)
        if rows:
            src = "Angel One candles (saved history)"
        elif tf in ("15", "30", "60", "D"):
            for lo in ("5", "1"):
                lr = _disk_load(sym, lo) or (list(_CH_GOOD.get((sym, lo), (0, []))[1]))
                if lr:
                    rows, src = _derive(lr, TF[tf], fc.get("exch", "NFO")), f"built from saved {lo}m Angel candles"
                    break
    base = dict(rows=rows, src=src if rows else None)
    _CH[key] = (now, base)
    return base


def key_levels(engine, sym, rows, tf, now, fc):
    """v255 key levels for the chart: previous day / week / month high-low + today's first 5-min high-low,
    and every 5-min-close break of them today (Angel candles; FOOTDEX ticks for today's first 5 min when needed)."""
    import datetime as _dt
    D = [r for r in (_base(engine, sym, "D", now, fc).get("rows") or [])]
    today = _dt.datetime.utcfromtimestamp(now + 19800).date()
    day = lambda r: _dt.datetime.utcfromtimestamp(r[0]).date()
    past = [r for r in D if day(r) < today]
    L = []
    if past:
        pd_ = past[-1]
        L += [dict(k="PDH", label="Prev day high", price=pd_[2]), dict(k="PDL", label="Prev day low", price=pd_[3])]
        wk = today.isocalendar()[:2]
        pw = [r for r in past if day(r).isocalendar()[:2] < wk]
        if pw:
            lw = day(pw[-1]).isocalendar()[:2]
            pw = [r for r in pw if day(r).isocalendar()[:2] == lw]
            L += [dict(k="PWH", label="Prev week high", price=max(r[2] for r in pw)), dict(k="PWL", label="Prev week low", price=min(r[3] for r in pw))]
        pm = [r for r in past if (day(r).year, day(r).month) < (today.year, today.month)]
        if pm:
            lm = (day(pm[-1]).year, day(pm[-1]).month)
            pm = [r for r in pm if (day(r).year, day(r).month) == lm]
            L += [dict(k="PMH", label="Prev month high", price=max(r[2] for r in pm)), dict(k="PML", label="Prev month low", price=min(r[3] for r in pm))]
    else:
        prev = (engine.tapes.get(sym).previous or {}) if engine.tapes.get(sym) else {}
        if prev.get("high"):
            L += [dict(k="PDH", label="Prev day high", price=prev["high"]), dict(k="PDL", label="Prev day low", price=prev["low"])]
    tape = engine.tapes.get(sym)
    if tape:
        m = [a for a in tape.minutes if a.c is not None]
        if m:
            f5 = [a for a in m if a.start < m[0].start + 300]
            if len(f5) >= 3:
                L += [dict(k="OR5H", label="First 5-min high", price=max(a.h for a in f5)), dict(k="OR5L", label="First 5-min low", price=min(a.l for a in f5))]
    for x in L:
        x["price"] = round(float(x["price"]), 2)
    br = []
    sec = TF.get(tf, 300)
    tday = [r for r in rows if day(r) == today]
    closed = tday[:-1] if tday and (tday[-1][0] - 19800 + sec) > now else tday
    for x in L:
        for a, b in zip(closed, closed[1:]):
            if a[4] <= x["price"] < b[4]:
                br.append(dict(t=b[0], k=x["k"], dir="UP", price=x["price"], close=b[4]))
            elif a[4] >= x["price"] > b[4]:
                br.append(dict(t=b[0], k=x["k"], dir="DN", price=x["price"], close=b[4]))
    br.sort(key=lambda z: z["t"])
    return L, br[-12:]


def angel_chart(engine, sym, tf="5", now=None):
    """Real Angel One candles of the futures contract (+ the developing candle from live FOOTDEX ticks).
    v255: cached on disk → multi-day history for every timeframe; key levels + their breaks."""
    now = now or time.time()
    tf = tf if tf in AIV else "5"
    fc = fut_contract(engine, sym)
    if not fc:
        return dict(ok=False, msg=f"{sym}: futures contract not found in the instrument master")
    base = _base(engine, sym, tf, now, fc)
    rows = [list(x) for x in base["rows"]]
    tape = engine.tapes.get(sym)
    live = False
    tick_only = not rows and tape is not None
    sec = TF[tf]
    if tape is not None:                           # today's FOOTDEX bars after the last Angel / saved candle (keeps history)
        last = rows[-1][0] if rows else 0
        for t, b, full in _bars(tape, sec, 400):
            T = int(t + 19800)
            if T > last and (full or True):
                rows.append([T, b.o, b.h, b.l, b.c, b.total])
                last = T
    if tape and tape.current.c is not None and now - tape.latest.t <= 60:
        t0 = bucket(tape.current.start, sec, getattr(tape.contract, "exchange", "NFO"))
        dev = [a for a in tape.minutes if a.start >= t0 and a.c is not None] + [tape.current]
        b = F.merge(dev)
        if b.c is not None:
            T = int(t0 + 19800)
            if rows and rows[-1][0] == T:
                r = rows[-1]
                rows[-1] = [T, r[1], max(r[2], b.h), min(r[3], b.l), b.c, r[5]]
            elif rows and rows[-1][0] < T < rows[-1][0] + sec:              # Angel bar boundary differs → extend it
                r = rows[-1]
                rows[-1] = [r[0], r[1], max(r[2], b.h), min(r[3], b.l), b.c, r[5]]
            elif not rows or T > rows[-1][0]:
                rows.append([T, b.o, b.h, b.l, b.c, b.total])
            live = True
    if tick_only:
        base_src = "FOOTDEX live ticks (Angel candles not available now)"
    else:
        base_src = (base.get("src") or "no data") + (" + live tick" if live else "")
    if not rows:
        return dict(ok=False, msg="Angel candles not available right now (candle lane paused / market closed) — nothing is made up", contract=fc)
    marks = []
    for r in engine.history:
        if r.get("symbol") == sym and r.get("bar_t"):
            marks.append(dict(t=int(bucket(r["bar_t"], sec, getattr(fc, "get", lambda *_: "NFO")("exch")) + 19800), side=r.get("side"), strong=bool(r.get("strong")), id=r.get("id")))
    try:
        kl, kb = key_levels(engine, sym, rows, tf, now, fc)
    except Exception:
        kl, kb = [], []
    return dict(ok=True, symbol=sym, tf=tf, contract=fc, candles=rows, source=base_src, marks=marks, keylv=kl, kbreaks=kb,
                note="Times are IST. Candles from Angel One getCandleData for " + fc["contract"] + ".")
