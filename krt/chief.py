"""🧭 KRT V3 — CHIEF TRADER (deterministic decision layer on top of every existing scanner / strategy).

Nothing here creates signals and nothing places orders (auto-execution stays OFF). It takes the calls the 37+ modules already make and
answers ONE question per call: is this an ACTIONABLE trade for one lot right now, and if not, exactly why not.

  risk_gate()      🛡 Risk Manager — independent, deterministic veto (no score / AI can override):
                     verified lot multiplier · worst allowed entry (+2 %) · costs + slippage estimate · planned risk ≤ ₹2,500 (MCX too) ·
                     plan order SL < entry < T1 · R:R ≥ 1.5 to T2 AT THE WORST ENTRY · spread · expiry · stale data
  costs()          realistic round-trip charges + slippage estimate for ONE lot (brokerage · STT/CTT · exchange · GST · stamp · spread)
  regime()         Market Brain — STRONG BULL / STRONG BEAR / SIDEWAYS / HIGH VOL / LOW VOL / REVERSAL / CHOPPY with hysteresis
  master_score()   100-point setup score (only MEASURED parts count; normalised) — NOT a win probability
  strategy_table() Learning Brain — per stable strategy id: last 10/30/50, PF, expectancy AFTER costs, avg R, drawdown, losing streak
  decide()         Chief — gate → score → qualified strategy → fresh entry → daily protection (3 trades · 1 open · ₹5,000 · 2 SL) → 0–3 a day
  audit()          realistic P&L audit: scanner vs shown vs hidden vs yellow vs V3 · gross vs after costs · gap-through-stop · duplicates
  CHALLENGERS      champion vs challenger (same signals + V3 rules) — replay (in-sample) and forward (live shadow) kept apart;
                   promotion needs a human approval, never automatic.
All thresholds are PROPOSED, configurable in CFG and must keep being validated. No guarantee of profit.
"""
import math
import re
from collections import defaultdict

CFG = {
    "max_risk": 2500,          # ₹ planned risk per lot INCLUDING costs + slippage, from the worst allowed entry
    "entry_tol": 0.02,         # worst allowed entry = entry × 1.02
    "min_rr": 1.5,             # to T2 at the worst entry
    "max_spread": 3.0,         # % of premium
    "day_trades": 3, "open_max": 1, "day_loss": 5000, "sl_streak": 2,
    "score_yellow": 80, "score_elite": 90, "score_watch": 70,
    "score_qual": 75,          # v179: a strategy QUALIFIED on its own after-cost record needs score ≥ 75 (others 80)
    "q_n": 15, "q_pf": 1.2, "q_days": 30,     # strategy qualification (30 days, after costs)
    "fresh_min": 15,
    "stale_sec": 90,
    "hyst": 3,                 # regime must repeat 3 checks (≈ 3 min) before it switches
    "v3_start": "2026-12-06",  # first FORWARD day of V3 (everything before is replay / in-sample)
}
IDX = ("NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX", "MIDCPNIFTY")
OPEN_ST = ("OPEN", "T1 HIT", "T2 HIT", "RUNNING", "LIVE")     # "TRAIL SL" is a CLOSED status in the store


def seg(c):
    if c.get("exch") == "MCX" or c.get("mcx"):
        return "MCX"
    return "INDEX" if c.get("symbol") in IDX else "STOCK"


def sid(c):
    """stable module id (not the display label): first strategy of a combo, emojis / spacing / 'v4' stripped."""
    s = str(c.get("source_label") or c.get("source") or "").split(" + ")[0]
    s = s.replace("Commodity · ", "")
    s = re.sub(r"[^a-z0-9+\-/ ]", " ", s.lower())
    s = " ".join(w for w in s.split() if w != "v4")
    mk = "mcx:" if seg(c) == "MCX" else "idx:" if seg(c) == "INDEX" else "stk:"
    return mk + s


