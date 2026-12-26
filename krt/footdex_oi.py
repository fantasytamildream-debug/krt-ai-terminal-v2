"""FOOTDEX OI & Gamma analyzer (v246).

Real data: Angel One getMarketData FULL — option LTP, best bid / ask, open interest, traded volume (one batched quote call
for ATM ± 8 strikes of the nearest expiry, cached 20 s, only for the symbol the user is looking at).
Modelled: IV, delta, gamma, theta, vega — Black-Scholes from each option's LTP (krt/command._greeks). Exchange Greeks need
Angel's optionGreek API, which is rate-limited and not used here. Change in OI is measured from FOOTDEX's own snapshots
(first snapshot of the day and ~15 minutes ago) — Angel's quote does not give a day-start OI baseline.

High OI alone never confirms direction or a gamma squeeze: every 'possible' pattern below needs price + OI change + premium
behaviour together, and is still only a possibility.
"""
from __future__ import annotations

import time
from collections import defaultdict

from krt import footdex as F

HIST = defaultdict(list)      # token → [(t, oi, ltp)]
CACHE = {}


def _rows(inst, sym):
    from krt.instruments import INDEX_SPOT
    rows = ((inst.get("opts") or {}).get(sym) or (inst.get("xopt") or {}).get(sym) or (inst.get("mcx_opt") or {}).get(sym) or [])
    return rows


def _spot(inst, sym):
    from krt.instruments import INDEX_SPOT
    if sym in INDEX_SPOT:
        return INDEX_SPOT[sym]
    tok = (inst.get("eq") or {}).get(sym)
    return ("NSE", tok) if tok else (None, None)


def analyze(engine, sym, now=None, width=8, ttl=20):
    now = now or time.time()
    hit = CACHE.get(sym)
    if hit and now - hit[0] < ttl:
        return hit[1]
    out = _analyze(engine, sym, now, width)
    CACHE[sym] = (now, out)
    if out.get("ok"):
        engine.oi[sym] = out
    return out


