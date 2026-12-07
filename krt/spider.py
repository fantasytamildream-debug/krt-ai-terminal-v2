"""🕸 KRT SPIDER WEB AI — personal Tamil trading assistant for மனன் + one master layer over every module.

What it really is (no magic): a deterministic Python layer that
  1. REGISTRY   — lists every module of the terminal (strategies, scanners, agents, boxes, engines) with a standard signal interface:
                  {src, family, symbol, side, seg, time, kind (call / watch / alert / holding), evidence[], record}. New strategies that write
                  calls into the store are discovered automatically (stable id from krt.chief.sid).
  2. CONSENSUS  — groups signals by instrument + direction + 30-min window, counts INDEPENDENT evidence families (two strategies that both use
                  VWAP count once), conflicting signals (other side, same window) reduce the score or reject.
  3. SCORE      — 100 points: regime 15 · price action 15 · strategy record 15 · multi-timeframe 10 · sector / RS 10 · volume & OI 10 ·
                  premium & liquidity 10 · risk-reward 10 · entry timing 5 — only measured parts count (normalised). A score is NOT a win %.
                  The Risk Guardian (krt.chief.risk_gate + daily protection) overrides everything; auto-execution stays OFF.
  4. LISTS      — TOP CE · TOP PE · EARLY BREAKOUT RADAR · REVERSAL RADAR · INSTITUTIONAL-ACTIVITY RADAR (proxies, labelled) · HOLDING ·
                  JACKPOT WATCHLIST · GLOBAL EVENT WATCHLIST (official dates only, with source).
  5. TAMIL      — proactive messages on real STATE CHANGES only (cool-down, no repeats) + rule-based answers to "ஸ்பைடர், …" questions,
                  every sentence built from the live numbers.
  6. SKILLS     — a version-controlled registry of the trading skills that are actually implemented in code (counted honestly against
                  the 1,000 target — nothing invented to fill the number).
"""
import re
import time
from collections import defaultdict

OWNER = "மனன்"

# ─────────────────────────── 20 specialist engines → what actually powers each ───────────────────────────
ENGINES = [
    ("Market Brain", "chief.regime + Market Brain (123 days of 5-min) + crash radar + direction", "LIVE"),
    ("Universal F&O Hunter", "full market scan (all F&O stocks) + Top movers + World Top", "LIVE"),
    ("Momentum Hunter", "Rising now · Big moves · Top movers", "LIVE"),
    ("Sector Rotation Brain", "sector % from the full scan (Money Machine) · leader / laggard change", "LIVE"),
    ("Breakout Hunter", "Breakout CE / Breakdown PE · ORB · 📐 daily patterns · 📏 PA levels", "LIVE"),
    ("Reversal Hunter", "crash REVERSAL · sweep / CHOCH · Gamma unwind · failed breakout", "LIVE"),
    ("Smart Money Brain", "SMC/ICT Sniper · Sweep+CHOCH+FVG · 📏 liquidity sweeps", "LIVE"),
    ("Institutional Order Flow Brain", "🐋 big-player candles · futures OI flow · OI footprint — PROXIES (no bid/ask trade tape from Angel)", "PROXY"),
    ("Technical Analysis Brain", "chart room: EMA / RSI / MACD / ADX / VWAP / volume profile", "LIVE"),
    ("Pattern Recognition Brain", "📐 Cup & Handle · range box · trend resistance · chart pattern module", "LIVE"),
    ("Fibonacci Intelligence", "chart room golden zone / extensions", "LIVE"),
    ("Options Selection Brain", "fit_option / hold_option — strike, expiry, lot, spread, 1-lot risk", "LIVE"),
    ("Gamma Intelligence", "Gamma V3 GEX · Gamma blast — GEX is an ESTIMATE (dealer positions assumed)", "PROXY"),
    ("Global Event Brain", "official calendar: FOMC · US CPI / PPI / jobs · RBI MPC (dates with source)", "LIVE"),
    ("News Intelligence", "News Radar headlines + results diary (source + time shown)", "LIVE"),
    ("Adaptive Strategy Selector", "regime → strategy families (krt.chief FIT map)", "LIVE"),
    ("Independent Risk Guardian", "krt.chief.risk_gate + daily protection — cannot be overridden", "LIVE"),
    ("Entry Sniper", "⚡ LIVE / ⏳ WAIT / ⛔ LATE entry state · worst entry +2 %", "LIVE"),
    ("Exit Master", "T1 / T2 / trail / SL tracking per call — exit-rule experiments still to do", "PARTIAL"),
    ("Continuous Learning Brain", "strategy table after costs · champion vs challenger (human approval)", "LIVE"),
]