# ───────────────────────────── costs ─────────────────────────────
def costs(entry, exit_, lot, exch="NFO", spread_pct=None):
    """₹ round-trip estimate for ONE lot of a bought option (2026 discount-broker schedule, approximate) + slippage."""
    try:
        b, s, q = float(entry) * float(lot), float(exit_ if exit_ is not None else entry) * float(lot), float(lot)
    except Exception:
        return 0.0
    mcx = exch == "MCX"
    brk = 40.0
    stt = (0.0005 if mcx else 0.001) * s
    txn = (0.000418 if mcx else 0.0003503) * (b + s)
    sebi = 0.000001 * (b + s)
    gst = 0.18 * (brk + txn + sebi)
    stamp = 0.00003 * b
    sp = (spread_pct if spread_pct is not None else 1.0) / 100 / 2      # half the spread paid on each side (1 % assumed if unknown)
    slip = sp * (b + s)
    return round(brk + stt + txn + sebi + gst + stamp + slip, 2)


def net_pnl(c):
    if c.get("pnl_lot") is None:
        return None
    return float(c["pnl_lot"]) - costs(c.get("entry"), c.get("exit") or c.get("ltp"), c.get("lot") or 1, c.get("exch"), c.get("spread_pct"))


# ───────────────────────────── 🛡 risk manager ─────────────────────────────
def risk_gate(c, now=None, data_age=None, inst_lot=None):
    """→ {ok, risk, worst, rr1, rr2, rr3, costs, reasons[]}. ok=False on ANY failure (fail closed)."""
    R = []
    try:
        e = float(c.get("entry"))
        sl = float(c.get("sl0") or c.get("sl"))
        lot = float(c.get("lot") or 0)
    except Exception:
        return {"ok": False, "reasons": ["missing entry / SL / lot"], "risk": None}
    T = [float(x) for x in (c.get("targets") or []) if x is not None]
    if lot <= 0:
        R.append("bad lot size")
    if inst_lot and lot and int(inst_lot) != int(lot):
        R.append(f"lot {int(lot)} ≠ exchange lot {int(inst_lot)}")
    if not T or not (sl < e < T[0]):
        R.append("plan order wrong (needs SL < entry < T1)")
    if T and any(b <= a for a, b in zip(T, T[1:])):
        R.append("targets not rising")
    w = e * (1 + CFG["entry_tol"])
    cst = costs(w, sl, lot or 1, c.get("exch"), c.get("spread_pct"))
    risk = (w - sl) * (lot or 1) + cst
    if risk > CFG["max_risk"]:
        R.append(f"planned risk ₹{risk:,.0f} > ₹{CFG['max_risk']:,} (worst entry ₹{w:.2f}, lot {int(lot or 0)}, costs ₹{cst:,.0f})")
    unit = max(w - sl, 1e-9)
    rr = [round((t - w) / unit, 2) for t in T[:3]]
    rr2 = rr[1] if len(rr) > 1 else (rr[0] if rr else None)
    if rr2 is None or rr2 < CFG["min_rr"]:
        R.append(f"R:R to T2 at worst entry {rr2 if rr2 is not None else '–'} < {CFG['min_rr']}")
    if c.get("spread_pct") is not None and float(c["spread_pct"]) > CFG["max_spread"]:
        R.append(f"spread {float(c['spread_pct']):.1f}% > {CFG['max_spread']}%")
    if c.get("expiry") and now is not None and str(c["expiry"])[:10] < str(now)[:10]:
        R.append("expiry already passed")
    if data_age is not None and data_age > CFG["stale_sec"]:
        R.append(f"live data stale ({int(data_age)} s)")
    return {"ok": not R, "risk": round(risk), "worst": round(w, 2), "costs": round(cst), "rr1": rr[0] if rr else None,
            "rr2": rr2, "rr3": rr[2] if len(rr) > 2 else None, "reasons": R}


# ───────────────────────────── Market Brain: regime ─────────────────────────────
REG_TXT = {"STRONG_BULL": "🟢 Strong bullish", "STRONG_BEAR": "🔴 Strong bearish", "SIDEWAYS": "↔ Sideways", "HIGH_VOL": "⚡ High volatility",
           "LOW_VOL": "😴 Low volatility", "REVERSAL": "🔄 Reversal", "CHOPPY": "🌀 Choppy", "UNKNOWN": "❔ not enough data"}