def _analyze(engine, sym, now, width):
    import pandas as pd
    from krt.command import _greeks
    if not engine.quotes_fn or not engine.inst_fn:
        return dict(ok=False, msg="Angel quotes not available in this session")
    inst = engine.inst_fn()
    rows = _rows(inst, sym)
    if not rows:
        return dict(ok=False, msg=f"{sym}: option contracts இல்லை (instrument master)")
    today = F.day(now)
    exps = sorted({r[2] for r in rows if r[2] >= today})
    if not exps:
        return dict(ok=False, msg="No live expiry")
    exp = exps[0]
    rows = [r for r in rows if r[2] == exp]
    tape = engine.tapes.get(sym)
    sx, st = _spot(inst, sym)
    req = defaultdict(list)
    if st:
        req[sx].append(str(st))
    spot = None
    strikes = sorted({float(r[3]) for r in rows})
    ref = tape.latest.ltp if tape else None
    if not ref and not st:
        return dict(ok=False, msg="No live underlying price")
    q0 = {}
    if not ref:
        q0 = engine.quotes_fn(dict(req)) or {}
        ref = float((q0.get(str(st)) or {}).get("ltp") or 0) or None
        if not ref:
            return dict(ok=False, msg="Live underlying price not available — nothing is made up")
    atm = min(strikes, key=lambda k: abs(k - ref))
    i = strikes.index(atm)
    pick = set(strikes[max(0, i - width):i + width + 1])
    use = [r for r in rows if float(r[3]) in pick]
    for r in use:
        req[r[6]].append(str(r[0]))
    qs = q0 if (q0 and all(str(r[0]) in q0 for r in use)) else (engine.quotes_fn({k: v for k, v in req.items()}) or {})
    spot_q = float((qs.get(str(st)) or {}).get("ltp") or 0) if st else 0
    spot = spot_q or (tape.latest.ltp if tape else ref)
    spot_src = "index / stock spot" if spot_q else "futures"
    T = pd.Timestamp(F.clock(now).replace(tzinfo=None))
    chain = []
    for r in sorted(use, key=lambda r: (float(r[3]), r[4])):
        q = qs.get(str(r[0])) or {}
        ltp = float(q.get("ltp") or 0) or None
        oi = q.get("opnInterest")
        oi = float(oi) if oi not in (None, "") else None
        dp = q.get("depth") or {}
        bid = next((float(x.get("price") or 0) for x in dp.get("buy") or [] if float(x.get("price") or 0) > 0), None)
        ask = next((float(x.get("price") or 0) for x in dp.get("sell") or [] if float(x.get("price") or 0) > 0), None)
        g = _greeks(ltp, spot, float(r[3]), exp, r[4], T) if ltp and spot else {}
        h = HIST[str(r[0])]
        if oi is not None and ltp and (not h or now - h[-1][0] >= 30):
            h.append((now, oi, ltp))
            del h[:-200]
        first = next((x for x in h if F.day(x[0]) == today), None)
        ago = next((x for x in reversed(h) if now - x[0] >= 840), None)
        chain.append(dict(token=str(r[0]), contract=r[1], strike=float(r[3]), type=r[4], lot=r[5], ltp=ltp, bid=bid, ask=ask,
                          spread_pct=round((ask - bid) / ((ask + bid) / 2) * 100, 2) if bid and ask else None, oi=oi,
                          volume=q.get("tradeVolume"), oi_chg_day=(oi - first[1]) if (oi is not None and first) else None,
                          oi_chg_15=(oi - ago[1]) if (oi is not None and ago) else None,
                          px_chg_15=round((ltp / ago[2] - 1) * 100, 1) if (ltp and ago and ago[2]) else None,
                          px_hi=max((x[2] for x in h if F.day(x[0]) == today), default=None),
                          atm=float(r[3]) == atm, **g))
    if not any(x["ltp"] for x in chain):
        return dict(ok=False, msg="Option quotes empty — market closed or Angel paused (no made-up numbers)")
    ce = [x for x in chain if x["type"] == "CE"]
    pe = [x for x in chain if x["type"] == "PE"]
    coi, poi = sum(x["oi"] or 0 for x in ce), sum(x["oi"] or 0 for x in pe)
    pcr = round(poi / coi, 2) if coi else None
    top_c = sorted([x for x in ce if x["oi"]], key=lambda x: -x["oi"])[:3]
    top_p = sorted([x for x in pe if x["oi"]], key=lambda x: -x["oi"])[:3]
    sig = []
    add = lambda k, side, ta: sig.append(dict(k=k, side=side, ta=ta, possible=True))
    for x in chain:
        oc, pc = x["oi_chg_15"], x["px_chg_15"]
        if oc is None or pc is None or not x["oi"]:
            continue
        rel = oc / max(1, x["oi"] - oc)
        if x["type"] == "CE":
            if rel <= -.05 and pc >= 5:
                add("Call short covering", "CE", f"{x['strike']:g} CE: OI {rel*100:.0f}%, premium +{pc}% (15m)")
            if rel >= .05 and pc <= -3:
                add("Call writing", "PE", f"{x['strike']:g} CE: OI +{rel*100:.0f}%, premium {pc}% (15m)")
        else:
            if rel <= -.05 and pc >= 5:
                add("Put short covering", "PE", f"{x['strike']:g} PE: OI {rel*100:.0f}%, premium +{pc}% (15m)")
            if rel >= .05 and pc <= -3:
                add("Put writing", "CE", f"{x['strike']:g} PE: OI +{rel*100:.0f}%, premium {pc}% (15m)")
        if rel <= -.08:
            add("OI unwinding", "", f"{x['strike']:g} {x['type']}: OI {rel*100:.0f}% in 15 min")
        if x["px_hi"] and x["ltp"] and x["ltp"] >= x["px_hi"] and pc >= 10:
            add(("CE" if x["type"] == "CE" else "PE") + " premium breakout", x["type"], f"{x['strike']:g} {x['type']} at day high, +{pc}% (15m)")
        if pc <= -25:
            add(x["type"] + " crash warning", "PE" if x["type"] == "CE" else "CE", f"{x['strike']:g} {x['type']} premium {pc}% in 15 min")
    st_ = engine.__dict__.setdefault("oi_first_max", {})
    if top_c and top_p:
        k = (today, sym)
        st_.setdefault(k, (top_c[0]["strike"], top_p[0]["strike"]))
        c0, p0 = st_[k]
        if top_c[0]["strike"] != c0 or top_p[0]["strike"] != p0:
            add("OI shifting", "", f"Max call OI {c0:g} → {top_c[0]['strike']:g} · max put OI {p0:g} → {top_p[0]['strike']:g}")
    dte = (pd.Timestamp(exp) - pd.Timestamp(today)).days
    atm_rows = [x for x in chain if x["atm"]]
    gam = max((x.get("gamma") or 0 for x in atm_rows), default=0)
    if dte <= 1 and atm_rows and any((x["px_chg_15"] or 0) >= 20 for x in atm_rows):
        add("Expiry momentum", "", f"Expiry {'today' if dte == 0 else 'tomorrow'} · ATM premium +20% in 15 min")
    if dte <= 2 and gam and any((x["px_chg_15"] or 0) >= 15 and (x.get("gamma") or 0) >= .8 * gam for x in atm_rows):
        add("Gamma acceleration", next((x["type"] for x in atm_rows if (x["px_chg_15"] or 0) >= 15), ""), "ATM gamma high near expiry and premium accelerating (+15%/15m)")
    bias = "NEUTRAL"
    bull = sum(1 for s in sig if s["side"] == "CE")
    bear = sum(1 for s in sig if s["side"] == "PE")
    if pcr is not None:
        bull += pcr >= 1.2
        bear += pcr <= .7
    if bull >= bear + 2:
        bias = "BULLISH"
    elif bear >= bull + 2:
        bias = "BEARISH"
    vix = None
    try:
        vix = engine.vix_fn() if getattr(engine, "vix_fn", None) else None
    except Exception:
        vix = None
    return dict(ok=True, symbol=sym, expiry=exp, dte=dte, spot=spot, spot_src=spot_src, atm=atm, chain=chain, call_oi=coi, put_oi=poi,
                pcr=pcr, top_call=[dict(strike=x["strike"], oi=x["oi"]) for x in top_c], top_put=[dict(strike=x["strike"], oi=x["oi"]) for x in top_p],
                signals=sig, bias=bias, vix=vix, t=now,
                note="OI / volume / bid-ask = Angel quotes. IV and Greeks = Black-Scholes model from LTP (estimates). "
                     "OI change = FOOTDEX snapshots since first view today / 15 min. High OI alone never confirms direction.")