# ─────────────────────────── official event calendar (IST) ───────────────────────────
EVENTS = [
    # (IST date-time, name, sectors, source)
    ("2026-12-10 00:30", "US FOMC decision (Dec 8–9)", "IT · Banks · Metals · Gold", "federalreserve.gov FOMC calendar"),
    ("2026-12-10 19:00", "US CPI (Nov)", "IT · Banks · Metals · Gold", "bls.gov CPI schedule"),
    ("2026-12-18 17:00", "RBI MPC minutes", "Banks · NBFC · Auto · Realty", "rbi.org.in press release 2026-27/1638"),
    ("2027-01-08 19:00", "US jobs report (Dec)", "IT · Metals · Gold", "bls.gov 2027 schedule"),
    ("2027-01-13 19:00", "US CPI (Dec)", "IT · Banks · Metals · Gold", "bls.gov CPI schedule"),
    ("2027-01-14 19:00", "US PPI (Dec)", "IT · Metals", "bls.gov 2027 schedule"),
    ("2027-01-28 00:30", "US FOMC decision (Jan 26–27)", "IT · Banks · Metals · Gold", "federalreserve.gov (12 Nov 2026 release)"),
    ("2027-02-05 10:00", "RBI MPC decision (Feb 3–5)", "Banks · NBFC · Auto · Realty", "rbi.org.in MPC schedule 2026-27"),
    ("2027-02-11 19:00", "US CPI (Jan)", "IT · Banks · Metals · Gold", "bls.gov CPI schedule"),
    ("2027-03-10 18:00", "US CPI (Feb)", "IT · Banks · Metals · Gold", "bls.gov CPI schedule"),
    ("2027-03-17 23:30", "US FOMC decision (Mar 16–17)", "IT · Banks · Metals · Gold", "federalreserve.gov (12 Nov 2026 release)"),
]
EVENT_NOTE = "dates from the official calendars (Fed, BLS, RBI) as published; check the source before trading — schedules can change"

EVID = {  # evidence family per strategy keyword — strategies that share an input count ONCE
    "structure": ("pattern", "breakout", "breakdown", "orb", "strong break", "smc", "ict", "choch", "sweep", "silver bullet", "dsk", "pa level", "strategy 4"),
    "flow": ("oi", "order flow", "footprint", "volume+oi", "big player", "gamma", "gex", "flow"),
    "momentum": ("momentum", "movers", "rising", "money machine", "jackpot", "profit machine", "all rounder", "big move"),
    "meanrev": ("vwap mean", "rsi", "fib", "mean reversion", "gamma unwind"),
    "news": ("news",),
    "trend": ("trend", "pullback", "holding", "vcp", "cup", "box"),
}


def evid_family(src):
    s = str(src).lower()
    for f, keys in EVID.items():
        if any(k in s for k in keys):
            return f
    return "other"


def _now_hm(now):
    return now.strftime("%H:%M")