REG_PLAY = {
    "STRONG_BULL": "Money Machine · relative strength · trend pullback · Breakout CE",
    "STRONG_BEAR": "Breakdown PE · relative weakness · failed rally · bearish pullback",
    "SIDEWAYS": "VWAP mean reversion · failed-breakout trap · range reversal",
    "HIGH_VOL": "gamma acceleration · liquidity sweep · volatility expansion — strict spread / risk",
    "LOW_VOL": "VCP · Bollinger squeeze · compression — WATCH until expansion",
    "REVERSAL": "liquidity trap · gamma unwind · VWAP reclaim · CHOCH + retest",
    "CHOPPY": "no index calls — look for independent stock / sector moves",
    "UNKNOWN": "wait for data"}
FAMILY = [("REV", ("gamma unwind", "sweep", "silver bullet", "smc", "ict", "choch", "reversal", "footprint", "trap", "pre-breakout")),
          ("MR", ("vwap mean", "rsi", "fib", "mean reversion")),
          ("FLOW", ("oi", "order flow", "gamma", "gex", "volume", "big player", "news")),
          ("TREND", ("orb", "breakout", "breakdown", "momentum", "money machine", "movers", "strong break", "vcp", "pattern", "jackpot",
                     "profit machine", "all rounder", "dsk", "gu classic", "mannan"))]
FIT = {"TREND": ("STRONG_BULL", "STRONG_BEAR"), "MR": ("SIDEWAYS", "LOW_VOL"), "REV": ("REVERSAL", "HIGH_VOL"), "FLOW": ()}


def family(s):
    s = str(s).lower()
    for f, keys in FAMILY:
        if any(k in s for k in keys):
            return f
    return "TREND"


def _ema(x, n):
    k = 2 / (n + 1)
    out = [x[0]]
    for v in x[1:]:
        out.append(out[-1] + k * (v - out[-1]))
    return out


def _adx(h, l, c, n=14):
    if len(c) < n + 2:
        return None
    tr, pdm, ndm = [], [], []
    for i in range(1, len(c)):
        up, dn = h[i] - h[i - 1], l[i - 1] - l[i]
        pdm.append(up if up > dn and up > 0 else 0.0)
        ndm.append(dn if dn > up and dn > 0 else 0.0)
        tr.append(max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])))
    atr, p, m = _ema(tr, n), _ema(pdm, n), _ema(ndm, n)
    dx = [100 * abs(pp - mm) / (pp + mm) if (pp + mm) else 0 for pp, mm in zip([a / b * 100 if b else 0 for a, b in zip(p, atr)],
                                                                               [a / b * 100 if b else 0 for a, b in zip(m, atr)])]
    return _ema(dx, n)[-1]