# ─────────────────────────── consensus + score ───────────────────────────
def consensus(signals, chief_cands, regime, md, sectors, sector_of, table):
    """signals: [{symbol, side, seg, src, time, kind, entry, sl, targets, ...}] → ranked candidates."""
    from . import chief as CH
    G = defaultdict(list)
    for s in signals:
        if not s.get("symbol") or s.get("side") not in ("CE", "PE"):
            continue
        G[(s["symbol"], s["side"])].append(s)
    cmap = {(c["symbol"], c["side"]): c for c in chief_cands or []}
    out = []
    for (sym, side), v in G.items():
        fams = sorted({evid_family(x["src"]) for x in v})
        opp = G.get((sym, "PE" if side == "CE" else "CE"), [])
        ch = cmap.get((sym, side))
        seg = v[0].get("seg") or ("MCX" if v[0].get("exch") == "MCX" else "STOCK")
        parts = []
        rg = (regime or {}).get("code")
        fam = CH.family(v[0]["src"])
        if rg in (None, "UNKNOWN"):
            parts.append(("Market regime", 15, None, "regime not known yet"))
        else:
            fit = rg in CH.FIT.get(fam, ()) or fam == "FLOW"
            if rg in ("STRONG_BULL", "STRONG_BEAR"):
                fit = fit and ((rg == "STRONG_BULL") == (side == "CE"))
            parts.append(("Market regime", 15, 15 if fit else 4 if rg not in ("CHOPPY",) else (0 if seg == "INDEX" else 6), f"{rg} · {fam}"))
        st = set(x.get("status") for x in v)
        g = ch["gate"] if ch else None
        pa = "structure" in fams or any(x.get("grade") == "A" for x in v)
        parts.append(("Price action / structure", 15, 15 if pa else 6, "structure signal present" if pa else "no structure signal"))
        rec = [table.get(CH.sid({"source": x["src"], "symbol": sym, "exch": x.get("exch")})) for x in v]
        rec = [r for r in rec if r and r.get("all", {}).get("n")]
        if rec:
            best = max(rec, key=lambda r: r["all"]["pf"])
            a = best["all"]
            parts.append(("Strategy record", 15, 15 if a["pf"] >= 1.5 and a["exp"] > 0 else 9 if a["pf"] >= 1.2 else 3 if a["pf"] >= 1 else 0,
                          f"{best['id']}: {a['n']} closed · PF {a['pf']} · {a['exp']:+,} ₹/call after costs"))
        else:
            parts.append(("Strategy record", 15, None, "no closed record"))
        mtf = [x for x in v if x.get("trend") in ("with", "against")]
        parts.append(("Multi-timeframe", 10, None if not mtf else 10 if all(x["trend"] == "with" for x in mtf) else 2,
                      "with the bigger trend" if mtf and all(x["trend"] == "with" for x in mtf) else "trend data n/a" if not mtf else "against the bigger trend"))
        sec = (sector_of or {}).get(sym)
        if sec and sectors:
            srt = sorted(sectors.items(), key=lambda kv: -kv[1])
            rk = [k for k, _ in srt].index(sec) if sec in sectors else None
            good = rk is not None and ((side == "CE" and rk < 3) or (side == "PE" and rk >= len(srt) - 3))
            parts.append(("Sector / RS", 10, 10 if good else 3, f"{sec} {sectors.get(sec, 0):+.1f}% (rank {rk + 1 if rk is not None else '–'}/{len(srt)})"))
        else:
            parts.append(("Sector / RS", 10, None, "index / commodity or sector n/a"))
        vo = "flow" in fams or any((x.get("vol_ratio") or 0) >= 1.5 for x in v)
        parts.append(("Volume & OI", 10, 10 if vo else 3, "volume / OI flow confirms" if vo else "no volume / OI confirmation"))
        sp = next((x.get("spread_pct") for x in v if x.get("spread_pct") is not None), None)
        parts.append(("Premium & liquidity", 10, None if sp is None else 10 if sp <= 1 else 6 if sp <= 3 else 0, f"spread {sp}%" if sp is not None else "spread n/a"))
        parts.append(("Risk : reward", 10, None if not g else 10 if (g.get("rr2") or 0) >= 2 else 7 if (g.get("rr2") or 0) >= 1.5 else 0,
                      f"T2 1:{g.get('rr2')} at worst entry" if g else "no tradable option plan"))
        es = (ch or {}).get("reasons") or []
        late = any("late" in r or "over entry" in r for r in es)
        parts.append(("Entry timing", 5, None if not ch else 0 if late else 5, "late / chased" if late else "fresh" if ch else "n/a"))
        got = sum(p[2] for p in parts if p[2] is not None)
        mx = sum(p[1] for p in parts if p[2] is not None)
        sc = round(got / mx * 100) if mx else 0
        caps = []
        if len(fams) < 2:
            sc = min(sc, 89)
            caps.append("only 1 independent evidence family — needs a 2nd confirmation for 90+")
        if mx < 60:
            sc = min(sc, 85)
            caps.append(f"only {mx}/100 of the score could be measured")
        conflict = [x["src"] for x in opp]
        if conflict:
            sc = max(0, sc - 10 * min(3, len({evid_family(x) for x in conflict})))
        band = "ELITE" if sc >= 95 else "HIGH QUALITY" if sc >= 90 else "WAIT FOR CONFIRMATION" if sc >= 80 else "EARLY RADAR" if sc >= 70 else "REJECT"
        guard = (g or {}).get("ok", False)
        reasons = list((ch or {}).get("reasons") or [])
        if not ch:
            reasons.append("no tradable option plan from a strategy yet (watch / alert only)")
        reasons += caps
        if conflict:
            reasons.append(f"conflict: {len(conflict)} signal(s) on the other side — {', '.join(sorted(set(conflict))[:3])}")
        top = max(v, key=lambda x: str(x.get("time") or ""))
        out.append({"symbol": sym, "side": side, "seg": seg, "srcs": sorted({x["src"] for x in v}), "families": fams, "n_indep": len(fams),
                    "conflict": sorted(set(conflict)), "score": sc, "band": band, "parts": [{"k": p[0], "max": p[1], "got": p[2], "why": p[3]} for p in parts],
                    "guard_ok": guard, "actionable": bool(ch and ch.get("ok")), "reasons": reasons[:5], "time": top.get("time"),
                    "kinds": sorted({x.get("kind") for x in v}), "plan": ({k: ch.get(k) for k in ("strike", "entry", "sl", "targets", "lot", "expiry", "token", "exch", "contract", "ltp")}
                                                                        if ch else None), "gate": g, "record": (rec and max(rec, key=lambda r: r["all"]["pf"])["all"]) or None})
    out.sort(key=lambda c: (not c["actionable"], -c["score"]))
    return out


# ─────────────────────────── proactive Tamil messages (state changes only) ───────────────────────────
def _msg(kind, text, level="info", key=None):
    return {"kind": kind, "text": text, "level": level, "key": key or kind}


def proactive(prev, cur, now):
    """prev / cur: small state dicts. Returns new messages (only for real transitions)."""
    M = []
    hm = _now_hm(now)
    o = OWNER
    if cur.get("session") == "open" and prev.get("session") != "open" and "09:14" <= hm <= "09:40":
        M.append(_msg("open", f"குட் மார்னிங் {o}. Market திறந்திருக்கு — NIFTY {cur.get('nifty_pct', 0):+.2f}%. Strong sectors, முக்கிய levels பாத்துட்டு இருக்கேன். முதல் 15 நிமிஷம் அவசரப்பட வேண்டாம்.", "info", "open|" + str(now.date())))
    rg, prg = cur.get("regime"), prev.get("regime")
    if rg and prg and rg != prg and rg != "UNKNOWN":
        txt = {"STRONG_BULL": f"{o}, market-ல buying momentum அதிகரிக்குது ({cur.get('regime_txt')}). Strong CE candidates shortlist பண்றேன் — confirmation இல்லாம entry வேண்டாம்.",
               "STRONG_BEAR": f"{o}, market selling pressure அதிகரிக்குது. Fresh CE entry இப்ப வேண்டாம். PE setups monitor பண்ணிட்டு இருக்கேன்.",
               "SIDEWAYS": f"{o}, NIFTY sideways-ல இருக்கு. Index-ல force பண்ண வேண்டாம்; range edges-ல மட்டும், இல்லைன்னா தனி stocks பார்க்கலாம்.",
               "CHOPPY": f"{o}, இன்னைக்கு market choppy-ஆ இருக்கு. Index calls வேண்டாம். Quality setup வந்தா மட்டும் சொல்றேன் — capital protect பண்ணலாம்.",
               "HIGH_VOL": f"{o}, volatility திடீர்னு அதிகமாயிருக்கு. SL கண்டிப்பா வெச்சுக்கோங்க, size 1 lot தான்.",
               "LOW_VOL": f"{o}, market ரொம்ப அமைதியா இருக்கு (low volatility). Breakout வர்ற வரைக்கும் watch மட்டும்.",
               "REVERSAL": f"{o}, market direction மாறுற மாதிரி தெரியுது. Existing positions-ஐ மறுபடியும் check பண்ணுங்க."}.get(rg)
        if txt:
            M.append(_msg("regime", txt, "important", f"regime|{rg}|{now.date()}"))
    cl, pcl = cur.get("crash"), prev.get("crash")
    if cl != pcl and cl:
        lv, sd = cl.split("|") if "|" in cl else (cl, "")
        if lv == "ALERT" and sd == "DOWN":
            M.append(_msg("crash", f"{o}, multiple supports break ஆகுது, selling pressure வேகமா அதிகரிக்குது. CE positions risk-ஐ இப்பவே check பண்ணுங்க.", "critical", f"crash|{cl}|{now.date()}"))
        elif lv == "ALERT" and sd == "UP":
            M.append(_msg("crash", f"{o}, பெரிய buying move நடக்குது. PE positions இருந்தா கவனம். Chase பண்ணாம pullback-ல தான் CE.", "critical", f"crash|{cl}|{now.date()}"))
        elif lv == "REVERSAL":
            M.append(_msg("crash", f"{o}, reversal ஆகுற மாதிரி தெரியுது ({'கீழிருந்து ஏறுது' if sd == 'UP' else 'மேலிருந்து இறங்குது'}). பழைய direction positions-ல profit protect பண்ணுங்க.", "important", f"crash|{cl}|{now.date()}"))
        elif lv == "WATCH" and sd == "DOWN" and (cur.get("nifty_pct") or 0) > 0.2:
            M.append(_msg("crash", f"{o}, recent highs-ல selling pressure தெரியுது — profit booking ஆரம்பிக்கிற மாதிரி இருக்கு. Fresh CE-க்கு முன்னாடி confirmation wait பண்ணுங்க.", "important", f"crash|{cl}|{now.date()}"))
    sl, psl = cur.get("sec_lead"), prev.get("sec_lead")
    if sl and psl and sl != psl and cur.get("session") == "open":
        M.append(_msg("sector", f"{o}, sector rotation: இப்ப {sl[0]} strong ({sl[1]:+.1f}%), {cur.get('sec_lag', ['?', 0])[0]} weak ({cur.get('sec_lag', ['?', 0])[1]:+.1f}%). {sl[0]} stocks monitor பண்ணலாம்.", "info", f"sector|{sl[0]}|{now.date()}"))
    for a in cur.get("acts") or []:
        k = a["id"]
        pa = (prev.get("acts_st") or {}).get(k)
        st = a.get("status") or "OPEN"
        if pa is None:
            M.append(_msg("call", f"{o}, இந்த setup risk check pass ஆயிருக்கு: {a['symbol']} {a.get('strike')} {a['side']} · entry ₹{a.get('entry')} · SL ₹{a.get('sl')} · ஒரு lot planned risk ₹{a.get('risk')} (₹2,500-க்குள்). Score {a.get('score')}/100 — இது win % இல்லை. முடிவு உங்களுடையது.", "critical", f"act|{k}"))
        elif pa != st:
            if "T1" in st:
                M.append(_msg("call", f"{o}, நம்ம {a['symbol']} {a['side']} call Target 1 touch பண்ணிருக்கு. Profit protection consider பண்ணலாம் — SL-ஐ entry-க்கு நகர்த்தலாம்.", "important", f"act|{k}|{st}"))
            elif "SL" in st and "TRAIL" not in st:
                M.append(_msg("call", f"{o}, {a['symbol']} {a['side']} stoploss level break ஆயிருக்கு. Risk plan படி exit. SL-ஐ நகர்த்தி average பண்ண வேண்டாம்.", "critical", f"act|{k}|{st}"))
            elif "T2" in st or "T3" in st or "TARGET" in st:
                M.append(_msg("call", f"{o}, {a['symbol']} {a['side']} {st} — நல்ல move. மீதியை trail பண்ணுங்க.", "important", f"act|{k}|{st}"))
        es = (a.get("entry_state") or {}).get("s")
        if es == "LATE" and (prev.get("acts_es") or {}).get(k) == "LIVE" and st == "OPEN":
            M.append(_msg("call", f"{o}, {a['symbol']} call இப்ப entry zone-ஐ தாண்டிடுச்சு. Chase பண்ணாதீங்க, அடுத்த setup பார்க்கலாம்.", "important", f"late|{k}"))
    if cur.get("session") == "open" and hm >= "11:30" and not cur.get("acts") and not prev.get("notrade_said") and cur.get("notrade"):
        M.append(_msg("notrade", f"{o}, இப்ப கிடைக்கிற setups எதுவும் நம்ம quality / risk conditions pass ஆகல ({cur['notrade']}). Trade force பண்ண வேண்டாம்.", "info", f"notrade|{now.date()}"))
    if cur.get("session") == "closed" and prev.get("session") == "open" and hm >= "15:30":
        M.append(_msg("close", f"{o}, இன்னைக்கு market session முடிஞ்சிருக்கு. இன்றைய actionable calls {len(cur.get('acts') or [])}, realised ₹{cur.get('realised', 0):,}. Calls performance, rejected setups 🕸 Spider tab-ல இருக்கு.", "info", f"close|{now.date()}"))
    for e in cur.get("events_soon") or []:
        M.append(_msg("event", f"{o}, {e['name']} {e['in_txt']} வரப்போகுது ({e['ist']} IST). Overnight positions-ல gap risk, IV crush risk கவனிக்கணும். Source: {e['src']}.", "important", f"event|{e['name']}|{e['bucket']}"))
    return M