def regime_raw(d5, breadth=None, crash=None):
    """d5 = NIFTY 5-min OHLC (several days, closed bars). → (code, side, facts)."""
    try:
        import pandas as pd
        if d5 is None or len(d5) < 60:
            return "UNKNOWN", None, {}
        m15 = d5.resample("15min", label="left", closed="left", origin="start_day", offset="15min").agg(
            {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
        c, h, l = list(m15["close"]), list(m15["high"]), list(m15["low"])
        e20 = _ema(c, 20)
        slope = (e20[-1] / e20[-5] - 1) * 100 if len(e20) > 5 else 0
        adx = _adx(h, l, c) or 0
        rng = (d5["high"] - d5["low"]) / d5["close"] * 100
        a_now = float(rng.tail(6).mean())
        hist = rng.rolling(6).mean().dropna()
        pct = float((hist < a_now).mean()) if len(hist) > 20 else 0.5
        day = d5[d5.index.date == d5.index[-1].date()]
        vw = float(((day["high"] + day["low"] + day["close"]) / 3).mean()) if len(day) else float(c[-1])
        px = float(d5["close"].iloc[-1])
        br = None
        if breadth and sum(breadth) > 0:
            br = breadth[0] / (breadth[0] + breadth[1])
        f = {"slope15": round(slope, 3), "adx15": round(adx, 1), "atr_pct_rank": round(pct, 2), "above_vwap": px > vw, "breadth_up": round(br, 2) if br is not None else None}
        lv = (crash or {}).get("level")
        if lv == "REVERSAL":
            return "REVERSAL", (crash or {}).get("side"), f
        if lv == "ALERT" or pct >= 0.85:
            sd = (crash or {}).get("side") or ("UP" if slope > 0 else "DOWN")
            return "HIGH_VOL", sd, f
        if adx >= 25 and slope > 0.05 and px > vw and (br is None or br >= 0.5):
            return "STRONG_BULL", "UP", f
        if adx >= 25 and slope < -0.05 and px < vw and (br is None or br <= 0.5):
            return "STRONG_BEAR", "DOWN", f
        if pct <= 0.2:
            return "LOW_VOL", None, f
        if adx < 18:
            return "SIDEWAYS", None, f
        return "CHOPPY", None, f
    except Exception:
        return "UNKNOWN", None, {}


def regime(d5, state, breadth=None, crash=None):
    """hysteresis: a new regime must be seen CFG['hyst'] checks in a row (crash ALERT / REVERSAL switch at once)."""
    code, side, f = regime_raw(d5, breadth, crash)
    cur = state.get("code")
    if code == cur or cur is None or code in ("REVERSAL", "HIGH_VOL") and (crash or {}).get("level") in ("ALERT", "REVERSAL"):
        state.update(code=code, side=side, cand=None, n=0)
    else:
        if state.get("cand") == code:
            state["n"] = state.get("n", 0) + 1
        else:
            state.update(cand=code, n=1)
        if state["n"] >= CFG["hyst"]:
            state.update(code=code, side=side, cand=None, n=0)
    return {"code": state["code"], "txt": REG_TXT.get(state["code"], state["code"]), "side": state.get("side"), "facts": f,
            "raw": code, "pending": state.get("cand"), "play": REG_PLAY.get(state["code"], "")}


# ───────────────────────────── Learning Brain: strategy table ─────────────────────────────
def _closed(c):
    return c.get("pnl_lot") is not None and c.get("status") not in OPEN_ST + ("VOID",) and c.get("status") is not None and c.get("kind") != "PICK"


def stats(rows):
    """rows sorted oldest → newest (closed). net after costs."""
    if not rows:
        return {"n": 0}
    nets = [net_pnl(c) or 0.0 for c in rows]
    gw = sum(x for x in nets if x > 0)
    gl = -sum(x for x in nets if x <= 0)
    Rs = []
    for c, x in zip(rows, nets):
        try:
            rk = (float(c["entry"]) - float(c.get("sl0") or c["sl"])) * float(c.get("lot") or 1)
            Rs.append(x / rk if rk > 0 else 0)
        except Exception:
            pass
    eq, pk, dd, st, mst = 0, 0, 0, 0, 0
    for x in nets:
        eq += x
        pk = max(pk, eq)
        dd = min(dd, eq - pk)
        st = st + 1 if x <= 0 else 0
        mst = max(mst, st)
    return {"n": len(rows), "win": round(sum(1 for x in nets if x > 0) / len(nets) * 100), "net": round(sum(nets)),
            "gross": round(sum(float(c["pnl_lot"]) for c in rows)), "pf": round(gw / gl, 2) if gl else (99 if gw else 0),
            "exp": round(sum(nets) / len(nets)), "avg_r": round(sum(Rs) / len(Rs), 2) if Rs else None, "dd": round(dd), "max_l_streak": mst,
            "avg_win": round(gw / max(1, sum(1 for x in nets if x > 0))), "avg_loss": round(-gl / max(1, sum(1 for x in nets if x <= 0)))}


def strategy_table(calls, today, days=30):
    import datetime as dt
    d0 = str((dt.date.fromisoformat(str(today)[:10]) - dt.timedelta(days=days)))
    by = defaultdict(list)
    for c in calls:
        if _closed(c) and c.get("date", "") >= d0:
            by[sid(c)].append(c)
    out = {}
    for k, v in by.items():
        v.sort(key=lambda c: (c.get("date", ""), c.get("time", "")))
        out[k] = {"id": k, "seg": k.split(":")[0], "family": family(k), "all": stats(v), "l10": stats(v[-10:]), "l30": stats(v[-30:]),
                  "l50": stats(v[-50:])}
        a = out[k]["all"]
        out[k]["qualified"] = a["n"] >= CFG["q_n"] and a["pf"] >= CFG["q_pf"] and a["exp"] > 0
        out[k]["why"] = (f"qualified: {a['n']} closed · PF {a['pf']} · {a['exp']:+,} ₹/call after costs" if out[k]["qualified"] else
                         f"not qualified: {a['n']} closed (need {CFG['q_n']}) · PF {a['pf']} (need {CFG['q_pf']}) · {a['exp']:+,} ₹/call after costs")
    return out


# ───────────────────────────── 100-point master score ─────────────────────────────
def master_score(c, ctx):
    """Market dir 15 · MTF/regime fit 15 · price action 15 · volume 10 · OI 10 · VWAP 10 · R:R 10 · liquidity 10 · record 5.
    Parts we cannot measure for this call are LEFT OUT and the score is normalised over what was measured (shown)."""
    P = []
    sg, side = seg(c), c.get("side")
    md = (ctx.get("md") or {}).get("side")
    if sg == "MCX":
        tr = (c.get("feat") or {}).get("trend")
        P.append(("Market direction", 15, 15 if tr == "with" else 5 if tr else None, "commodity own trend " + str(tr or "n/a")))
    else:
        P.append(("Market direction", 15, 15 if md == side else 7 if md is None else 0, f"today {md or 'MIXED'} vs {side}"))
    rg = (ctx.get("regime") or {}).get("code")
    fam = family(sid(c))
    if rg in (None, "UNKNOWN"):
        v = None
    elif rg == "CHOPPY":
        v = 0 if sg == "INDEX" else 8
    elif fam == "FLOW":
        v = 10
    elif rg in FIT[fam]:
        v = 15 if not (rg in ("STRONG_BULL", "STRONG_BEAR") and ((rg == "STRONG_BULL") != (side == "CE"))) else 0
    else:
        v = 3
    P.append(("Regime / timeframe fit", 15, v, f"{fam} strategy in {rg}"))
    g = c.get("grade")
    P.append(("Price action / quality", 15, {"A": 15, "B": 10, "C": 4}.get(g), f"grade {g or 'n/a'}"))
    vr = c.get("vol_ratio")
    P.append(("Volume", 10, None if vr is None else 10 if vr >= 1.5 else 6 if vr >= 1.2 else 2, f"{vr}× avg" if vr else "not measured"))
    fl = [a for a in ((c.get("desk") or {}).get("agents") or []) if "Flow" in str(a.get("name"))]
    if fl and "no volume" not in str(fl[0].get("why")) and "no data" not in str(fl[0].get("why")):
        P.append(("OI / flow", 10, 10 if fl[0].get("ok") else 0, fl[0].get("why")))
    else:
        P.append(("OI / flow", 10, None, "not measured"))
    vw = c.get("vwap_ok")
    P.append(("VWAP", 10, None if vw is None else 10 if vw else 0, "above/below VWAP" if vw is not None else "not measured"))
    g_ = ctx.get("gate") or {}
    rr2 = g_.get("rr2")
    P.append(("Risk : reward", 10, 0 if rr2 is None else 10 if rr2 >= 2 else 7 if rr2 >= 1.5 else 0, f"T2 1:{rr2}"))
    sp = c.get("spread_pct")
    P.append(("Option liquidity", 10, None if sp is None else 10 if sp <= 1 else 6 if sp <= 3 else 0, f"spread {sp}%" if sp is not None else "not measured"))
    st = ctx.get("strat") or {}
    a = (st.get("all") or {})
    P.append(("Strategy record", 5, None if not a.get("n") else 5 if a.get("pf", 0) >= 1.5 else 3 if a.get("pf", 0) >= 1.2 else 0,
              f"PF {a.get('pf')} · {a.get('n')} calls" if a.get("n") else "no record"))
    got = sum(p[2] for p in P if p[2] is not None)
    mx = sum(p[1] for p in P if p[2] is not None)
    sc = round(got / mx * 100) if mx else 0
    band = "ELITE" if sc >= CFG["score_elite"] else "YELLOW-ELIGIBLE" if sc >= CFG["score_yellow"] else "WATCH" if sc >= CFG["score_watch"] else "REJECT"
    return {"score": sc, "band": band, "measured": mx, "parts": [{"k": p[0], "max": p[1], "got": p[2], "why": p[3]} for p in P]}


# ───────────────────────────── Chief decision ─────────────────────────────
def _age_min(c, now):
    try:
        import pandas as pd
        return (pd.Timestamp(now).tz_localize(None) - pd.Timestamp(f"{c['date']} {str(c.get('time'))[:5]}")).total_seconds() / 60
    except Exception:
        return 999


def protection(acts, calls_by_id):
    """daily protection on ACTIONABLE (chief-approved) calls only."""
    taken = [calls_by_id.get(a["id"]) or a for a in acts]
    opn = sum(1 for c in taken if c.get("status") in OPEN_ST or c.get("status") is None)
    plan_loss = sum(float(a.get("risk") or 0) for a, c in zip(acts, taken) if c.get("status") in OPEN_ST or c.get("status") is None)
    real = sum(float(c.get("pnl_lot") or 0) for c in taken if c.get("status") not in OPEN_ST and c.get("pnl_lot") is not None)
    streak = 0
    for c in reversed([c for c in taken if c.get("status") not in OPEN_ST and c.get("status")]):
        if "SL" in str(c.get("status")) and "TRAIL" not in str(c.get("status")):
            streak += 1
        else:
            break
    R = []
    if len(acts) >= CFG["day_trades"]:
        R.append(f"{len(acts)}/{CFG['day_trades']} trades used today")
    if opn >= CFG["open_max"]:
        R.append(f"{opn} position open (max {CFG['open_max']}) — close it first")
    if real - plan_loss <= -CFG["day_loss"]:
        R.append(f"day loss limit: realised ₹{real:,.0f} + open risk ₹{plan_loss:,.0f} ≥ ₹{CFG['day_loss']:,}")
    if streak >= CFG["sl_streak"]:
        R.append(f"{streak} SL in a row — stop for today")
    return {"ok": not R, "reasons": R, "trades": len(acts), "open": opn, "realised": round(real), "open_risk": round(plan_loss), "sl_streak": streak}


def decide(today_calls, acts, ctx, now, calls_by_id):
    """today's calls → candidates with gate / score / verdict. Returns (cands, new_actionable_or_None, prot)."""
    prot = protection(acts, calls_by_id)
    ST = ctx.get("table") or {}
    taken = {a["id"] for a in acts}
    cands = []
    for c in today_calls:
        if c.get("kind") == "PICK" or c.get("status") not in OPEN_ST:
            continue
        age = _age_min(c, now)
        if age > 60:
            continue
        g = risk_gate(c, now, ctx.get("data_age"))
        st = ST.get(sid(c)) or {}
        sc = master_score(c, {**ctx, "gate": g, "strat": st})
        R = list(g["reasons"])
        try:
            run = (float(c.get("ltp") or c["entry"]) / float(c["entry"]) - 1) * 100
        except Exception:
            run = 0
        if age > CFG["fresh_min"]:
            R.append(f"late — {int(age)} min old")
        if run > CFG["entry_tol"] * 100:
            R.append(f"premium already {run:+.1f}% over entry (allowed +{CFG['entry_tol'] * 100:.0f}%)")
        if not st.get("qualified"):
            R.append(st.get("why") or "strategy has no record yet — paper only")
        thr = CFG["score_qual"] if st.get("qualified") else CFG["score_yellow"]
        if sc["score"] < thr:
            R.append(f"score {sc['score']} < {thr} ({sc['band']})")
        if c.get("shadow"):
            R.append("hidden by the module filter (shadow)")
        if seg(c) == "INDEX" and (ctx.get("regime") or {}).get("code") == "CHOPPY":
            R.append("choppy index — no index calls")
        if c.get("side") == "CE" and any(x.get("side") == "PE" and x.get("symbol") == c.get("symbol") for x in acts) or \
                c.get("side") == "PE" and any(x.get("side") == "CE" and x.get("symbol") == c.get("symbol") for x in acts):
            R.append("opposite side already taken on this symbol")
        opp = [x for x in today_calls if x.get("symbol") == c.get("symbol") and x.get("side") not in (None, c.get("side")) and x.get("status") in OPEN_ST
               and x.get("kind") != "PICK" and abs(_age_min(x, now) - age) <= 30]
        if opp:
            R.append(f"conflict: {len(opp)} open call(s) on the other side ({', '.join(sorted({str(x.get('source_label') or x.get('source')) for x in opp})[:2])})")
        if c["id"] in taken:
            R = []
        cands.append({"id": c["id"], "symbol": c.get("symbol"), "strike": c.get("strike"), "side": c.get("side"), "seg": seg(c), "sid": sid(c),
                      "source": c.get("source_label") or c.get("source"), "time": c.get("time"), "entry": c.get("entry"), "sl": c.get("sl"),
                      "targets": c.get("targets"), "ltp": c.get("ltp"), "lot": c.get("lot"), "token": c.get("token"), "exch": c.get("exch"),
                      "expiry": c.get("expiry"), "contract": c.get("contract"), "gate": g, "score": sc, "reasons": R, "taken": c["id"] in taken,
                      "ok": not R, "strat": {k: st.get(k) for k in ("qualified", "why")} | {"all": st.get("all")}})
    # consolidate: one per symbol + side (best score), independent evidence = number of DIFFERENT stable ids agreeing
    best = {}
    for x in cands:
        k = (x["symbol"], x["side"])
        best.setdefault(k, []).append(x)
    out = []
    for k, v in best.items():
        v.sort(key=lambda x: (not x["ok"], -x["score"]["score"]))
        top = dict(v[0])
        top["agree"] = sorted({x["sid"] for x in v})
        out.append(top)
    out.sort(key=lambda x: (not x["taken"], not x["ok"], -x["score"]["score"]))
    new = None
    if prot["ok"] and not ctx.get("fail_closed"):
        for x in out:
            if x["ok"] and not x["taken"]:
                new = x
                break
    return out, new, prot


# ───────────────────────────── champion vs challenger ─────────────────────────────
def _ch_v3(c):
    g = risk_gate(c)
    return g["ok"]


def _ch_mcx(c):
    g = risk_gate(c)
    return g["ok"] and (c.get("feat") or {}).get("trend") != "against" and str(c.get("time", "")) < "21:00"


CHALLENGERS = [
    {"id": "mcx:mcx momentum breakout@v2", "champion": "mcx:mcx momentum breakout", "name": "Volatility-adjusted MCX Momentum V2",
     "rule": "same signals · worst-entry risk incl. costs ≤ ₹2,500 (oversized ZINC / COPPER lots rejected, SL never tightened to fit) · R:R ≥ 1.5 to T2 · not against its trend · before 9 PM",
     "f": _ch_mcx},
]
for _ch in ("mcx:ict silver bullet", "stk:footprint", "idx:footprint", "stk:volume+oi", "idx:gamma v3 gex", "idx:gamma squeeze", "idx:cqsmc pro",
            "idx:mannan gamma unwind", "stk:dsk", "stk:breakout/breakdown", "idx:oi footprint", "stk:2k profit machine", "idx:order flow + profile",
            "idx:index oi", "stk:5-min orb", "idx:vwap mean reversion", "stk:smc/ict sniper", "stk:mannan stock options", "stk:goki mannan jackpot",
            "mcx:mannan commodity", "mcx:cqsmc pro", "mcx:order flow + profile"):
    CHALLENGERS.append({"id": _ch + "@v3gate", "champion": _ch, "name": "V3 risk-gated",
                        "rule": "same signals · universal ₹2,500 worst-entry risk incl. costs · R:R ≥ 1.5 to T2 · valid plan / spread / expiry", "f": _ch_v3})


def challenger_report(calls, approved=None):
    approved = approved or {}
    by = defaultdict(list)
    for c in calls:
        if _closed(c):
            by[sid(c)].append(c)
    out = []
    for ch in CHALLENGERS:
        base = sorted(by.get(ch["champion"], []), key=lambda c: (c.get("date", ""), c.get("time", "")))
        if not base:
            continue
        flt = [c for c in base if ch["f"](c)]
        rep = lambda L: stats([c for c in L if c.get("date", "") < CFG["v3_start"]])
        fwd = lambda L: stats([c for c in L if c.get("date", "") >= CFG["v3_start"]])
        F = fwd(flt)
        ready = F.get("n", 0) >= 50 and F.get("pf", 0) >= 1.5 and F.get("exp", 0) > 0
        out.append({"id": ch["id"], "champion": ch["champion"], "name": ch["name"], "rule": ch["rule"],
                    "champ_replay": rep(base), "chal_replay": rep(flt), "champ_fwd": fwd(base), "chal_fwd": F,
                    "status": "APPROVED (human)" if approved.get(ch["id"]) else "READY FOR REVIEW" if ready else "SHADOW TEST",
                    "need": "≥ 50 forward trades · PF ≥ 1.5 · positive expectancy after costs · human approval"})
    out.sort(key=lambda r: (r["champ_replay"].get("net", 0)))
    return out


# ───────────────────────────── realistic audit ─────────────────────────────
def audit(calls, yellow_ids=(), chief_ids=(), d0="2026-11-05"):
    C = [c for c in calls if _closed(c) and c.get("date", "") >= d0]
    C.sort(key=lambda c: (c.get("date", ""), c.get("time", "")))
    groups = {"All scanner calls": C, "Shown on screen": [c for c in C if not c.get("shadow")], "Hidden (shadow)": [c for c in C if c.get("shadow")],
              "🟡 Yellow": [c for c in C if c["id"] in set(yellow_ids)], "🧭 V3 Chief actionable": [c for c in C if c["id"] in set(chief_ids)],
              "Replay: V3 risk gate only": [c for c in C if risk_gate(c)["ok"]]}
    G = {k: stats(v) for k, v in groups.items()}
    segs = {s: stats([c for c in C if seg(c) == s]) for s in ("INDEX", "STOCK", "MCX")}
    gap = []
    for c in C:
        try:
            sl, ex = float(c.get("sl0") or c["sl"]), float(c.get("exit"))
        except Exception:
            continue
        if "SL" in str(c.get("status")) and ex < sl * 0.97:
            gap.append({"date": c["date"], "symbol": c["symbol"], "source": sid(c), "sl": sl, "exit": ex, "extra": round((sl - ex) * float(c.get("lot") or 1))})
    seen, dup = {}, 0
    for c in C:
        k = (c["date"], c["symbol"], c["side"])
        dup += 1 if k in seen else 0
        seen[k] = 1
    days = defaultdict(lambda: [0.0, 0.0])
    for c in C:
        days[c["date"]][0] += float(c["pnl_lot"])
        days[c["date"]][1] += net_pnl(c) or 0
    over = [c for c in C if (risk_gate(c).get("risk") or 0) > CFG["max_risk"]]
    return {"groups": G, "segs": segs, "gap": {"n": len(gap), "extra": round(sum(x["extra"] for x in gap)), "worst": sorted(gap, key=lambda x: -x["extra"])[:8]},
            "dups": dup, "days": [{"date": k, "gross": round(v[0]), "net": round(v[1])} for k, v in sorted(days.items())],
            "oversize": {"n": len(over), "gross": round(sum(float(c["pnl_lot"]) for c in over))},
            "note": "1 lot per call · P&L is simulated from tracked LTP, NOT broker fills · costs = estimate (brokerage, STT/CTT, exchange, GST, stamp, half-spread each side, 1 % if spread unknown)"}