# ─────────────────────────── "ஸ்பைடர், …" answers ───────────────────────────
INTENTS = [
    ("market", ("market எப்படி", "மார்க்கெட் எப்படி", "market how", "market now", "market eppadi", "market epdi", "how is market")),
    ("best_ce", ("best ce", "பெஸ்ட் ce", "ce call", "top ce", "ce side")),
    ("best_pe", ("pe side", "best pe", "pe setup", "top pe", "pe call")),
    ("sector", ("sector", "செக்டர்")),
    ("reversal", ("reversal", "ரிவர்சல்", "திரும்ப")),
    ("risk", ("risk", "ரிஸ்க்")),
    ("why_reject", ("reject", "ஏன் வேண்டாம்", "why not")),
    ("inst", ("institutional", "big player", "இன்ஸ்டிடியூஷனல்", "fii", "smart money")),
    ("trade_or_skip", ("trade எடுக்கலாமா", "skip", "trade eduka", "trade pannalama", "should i trade")),
    ("hold", ("hold பண்ண", "hold pannalama", "hold panna", "hold")),
    ("slow", ("slow", "மெதுவா")),
    ("event", ("event", "fed", "cpi", "rbi", "news")),
]


def intent(q):
    s = q.lower()
    for k, keys in INTENTS:
        if any(x in s for x in keys):
            return k
    return "market"


def _cand_line(c):
    p = c.get("plan") or {}
    t = (p.get("targets") or [None])[0]
    return (f"{c['symbol']} {p.get('strike') or ''} {c['side']} — score {c['score']}/100 ({c['band']}), {c['n_indep']} independent evidence"
            + (f", entry ₹{p.get('entry')} · SL ₹{p.get('sl')} · T1 ₹{t}" if p.get("entry") else "")
            + (", ✅ risk pass" if c.get("guard_ok") else ", ❌ risk / rule fail"))


def answer(q, S):
    """S = spider_state(). Deterministic Tamil answer from live numbers."""
    o = OWNER
    k = intent(q)
    R = S.get("regime") or {}
    md = S.get("md") or {}
    L = S.get("lists") or {}
    sym = None
    m = re.findall(r"\b([A-Z][A-Z0-9&\-]{2,15})\b", q.upper())
    for x in m:
        if x not in ("CE", "PE", "SL", "RBI", "FED", "CPI", "FII", "OI", "VWAP", "TOP", "BEST", "NSE"):
            sym = x
            break
    if k == "market":
        sec = S.get("sectors_top") or []
        return (f"{o}, இப்ப market: {R.get('txt', 'தெரியல')} · NIFTY {S.get('nifty_pct', 0):+.2f}% · direction {md.get('side') or 'MIXED'}. "
                + (f"Strong sector {sec[0][0]} ({sec[0][1]:+.1f}%), weak {sec[-1][0]} ({sec[-1][1]:+.1f}%). " if len(sec) >= 2 else "")
                + (R.get("play") and f"இந்த நிலைக்கு ஏற்றது: {R['play']}." or ""))
    if k in ("best_ce", "best_pe"):
        side = "CE" if k == "best_ce" else "PE"
        arr = L.get("top_ce" if side == "CE" else "top_pe") or []
        if not arr:
            return f"{o}, இப்ப {side} side-ல quality + risk pass ஆன setup இல்லை. Force பண்ண வேண்டாம்."
        return f"{o}, best {side}: " + _cand_line(arr[0]) + ("" if arr[0].get("actionable") else " — இன்னும் actionable இல்லை: " + "; ".join(arr[0]["reasons"][:2]))
    if k == "sector":
        sec = S.get("sectors_top") or []
        if not sec:
            return f"{o}, sector data இன்னும் வரல (full scan முடியணும்)."
        return f"{o}, strong: " + ", ".join(f"{a} {b:+.1f}%" for a, b in sec[:3]) + " · weak: " + ", ".join(f"{a} {b:+.1f}%" for a, b in sec[-3:])
    if k == "reversal":
        cr = S.get("crash") or {}
        rv = L.get("reversal") or []
        return (f"{o}, crash radar: {cr.get('level') or 'NONE'} {cr.get('side') or ''}. "
                + (f"Reversal radar-ல {len(rv)}: " + "; ".join(f"{x['symbol']} {x['side']} ({x['why']})" for x in rv[:3]) if rv else "இப்ப clear reversal signal இல்லை."))
    if k in ("risk", "why_reject", "slow", "hold") and sym:
        c = next((x for x in (S.get("cands") or []) if x["symbol"] == sym), None)
        h = next((x for x in L.get("holding") or [] if x["symbol"] == sym), None)
        if k == "hold" and h:
            return f"{o}, {sym} holding pick: {h['why']} · stop ₹{h.get('stop')} · இந்த engine record: {h.get('rec') or 'n/a'}. Daily close stop-க்கு கீழ போனா exit."
        if not c:
            return f"{o}, {sym}-க்கு இப்ப எந்த strategy-யிலும் open signal இல்லை."
        g = c.get("gate") or {}
        if k == "risk":
            return f"{o}, {sym} {c['side']}: worst entry ₹{g.get('worst')} வெச்சு ஒரு lot planned risk ₹{g.get('risk')} (charges ₹{g.get('costs')} சேர்த்து), R:R {g.get('rr1')}/{g.get('rr2')}/{g.get('rr3')}. Gap ஆனா இதை விட அதிகமா போகலாம்."
        if k == "why_reject":
            return f"{o}, {sym} {c['side']} ஏன் இல்லை: " + ("; ".join(c["reasons"]) or "reject இல்லை — " + c["band"])
        if k == "slow":
            p = c.get("plan") or {}
            return f"{o}, {sym}: premium ₹{p.get('ltp')} vs entry ₹{p.get('entry')}. Momentum குறைஞ்சா theta (time decay) premium-ஐ சாப்பிடும். T1 போகாம நேரம் போனா exit consider பண்ணுங்க."
    if k == "risk":
        P = S.get("prot") or {}
        return f"{o}, இன்றைய risk: trades {P.get('trades', 0)}/3 · open {P.get('open', 0)}/1 · realised ₹{P.get('realised', 0):,} · open risk ₹{P.get('open_risk', 0):,} · SL streak {P.get('sl_streak', 0)}/2. ஒரு trade-க்கு max ₹2,500."
    if k == "inst":
        ia = L.get("inst") or []
        if not ia:
            return f"{o}, இப்ப பெரிய volume / OI flow signal இல்லை. (இது proxy தான் — யார் வாங்குறாங்கன்னு data சொல்லாது.)"
        return f"{o}, institutional activity proxy: " + "; ".join(f"{x['symbol']} {x['side']} ({x['why']})" for x in ia[:4]) + ". Confirmation-க்கு price structure பாருங்க."
    if k == "trade_or_skip":
        acts = [a for a in S.get("acts") or [] if (a.get("status") or "OPEN") == "OPEN"]
        if acts:
            a = acts[-1]
            return f"{o}, ஒரு actionable call இருக்கு: {a['symbol']} {a.get('strike')} {a['side']} · entry ₹{a.get('entry')} · SL ₹{a.get('sl')}. ⚡ entry light பாத்து 1 lot மட்டும்."
        return f"{o}, இப்ப skip பண்றது தான் நல்லது — {S.get('no_trade') or 'quality setup இல்லை'}."
    if k == "event":
        ev = S.get("events") or []
        if not ev:
            return f"{o}, அடுத்த சில வாரத்துல பெரிய official event இல்லை."
        return f"{o}, வரப்போகுற events: " + "; ".join(f"{e['name']} {e['ist']} IST" for e in ev[:3]) + f". ({EVENT_NOTE})"
    return f"{o}, அந்த stock-க்கு இப்ப data இல்லை. Chart Room-ல search பண்ணுங்க."


# ─────────────────────────── honest skill registry ───────────────────────────
CATS = [("Price Action & Market Structure", 100), ("Smart Money Concepts & ICT", 100), ("Breakout & Breakdown", 80), ("Reversal & Trap Detection", 80),
        ("Options Trading & Greeks", 100), ("Volume, OI & Order Flow", 100), ("Technical Indicators", 80), ("Institutional Trading Intelligence", 80),
        ("Global Markets & News", 50), ("Risk & Money Management", 80), ("Entry & Exit Techniques", 100), ("Trading Psychology & Discipline", 50)]
LIBCAT = {"TREND": 0, "STRUCTURE": 0, "PULLBACK": 0, "RANGE": 0, "CANDLE": 0, "PATTERN": 0, "BREAKOUT": 2, "GAP": 2, "REVERSAL": 3, "MEANREV": 3,
          "DIVERGENCE": 6, "MOMENTUM": 6}
WTCAT = {"BREAKOUT": 2, "REVERSAL": 3, "TREND": 0, "FLOW": 5}


def skills(table=None):
    """only skills that EXIST in code. Each has id, category, definition, data, timeframe, instruments, validation + record when known."""
    from . import lib200 as L, worldtop as W, holding as H, chief as CH
    S = []
    for num, name, fam, _f in L.RULES:
        S.append({"id": f"LIB-{num:03d}", "cat": CATS[LIBCAT.get(fam, 0)][0], "name": name, "family": fam, "data": "5-min / 15-min OHLCV",
                  "tf": "intraday", "inst": "F&O stocks · index", "status": "library rule (backtest + forward test, LIVE/TRIAL/TESTING tier)"})
    for k, name, lvl, who, grp in W.METHODS:
        S.append({"id": f"WT-{k}", "cat": CATS[WTCAT.get(grp, 0)][0], "name": f"{name} (method of {who} — not their advice)", "family": grp,
                  "data": "daily + 5-min OHLCV", "tf": "intraday / swing", "inst": "F&O stocks · index · MCX", "status": "walk-forward backtest per symbol"})
    for k, (name, side, hold) in H.ENGINES.items():
        S.append({"id": f"HD-{k}", "cat": CATS[0][0], "name": f"{name} ({side}, {hold})", "family": "HOLDING", "data": "daily + weekly",
                  "tf": hold, "inst": "F&O stocks (options ≥ 20 days)", "status": "vectorised backtest in R"})
    for nm, cat in (("Cup & Handle", 2), ("Range box breakout + retest", 2), ("Trend-resistance line", 0)):
        S.append({"id": f"PAT-{nm[:8].upper().replace(' ', '')}", "cat": CATS[cat][0], "name": nm, "family": "PATTERN", "data": "daily OHLCV",
                  "tf": "daily", "inst": "F&O stocks", "status": "walk-forward base rate (target vs stop, 40 sessions)"})
    for code, nm, cat in (("BO", "Breakout (15m close above zone)", 2), ("RH", "Breakout + retest hold", 2), ("FB", "Failed breakout", 3),
                          ("BD", "Breakdown (15m close below)", 2), ("RF", "Breakdown + retest fail", 2), ("SWH", "Liquidity sweep above (false breakout)", 1),
                          ("SWL", "Liquidity sweep below (false breakdown)", 1), ("REJ", "Rejection wick at resistance", 3), ("SH", "Support hold wick", 0)):
        S.append({"id": f"PA-{code}", "cat": CATS[cat][0], "name": nm, "family": "PA LEVELS", "data": "5-min → 15-min / 1H", "tf": "intraday",
                  "inst": "any chart", "status": "walk-forward replay A/B/C grade"})
    for code, nm in (("RG1", "Planned risk ≤ ₹2,500 at worst entry incl. costs"), ("RG2", "R:R ≥ 1.5 to T2 at worst entry"), ("RG3", "Verified lot multiplier"),
                     ("RG4", "Plan order SL < entry < T1, rising targets"), ("RG5", "Spread ≤ 3 %"), ("RG6", "Expiry valid"), ("RG7", "Stale data → fail closed"),
                     ("RG8", "Charges + slippage estimate"), ("RG9", "Max 3 trades / day"), ("RG10", "Max 1 open position"), ("RG11", "₹5,000 day loss (realised + open risk)"),
                     ("RG12", "Oversized contract rejected, stop never tightened")):
        S.append({"id": f"RISK-{code}", "cat": CATS[9][0], "name": nm, "family": "RISK", "data": "call plan + quote", "tf": "any", "inst": "all", "status": "enforced (Risk Guardian)"})
    for code, nm in (("EN1", "⚡ LIVE entry: ≤ 15 min, premium ≤ +5 % (chief: ≤ +2 %)"), ("EN2", "⏳ WAIT: premium ran, wait for the entry price"),
                     ("EN3", "⛔ LATE: near T1 or old — don't chase"), ("EX1", "T1 hit → protect profit"), ("EX2", "Trail after T2"), ("EX3", "SL exit, no averaging")):
        S.append({"id": f"ENTRY-{code}", "cat": CATS[10][0], "name": nm, "family": "ENTRY/EXIT", "data": "live premium", "tf": "intraday", "inst": "all", "status": "enforced on screen"})
    for code, nm in (("PS1", "Stop after 2 SL in a row"), ("PS2", "Only yellow / actionable is a real trade"), ("PS3", "No CE + PE together on one symbol"),
                     ("PS4", "No trade in the first 15 min (advice)")):
        S.append({"id": f"PSY-{code}", "cat": CATS[11][0], "name": nm, "family": "DISCIPLINE", "data": "—", "tf": "—", "inst": "all", "status": "enforced / advised"})
    for e in ("FOMC", "US CPI", "US PPI", "US jobs", "RBI MPC"):
        S.append({"id": f"EVT-{e.replace(' ', '')}", "cat": CATS[8][0], "name": f"{e} event shield (official date → warn)", "family": "EVENT", "data": "official calendar",
                  "tf": "event", "inst": "index · sectors", "status": "warning only"})
    for nm, cat in (("Option strike / expiry selection by risk", 4), ("1-lot risk from delta × underlying stop", 4), ("GEX estimate", 4), ("Big-player candle (≥ N× volume)", 7),
                    ("Futures OI long / short buildup", 5), ("OI footprint (strike OI change)", 5), ("Market breadth", 7), ("Sector strength rank", 7)):
        S.append({"id": f"MOD-{re.sub(r'[^A-Z]', '', nm.upper())[:8]}", "cat": CATS[cat][0], "name": nm, "family": "MODULE", "data": "Angel quotes / OI",
                  "tf": "intraday", "inst": "F&O", "status": "live module" + (" (proxy)" if "GEX" in nm or "footprint" in nm.lower() else "")})
    if table:
        for k, r in table.items():
            cat = {"TREND": 2, "MR": 3, "REV": 3, "FLOW": 5}.get(r["family"], 0)
            S.append({"id": f"STR-{k}", "cat": CATS[cat][0], "name": k, "family": r["family"], "data": "live calls", "tf": "intraday", "inst": k.split(":")[0],
                      "status": ("qualified (after costs)" if r["qualified"] else "paper"), "record": r["all"]})
    by = defaultdict(int)
    for s in S:
        by[s["cat"]] += 1
    return {"skills": S, "n": len(S), "target": 1000, "by": [{"cat": c, "have": by.get(c, 0), "target": t} for c, t in CATS],
            "note": "only skills implemented in code are listed — the rest of the 1,000 target is NOT built yet (no filler)"}
