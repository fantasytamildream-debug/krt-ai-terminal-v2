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
    ("commodity", ("gold", "silver", "commodity", "crude", "mcx", "copper", "natural", "zinc", "கோல்டு", "தங்கம்", "சில்வர்", "வெள்ளி", "commidu", "comdatiy")),
    ("which_call", ("எந்த call", "entha call", "which call", "call sollu", "call சொல்லு", "எது எடுக்க", "edhu eduka", "high win", "silver", "நல்ல call")),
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
    if k == "commodity":
        com = S.get("commodity") or []
        if not com:
            return f"{o}, commodity chart data இன்னும் வரல (MCX 9:00 AM–11:30 PM). கொஞ்சம் கழிச்சு கேளுங்க."
        return f"{o}, commodity நிலைமை: " + " | ".join(c["line"] for c in com[:6]) + ". Chart confirm ஆன பக்கம் மட்டும், SL கண்டிப்பா."
    if k == "which_call":
        sil = [x for x in (S.get("silver") or []) if x.get("state") in ("ENTRY", "OK")]
        co = S.get("coach") or {}
        parts = []
        if sil:
            x = sil[0]
            parts.append(f"🥈 high-win: {x['symbol']} {x.get('strike')} {x['side']} ({str(x.get('expiry') or '')[:10]} expiry) — {x['advice']} · {x['rec'].get('why')}")
        if co.get("good"):
            parts.append("நல்லா இருக்கிறது: " + " | ".join(co["good"][:2]))
        if co.get("avoid"):
            parts.append("எடுக்க வேண்டாம்: " + " | ".join(co["avoid"][:2]))
        if not parts:
            return f"{o}, இப்ப entry zone-ல நல்ல call இல்லை. காத்திருக்கலாம் — வந்த உடனே 🔔 சொல்றேன்."
        return f"{o}, " + " · ".join(parts) + ". Paper / 1 lot, SL கண்டிப்பா."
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


# ═══════════════════════ v178 · 🥈 SILVER HIGH-WIN BOX · suggestion planner · coaching pulse ═══════════════════════
# The owner asked: calls from the strategies that are winning most in the LIVE record must never be missed → a silver box at the top
# of KRT Spider with an alert. "High-win" is measured from the real closed calls (last 30 days, 1 lot) — small samples are shown as such.
PINNED = (("INDEX", "Support & resistance §3.14"), ("INDEX", "Price momentum §3.1"), (None, "ICT Silver Bullet + Index OI"),
          (None, "Top Movers + 5-min ORB"), (None, "Strong Break"), (None, "Index Jackpot"), (None, "Mannan Commodity"), (None, "Money Machine"))
PIN_CONTAINS = ("mannan commodity",)          # v179: every combo that carries 👑 Mannan Commodity (dark-pink, 85 % in its own filter)
ELITE_CFG = {"days": 30, "min_n": 5, "min_win": 60, "max_age": 90, "chase": 3.0, "max_risk": 2500, "min_t1": 1000}


def money_gate(entry, sl, targets, lot, state, txt, cfg=None, mcx=False):
    """v188 💰 a high-win call is only an ENTRY when 1 lot fits the risk cap and T1 pays ≥ ₹1,000 (COPPER lot 2,500 → ₹7,400 SL on 10-Dec)."""
    cfg = cfg or ELITE_CFG
    try:
        e, s_, L = float(entry), float(sl), float(lot or 0)
        t1 = float((targets or [None])[0])
    except Exception:
        return state, txt
    if not L or state not in ("ENTRY", "OK"):
        return state, txt
    risk, gain = abs(e - s_) * L, abs(t1 - e) * L
    if risk > cfg["max_risk"] and mcx:                  # v192: MCX lots are big — tighten the SL to the ₹2,500 cap if ≥ 7 % room remains
        sl2 = e - 2500 / L
        if sl2 <= e * 0.93:
            g2 = abs(t1 - e) * L
            if g2 >= cfg["min_t1"]:
                return state, f"{txt} · 🛢 SL ₹{sl2:.2f} பயன்படுத்துங்க (lot {L:g} — ₹2,500 risk cap; original SL ₹{s_:g})"
    if risk > cfg["max_risk"]:
        return "BIG_RISK", f"⛔ 1 lot SL நஷ்டம் ₹{risk:,.0f} — ₹{cfg['max_risk']:,} limit-க்கு மேல (lot {L:g}) → SKIP"
    if gain < cfg["min_t1"]:
        return "SMALL", f"⛔ T1 லாபம் 1 lot ₹{gain:,.0f} தான் — ₹{cfg['min_t1']:,}-க்கு கீழ → SKIP"
    return state, txt
_CLOSED_BAD = ("OPEN", "T1 HIT", "T2 HIT", "RUNNING", "LIVE", "VOID", None)


def _agg(pn):
    w = sum(1 for x in pn if x > 0)
    return {"n": len(pn), "wins": w, "win": round(w / len(pn) * 100) if pn else None, "net": round(sum(pn))}


def is_pinned(kind, key, exact=False):
    bare = re.sub(r"^[^A-Za-z]*(V4\s*)?[^A-Za-z]*", "", str(key)).strip().lower()
    ex = any((kind == "trident" and e and str(key).lower() == f"{e} · {nm}".lower()) or (kind == "calls" and e is None and bare == nm.lower())
             for e, nm in PINNED)
    return ex if exact else (ex or (kind == "calls" and any(k in str(key).lower() for k in PIN_CONTAINS)))


def _rec(elite, kind, key):
    k = f"{kind}|{key}"
    if k in elite:
        return None if elite[k].get("drop") else elite[k]
    if is_pinned(kind, key):
        return {"kind": kind, "key": key, "n": 0, "win": None, "net": 0, "pinned": True, "auto": False,
                "why": "pinned by you — no closed call in the last 30 days yet"}
    return None


def elite_sources(calls, tri_log, day, cfg=ELITE_CFG):
    """→ {key: {kind, key, name, n, wins, win, net, pinned, why}}. key = exact source label (store calls) or 'ENGINE · lead' (Trident).
    Elite = (≥ min_n closed · win ≥ min_win % · net > 0 over `days`) OR pinned by the owner (stats still shown, warned if weak)."""
    import datetime as _dt
    d0 = str(_dt.date.fromisoformat(str(day)[:10]) - _dt.timedelta(days=cfg["days"]))
    by = defaultdict(list)
    for c in sorted(calls, key=lambda c: (str(c.get("date", "")), str(c.get("time", "")))):
        if c.get("kind") == "PICK" or c.get("status") in _CLOSED_BAD or c.get("pnl_lot") is None or str(c.get("date", "")) < d0:
            continue
        by[("calls", str(c.get("source_label") or c.get("source")))].append(float(c["pnl_lot"]))
    for c in sorted(tri_log or [], key=lambda c: (str(c.get("date", "")), str(c.get("time", "")))):
        if c.get("status") in ("OPEN", None) or str(c.get("date", "")) < d0:
            continue
        by[("trident", f"{c.get('engine')} · {c.get('lead')}")].append(float(c.get("pnl") or 0))
    out = {}
    for (kind, key), pn in by.items():
        a = _agg(pn)
        pos, neg = sum(x for x in pn if x > 0), -sum(x for x in pn if x < 0)
        a["pf"] = round(pos / neg, 2) if neg > 0 else None
        last = pn[-10:]
        a["form"] = round(sum(1 for x in last if x > 0) / len(last) * 100) if last else None
        exact = is_pinned(kind, key, exact=True)
        pin = is_pinned(kind, key) and (exact or a["n"] >= 3)
        # v180 self-update: a strategy that is LOSING now is dropped, even if you pinned it (it comes back when its record recovers)
        weak = a["n"] >= 5 and ((a["win"] or 0) < 55 or a["net"] <= 0 or (a["form"] or 0) < 40)
        auto = (a["n"] >= cfg["min_n"] and (a["win"] or 0) >= cfg["min_win"] and a["net"] > 0 and (a["pf"] is None or a["pf"] >= 1.3)
                and (a["form"] or 0) >= 50)
        if pin and weak:
            out[f"{kind}|{key}"] = {"kind": kind, "key": key, **a, "pinned": True, "auto": False, "drop": True,
                                    "why": f"❌ dropped — {a['n']} closed · win {a['win']}% · last 10 win {a['form']}% · net ₹{a['net']:,} (record below the line)"}
            continue
        if auto or pin:
            out[f"{kind}|{key}"] = {"kind": kind, "key": key, **a, "pinned": pin, "auto": auto,
                                    "why": (f"{a['n']} closed · win {a['win']}% · last 10 {a['form']}% · PF {a['pf'] or '–'} · net ₹{a['net']:,}" + (" · ⚠ small sample" if a["n"] < 10 else "")
                                            + ("" if auto else " · 📌 pinned — not enough closed calls yet for the auto rule"))}
    return out


def _run_pct(e, ltp):
    try:
        return round((float(ltp) / float(e) - 1) * 100, 1)
    except Exception:
        return 0.0


def entry_advice(e, sl, T, ltp, status, chase=ELITE_CFG["chase"]):
    """plain Tamil entry instruction for a running call."""
    run = _run_pct(e, ltp or e)
    t1 = (T or [None])[0]
    if status and ("SL" in status and "TRAIL" not in status):
        return "SL", f"SL hit ஆயிடுச்சு — entry வேண்டாம்"
    if status and any(k in status for k in ("T1", "T2", "T3")):
        return "DONE", f"{status} — target ஏற்கனவே touch; புது entry வேண்டாம், இருக்கறவங்க SL-ஐ entry-க்கு நகர்த்துங்க"
    try:
        if float(sl) >= float(e):
            return "DONE", f"SL ஏற்கனவே entry-க்கு மேல trail ஆயிருக்கு (₹{sl}) — புது entry வேண்டாம்"
    except Exception:
        pass
    if ltp and sl and float(ltp) <= float(sl) * 1.03:
        return "NEAR_SL", f"premium ₹{ltp} SL ₹{sl}-க்கு அருகில் — இப்ப entry வேண்டாம்"
    if run < -3:
        return "WEAK", f"entry-ஐ விட {run:+.1f}% கீழ — weak; ₹{e} மேல திரும்ப வந்தா மட்டும், இல்லைன்னா வேண்டாம்"
    if run <= 2:
        return "ENTRY", f"✅ entry zone-ல இருக்கு (₹{e}–₹{round(float(e) * 1.02, 2)}) · SL ₹{sl} · T1 ₹{t1}"
    if run <= chase:
        return "OK", f"🟡 entry-ஐ விட {run:+.1f}% மேல — ₹{round(float(e) * 1.02, 2)} வரை pullback வந்தா மட்டும் entry, SL ₹{sl}"
    return "LATE", f"⛔ {run:+.1f}% ஓடிடுச்சு — chase வேண்டாம், ₹{e} அருகில் pullback வந்தா மட்டும்"


def silver_calls(calls, tri_log, elite, day, now_hm, cfg=ELITE_CFG):
    """today's OPEN calls from elite sources (store + Trident), newest first, with the entry instruction."""
    def age(tm):
        try:
            h, m = str(tm)[:5].split(":")
            H, M = now_hm.split(":")
            return (int(H) * 60 + int(M)) - (int(h) * 60 + int(m))
        except Exception:
            return 0
    out = []
    for c in calls:
        if c.get("date") != day or c.get("kind") == "PICK":
            continue
        rec = _rec(elite, "calls", c.get("source_label") or c.get("source"))
        if c.get("exch") != "MCX" and now_hm > "15:30":
            continue
        if not rec or c.get("status") not in ("OPEN", "T1 HIT", "RUNNING", "LIVE"):
            continue
        a = age(c.get("time"))
        if a > cfg["max_age"] and c.get("status") == "OPEN" and _run_pct(c.get("entry"), c.get("ltp")) > cfg["chase"]:
            continue
        s, txt = entry_advice(c.get("entry"), c.get("sl"), c.get("targets"), c.get("ltp"), c.get("status"))
        s, txt = money_gate(c.get("entry"), c.get("sl"), c.get("targets"), c.get("lot"), s, txt, cfg,
                            mcx=c.get("exch") == "MCX" or c.get("seg") in ("MCX", "COMMODITY") or "🛢" in str(c.get("source") or c.get("module") or ""))
        out.append({"id": c.get("id"), "src": "calls", "source": c.get("source_label") or c.get("source"), "symbol": c.get("symbol"),
                    "strike": c.get("strike"), "side": c.get("side"), "expiry": c.get("expiry"), "time": c.get("time"), "entry": c.get("entry"),
                    "sl": c.get("sl"), "targets": c.get("targets"), "ltp": c.get("ltp"), "lot": c.get("lot"), "risk": c.get("risk"),
                    "status": c.get("status"), "pnl": c.get("pnl_lot"), "exch": c.get("exch"), "token": c.get("token"), "contract": c.get("contract"), "state": s, "advice": txt, "age": a, "rec": rec})
    for c in tri_log or []:
        if c.get("date") != day or c.get("status") != "OPEN" or (c.get("exch") != "MCX" and now_hm > "15:30"):
            continue
        rec = _rec(elite, "trident", f"{c.get('engine')} · {c.get('lead')}")
        if not rec:
            continue
        s, txt = entry_advice(c.get("entry"), c.get("sl"), c.get("targets"), c.get("ltp"), c.get("status"))
        s, txt = money_gate(c.get("entry"), c.get("sl"), c.get("targets"), c.get("lot"), s, txt, cfg,
                            mcx=c.get("exch") == "MCX" or c.get("seg") in ("MCX", "COMMODITY") or "🛢" in str(c.get("source") or c.get("module") or ""))
        try:
            risk = round((float(c["entry"]) - float(c["sl"])) * float(c.get("lot") or 1))
        except Exception:
            risk = None
        out.append({"id": c.get("id"), "src": "trident", "source": f"🔱 Trident {c.get('engine')} · {c.get('lead')}", "symbol": c.get("market"),
                    "strike": c.get("strike"), "side": c.get("side"), "expiry": c.get("expiry"), "time": c.get("time"), "entry": c.get("entry"),
                    "sl": c.get("sl"), "targets": c.get("targets"), "ltp": c.get("ltp"), "lot": c.get("lot"), "risk": risk, "status": c.get("status"),
                    "pnl": c.get("pnl"), "exch": c.get("exch"), "token": c.get("token"), "contract": c.get("contract"), "state": s, "advice": txt, "age": age(c.get("time")), "rec": rec})
    out.sort(key=lambda x: (x["state"] not in ("ENTRY", "OK"), "mannan commodity" not in str(x["source"]).lower(), -(x["rec"].get("win") or 0), str(x["time"])))
    return out


def sug_plan(entry, sl, lot, targets, exch=None, spread=None, expiry=None, now=None):
    """Spider's own option plan: same chart stop; if the strategy's T2 is closer than 1.5 R at the worst entry, targets are re-planned to
    T1 = strategy T1 (or 1 R) · T2 = 2 R · T3 = 3 R (hold longer, not a tighter stop). → (gate, targets, replanned)."""
    from krt.chief import risk_gate
    try:
        e, s, L = float(entry), float(sl), float(lot or 0)
    except Exception:
        return None, None, False
    if not (L > 0 and 0 < s < e):
        return None, None, False
    T = [float(v) for v in (targets or []) if v]
    w = e * 1.02
    R = e - s
    rp = False
    if len(T) < 2 or (T[1] - w) / max(w - s, 1e-9) < 1.5:
        t1 = T[0] if T and T[0] > w else e + R
        t2 = max(e + 2 * R, t1 + 0.5 * R)
        T = [round(t1, 2), round(t2, 2), round(t2 + R, 2)]
        rp = True
    g = risk_gate({"entry": e, "sl": s, "lot": L, "targets": T, "exch": exch, "spread_pct": spread, "expiry": expiry}, now)
    return g, T, rp


def coach_lines(rows, md_side=None, n=3):
    """rows: running calls [{symbol, strike, side, expiry, entry, sl, targets, ltp, status, source, rec?}] → the best movers (Tamil),
    the ones to avoid. Used by the 20-minute pulse and the 'எந்த call' answer."""
    good, avoid = [], []
    for c in rows:
        s, txt = entry_advice(c.get("entry"), c.get("sl"), c.get("targets"), c.get("ltp"), c.get("status"))
        run = _run_pct(c.get("entry"), c.get("ltp") or c.get("entry"))
        nm = f"{c.get('symbol')} {c.get('strike') if c.get('strike') is not None else ''} {c.get('side')}".replace(".0 ", " ")
        exp = str(c.get("expiry") or "")[:10]
        rec = c.get("rec") or {}
        hist = f" · past: {rec.get('n')} calls win {rec.get('win')}%" if rec.get("n") else ""
        line = f"{nm} ({exp} expiry) · வாங்கின விலை ₹{c.get('entry')} → இப்ப ₹{c.get('ltp') or c.get('entry')} ({run:+.1f}%) · T1 ₹{(c.get('targets') or ['–'])[0]}{hist}"
        if s in ("ENTRY", "OK"):
            good.append((-(rec.get("win") or 0) - (5 if s == "ENTRY" else 0), line + " → " + txt))
        elif s in ("NEAR_SL", "LATE", "WEAK"):
            avoid.append(line + " → " + txt)
    good.sort(key=lambda x: x[0])
    return [g[1] for g in good[:n]], avoid[:2]


def pulse(cur, now, every=20):
    """a guidance message every `every` minutes while a session is open (NSE 09:15–15:30, MCX until 23:30) — never silent for hours."""
    hm = _now_hm(now)
    nse = "09:15" <= hm <= "15:30"
    mcx = "09:00" <= hm <= "23:30"
    if not (nse or mcx) or now.weekday() >= 5:
        return []
    m = int(hm[:2]) * 60 + int(hm[3:])
    slot = m // every
    o = OWNER
    good, avoid = cur.get("coach_good") or [], cur.get("coach_avoid") or []
    sil = cur.get("silver_n") or 0
    head = (f"{o}, {hm} update · NIFTY {cur.get('nifty_pct', 0):+.2f}% · {cur.get('regime_txt') or 'regime –'}." if nse else
            f"{o}, {hm} commodity update (NSE closed) —")
    parts = [head]
    if good:
        parts.append(" இப்ப நல்லா இருக்கிற calls: " + " | ".join(good) + ".")
    if avoid:
        parts.append(" எடுக்க வேண்டாம்: " + " | ".join(avoid) + ".")
    if sil:
        parts.append(f" 🥈 high-win box-ல {sil} call — மேல பாருங்க.")
    com = cur.get("commodity_lines") or []
    if com:
        parts.append(" 🛢 Commodity: " + " | ".join(com[:4 if not nse else 2]) + ".")
    if not good and not avoid:
        parts.append(" இப்ப entry zone-ல நல்ல call இல்லை — காத்திருக்கலாம், force பண்ண வேண்டாம். Breakout / pullback வந்தா உடனே சொல்றேன்.")
    exp_warn = cur.get("expiry_warn")
    if exp_warn:
        parts.append(" " + exp_warn)
    parts.append(" (paper / 1 lot · score win % இல்லை · முடிவு உங்களுடையது)")
    return [_msg("pulse", "".join(parts), "info", f"pulse|{now.date()}|{slot}")]



# ═══════════════════════ v180 · 📊 CHART CHECK before every Spider call · commodity guidance · voice text ═══════════════════════
def chart_check(df, side, now_day=None):
    """5-min candles (closed bars) → 7 plain checks for the call side. CONFIRMED needs ≥ 5 of 7 incl. price on the right side of
    VWAP and EMA-21; AGAINST when ≤ 2. Rules, not a prediction — it only says whether the chart agrees with the call right now."""
    import numpy as np
    if df is None or len(df) < 40:
        return {"verdict": "NO DATA", "ok": 0, "n": 0, "checks": [], "text": "chart data இல்லை"}
    d = df.tail(400).copy()
    if "volume" not in d.columns:                     # v183: indices (NIFTY / SENSEX …) have no volume → was "chart error 'volume'" (0/7)
        d["volume"] = 0.0
    d["volume"] = d["volume"].fillna(0)
    C, H, L = d["close"].values.astype(float), d["high"].values.astype(float), d["low"].values.astype(float)
    V = d["volume"].values.astype(float) if "volume" in d.columns else np.zeros(len(d))
    e9 = d["close"].ewm(span=9).mean().values
    e21 = d["close"].ewm(span=21).mean().values
    day = d.index[-1].date()
    td = d[[i.date() == day for i in d.index]]
    if len(td) and td["volume"].sum() > 0:
        tp = (td["high"] + td["low"] + td["close"]) / 3
        vw = float((tp * td["volume"]).sum() / td["volume"].sum())
    else:
        vw = float(np.mean((H[-len(td):] + L[-len(td):] + C[-len(td):]) / 3)) if len(td) else float(C[-1])
    dl = np.diff(C[-15:])
    up, dn = dl[dl > 0].sum(), -dl[dl < 0].sum()
    rsi = 100 - 100 / (1 + up / dn) if dn > 0 else 100.0
    hh, ll = H[-15:-3].max(), L[-15:-3].min()
    va = V[-21:-1].mean() if V[-21:-1].sum() > 0 else 0
    vr = V[-3:].max() / va if va > 0 else None
    buckets = d["close"].resample("15min")
    c15 = buckets.last()[buckets.count() == 3].dropna()
    t15 = c15.ewm(span=9).mean().iloc[-1] > c15.ewm(span=21).mean().iloc[-1] if len(c15) > 25 else None
    bull = side == "CE"
    ck = [("VWAP", (C[-1] > vw) if bull else (C[-1] < vw), f"price {'மேல' if C[-1] > vw else 'கீழ'} VWAP ₹{vw:,.2f}"),
          ("EMA-21", (C[-1] > e21[-1]) if bull else (C[-1] < e21[-1]), f"EMA-21 ₹{e21[-1]:,.2f}"),
          ("EMA 9/21", (e9[-1] > e21[-1]) if bull else (e9[-1] < e21[-1]), "EMA 9 " + ("மேல" if e9[-1] > e21[-1] else "கீழ") + " 21"),
          ("RSI", (52 <= rsi <= 78) if bull else (22 <= rsi <= 48), f"RSI {rsi:.0f}"),
          ("Breakout", (C[-1] > hh or C[-2] > hh) if bull else (C[-1] < ll or C[-2] < ll), f"12-candle {'high' if bull else 'low'} ₹{(hh if bull else ll):,.2f}"),
          ("Volume", vr is not None and vr >= 1.2, f"volume {vr:.1f}×" if vr else "volume –"),
          ("15-min trend", t15 is not None and (t15 if bull else not t15), "15-min " + ("UP" if t15 else "DOWN" if t15 is not None else "–"))]
    ok = sum(1 for c in ck if c[1])
    core = ck[0][1] and ck[1][1]
    verdict = "CONFIRMED" if ok >= 5 and core else "AGAINST" if ok <= 2 else "WAIT"
    good = [c[2] for c in ck if c[1]]
    bad = [c[2] for c in ck if not c[1]]
    txt = (f"chart {ok}/7 ✓ — " + ("breakout confirm ஆயிடுச்சு" if verdict == "CONFIRMED" else "chart எதிர் பக்கம்" if verdict == "AGAINST" else "இன்னும் முழு confirm இல்லை")
           + (f" · ✓ {', '.join(good[:4])}" if good else "") + (f" · ✗ {', '.join(bad[:3])}" if bad else ""))
    return {"verdict": verdict, "ok": ok, "n": 7, "checks": [[a, bool(b), c] for a, b, c in ck], "text": txt, "rsi": round(float(rsi)), "vwap": round(vw, 2),
            "px": round(float(C[-1]), 2), "bar": str(d.index[-1])[:16]}


def commodity_view(sym, df, ev_txt=None):
    """one MCX line for the Spider: trend · where price sits · the level that matters · what to do (Tamil)."""
    ce = chart_check(df, "CE")
    pe = chart_check(df, "PE")
    if ce["verdict"] == "NO DATA":
        return None
    d = df.tail(400)
    day = d.index[-1].date()
    td = d[[i.date() == day for i in d.index]]
    hi, lo = float(td["high"].max()), float(td["low"].min())
    px = ce["px"]
    o = float(td["open"].iloc[0]) if len(td) else px
    chg = (px / o - 1) * 100 if o else 0
    if ce["ok"] >= 5 and ce["ok"] > pe["ok"]:
        bias, do = "BULLISH", f"CE பக்கம் மட்டும் — ₹{ce['vwap']:,.2f} (VWAP) மேல இருக்கற வரை dip-ல entry, அதுக்கு கீழ close ஆனா exit"
    elif pe["ok"] >= 5 and pe["ok"] > ce["ok"]:
        bias, do = "BEARISH", f"PE பக்கம் மட்டும் — ₹{ce['vwap']:,.2f} (VWAP) கீழ இருக்கற வரை bounce-ல entry, அதுக்கு மேல close ஆனா exit"
    else:
        bias, do = "SIDEWAYS", f"range ₹{lo:,.2f}–₹{hi:,.2f} — இரண்டு பக்கமும் உடைச்சு 15-min close ஆன பிறகு தான் entry"
    return {"sym": sym, "px": px, "chg": round(chg, 2), "hi": round(hi, 2), "lo": round(lo, 2), "bias": bias, "do": do, "ce": ce["ok"], "pe": pe["ok"],
            "rsi": ce["rsi"], "vwap": ce["vwap"], "event": ev_txt,
            "line": f"{sym} ₹{px:,.2f} ({chg:+.2f}%) · {bias} (CE {ce['ok']}/7 · PE {pe['ok']}/7 · RSI {ce['rsi']}) · இன்று ₹{lo:,.2f}–₹{hi:,.2f} → {do}"
                    + (f" · {ev_txt}" if ev_txt and sym in ("GOLD", "GOLDM", "SILVER", "SILVERM", "COPPER", "ZINC", "CRUDEOIL") else "")}


SAY = {"NIFTY": "நிஃப்டி", "BANKNIFTY": "பேங்க் நிஃப்டி", "FINNIFTY": "ஃபின் நிஃப்டி", "SENSEX": "சென்செக்ஸ்", "MIDCPNIFTY": "மிட்கேப் நிஃப்டி",
       "INFY": "இன்ஃபோசிஸ்", "TCS": "டி.சி.எஸ்", "SBIN": "எஸ்.பி.ஐ", "HDFCBANK": "எச்.டி.எஃப்.சி பேங்க்", "ICICIBANK": "ஐ.சி.ஐ.சி.ஐ பேங்க்",
       "RELIANCE": "ரிலையன்ஸ்", "CRUDEOIL": "க்ரூட் ஆயில்", "NATURALGAS": "நேச்சுரல் கேஸ்", "GOLD": "கோல்டு", "GOLDM": "கோல்டு மினி",
       "SILVER": "சில்வர்", "SILVERM": "சில்வர் மினி", "COPPER": "காப்பர்", "ZINC": "ஜிங்க்", "ALUMINIUM": "அலுமினியம்", "LEAD": "லெட்",
       "CE": "கால்", "PE": "புட்", "SL": "ஸ்டாப் லாஸ்", "T1": "டார்கெட் ஒன்", "T2": "டார்கெட் டூ", "T3": "டார்கெட் த்ரீ", "VWAP": "வி-வாப்",
       "EMA": "இ.எம்.ஏ", "RSI": "ஆர்.எஸ்.ஐ", "OTM": "அவுட் ஆஃப் த மணி", "ATM": "அட் த மணி"}



# ═══════════════════════ v182 · 🥈 ONLY மனன்'s 7 strategies feed the Spider (high-win box + suggestions) ═══════════════════════
WL_CALLS = {"commodity order flow + profile", "mannan commodity + cqsmc pro", "cqsmc pro + mannan commodity", "v4 ict silver bullet",
            "v4 ict silver bullet + index oi", "index jackpot"}
WL_TRI = {"index · price momentum §3.1", "index · support & resistance §3.14"}
WL_SHOW = ["🛢 Commodity · Order Flow + Profile", "👑 Mannan Commodity + 🛢 CQSMC PRO", "V4 ⚡ ICT Silver Bullet", "V4 ⚡ ICT Silver Bullet + Index OI",
           "🔮 Index Jackpot", "🔱 INDEX · Price momentum §3.1", "🔱 INDEX · Support & resistance §3.14"]


def norm_src(key):
    return " ".join(re.sub(r"[^\x20-\x7e§·]", " ", str(key)).replace("·", " ").split()).lower()


WL_MCX = {"order flow + profile", "cqsmc pro", "mannan commodity + cqsmc pro", "cqsmc pro + mannan commodity"}
DYN_WL = set()                       # v192: commodity modules the decay monitor marks ACTIVE / IMPROVING join automatically


def in_wl(kind, key):
    if kind == "trident":
        return str(key).lower() in WL_TRI
    k = norm_src(key)
    if k in WL_CALLS:
        return True
    raw = str(key)
    if "🛢" in raw and k in WL_MCX:      # "🛢 🥈 Order Flow + Profile" = the COMMODITY strategy (v182 never matched it)
        return True
    return raw in DYN_WL


_elite_v180 = elite_sources


def elite_sources(calls, tri_log, day, cfg=ELITE_CFG):
    """v182: the box shows ONLY the 7 strategies மனன் chose — with their live record (30 days, 1 lot) and a warning when the record is
    weak, but never other strategies."""
    import datetime as _dt
    d0 = str(_dt.date.fromisoformat(str(day)[:10]) - _dt.timedelta(days=cfg["days"]))
    by = defaultdict(list)
    for c in sorted(calls, key=lambda c: (str(c.get("date", "")), str(c.get("time", "")))):
        k = c.get("source_label") or c.get("source")
        if c.get("kind") == "PICK" or not in_wl("calls", k) or c.get("status") in _CLOSED_BAD or c.get("pnl_lot") is None or str(c.get("date", "")) < d0:
            continue
        by[("calls", str(k))].append(float(c["pnl_lot"]))
    for c in sorted(tri_log or [], key=lambda c: (str(c.get("date", "")), str(c.get("time", "")))):
        k = f"{c.get('engine')} · {c.get('lead')}"
        if not in_wl("trident", k) or c.get("status") in ("OPEN", None) or str(c.get("date", "")) < d0:
            continue
        by[("trident", k)].append(float(c.get("pnl") or 0))
    out = {}
    for (kind, key), pn in by.items():
        a = _agg(pn)
        pos, neg = sum(x for x in pn if x > 0), -sum(x for x in pn if x < 0)
        a["pf"] = round(pos / neg, 2) if neg > 0 else None
        last = pn[-10:]
        a["form"] = round(sum(1 for x in last if x > 0) / len(last) * 100) if last else None
        weak = a["n"] >= 5 and ((a["win"] or 0) < 55 or a["net"] <= 0)
        out[f"{kind}|{key}"] = {"kind": kind, "key": key, **a, "pinned": True, "auto": not weak, "drop": False,
                                "why": (f"{a['n']} closed · win {a['win']}% · last 10 {a['form']}% · PF {a['pf'] or '–'} · net ₹{a['net']:,}"
                                        + (" · ⚠ small sample" if a["n"] < 10 else "") + (" · ⚠ record weak now — chart confirm matters more" if weak else ""))}
    return out


def _rec(elite, kind, key):
    k = f"{kind}|{key}"
    if k in elite:
        return elite[k]
    if in_wl(kind, key):
        return {"kind": kind, "key": key, "n": 0, "win": None, "net": 0, "pinned": True, "auto": False, "why": "your strategy — no closed call in the last 30 days yet"}
    return None


def is_pinned(kind, key, exact=False):
    return in_wl(kind, key)


# ═══════════════════════ v198 · மனன்'s WINNING LIST — the Spider's ONLY sources (record 08-Oct → 15-Dec, 1 lot, after ₹60 cost) ═══════════════════════
# each rule = a strategy + the slice that made money in that record (side / symbol / time window). Calls outside the slice never reach the Spider.
WL_RULES = [
    {"label": "Gamma Unwind Classic", "names": {"gamma unwind classic", "gu classic", "gu classic lite", "gu classic quiet base"}, "rec": "live paper record"},
    {"label": "🔱 Trident INDEX · Support & resistance §3.14", "tri": "index · support & resistance §3.14", "rec": "20 · 90% · +₹1,12,951"},
    {"label": "🔱 Trident INDEX · Price momentum §3.1", "tri": "index · price momentum §3.1", "rec": "15 · 80% · +₹91,097"},
    {"label": "🛢 🥈 Order Flow + Profile (MCX)", "names": {"order flow + profile"}, "mcx": True, "rec": "98 · 61% · +₹67,211"},
    {"label": "👑 Money Machine", "names": {"money machine"}, "rec": "40 · 72% · +₹46,361"},
    {"label": "📰 News Radar", "names": {"news radar"}, "rec": "18 · 61% · +₹17,524"},
    {"label": "👑 Mannan Commodity", "names": {"mannan commodity"}, "mcx": True, "rec": "44 · 61% · +₹16,707"},
    {"label": "Breakout CE", "names": {"breakout ce"}, "rec": "29 · 52% · +₹16,435"},
    {"label": "🔮 Index Jackpot", "names": {"index jackpot"}, "rec": "7 · 86% · +₹28,401"},
    {"label": "V4 ⚡ ICT Silver Bullet — CE · NIFTY / FINNIFTY · 09:45–11:00", "names": {"v4 ict silver bullet", "v4 ict silver bullet + index oi"},
     "side": "CE", "syms": {"NIFTY", "FINNIFTY"}, "t0": "09:45", "t1": "11:00", "rec": "CE 20 · 65% · +₹10,456"},
    {"label": "V4 🥈 Order Flow + Profile — NIFTY", "names": {"v4 order flow + profile"}, "syms": {"NIFTY"}, "rec": "17 · 76% · +₹9,777"},
    {"label": "V4 🥉 Gamma Squeeze — 13:00-க்கு பிறகு", "names": {"v4 gamma squeeze"}, "t0": "13:00", "rec": "32 · 72% · +₹12,693"},
    {"label": "V4 🥇 CQSMC PRO — 11:00–13:00", "names": {"v4 cqsmc pro"}, "t0": "11:00", "t1": "13:00", "rec": "16 · 69% · +₹10,036"},
    {"label": "🛢 🥇 CQSMC PRO (MCX) — 11:00-க்கு முன்", "names": {"cqsmc pro"}, "mcx": True, "t1": "11:00", "rec": "9 · 67% · +₹46,904"},
    {"label": "5-min ORB — 13:00-க்கு பிறகு", "names": {"5-min orb"}, "t0": "13:00", "rec": "70 · 51% · +₹37,409"},
    {"label": "Top Movers — 13:00-க்கு பிறகு", "names": {"top movers"}, "t0": "13:00", "rec": "30 · 67% · +₹42,902"},
]
WL_SHOW = [f"{r['label']}  ({r['rec']})" for r in WL_RULES]


def _is_mcx(c):
    return c.get("exch") == "MCX" or c.get("seg") in ("MCX", "COMMODITY") or "🛢" in str(c.get("source") or "")


def _wl_name(key):
    k = norm_src(key)
    return k[len("commodity "):] if k.startswith("commodity ") else k


def wl_rule(c, kind="calls"):
    """→ the rule this call belongs to, or None. Trident rows match by engine · lead; store calls by their PRIMARY source + slice filters."""
    if kind == "trident":
        k = f"{c.get('engine')} · {c.get('lead')}".lower()
        return next((r for r in WL_RULES if r.get("tri") and norm_src(r["tri"]) == norm_src(k)), None)
    nms = [_wl_name(c.get("source")), _wl_name(c.get("source_label"))] if c.get("source") else [_wl_name(c.get("source_label"))]
    tm = str(c.get("time") or "")[:5]
    sym = str(c.get("symbol") or "").upper()
    # An alias may recover an unknown module ID, never bypass the primary rule's slice.
    nm = next((n for n in nms if any(n in a.get("names", ()) for a in WL_RULES)), None)
    for r in WL_RULES:
        if nm not in r.get("names", ()):
            continue
        if r.get("mcx") and not _is_mcx(c):
            continue
        if not r.get("mcx") and _is_mcx(c):
            continue
        if r.get("side") and c.get("side") != r["side"]:
            continue
        if r.get("syms") and sym not in r["syms"]:
            continue
        if r.get("t0") and tm < r["t0"]:
            continue
        if r.get("t1") and tm >= r["t1"]:
            continue
        return r
    return None


def in_wl(kind, key):
    """name-level check (the slice filters need the call itself → wl_rule)."""
    if kind == "trident":
        return any(r.get("tri") == str(key).lower() for r in WL_RULES)
    k = _wl_name(key)
    return any(k in r.get("names", ()) for r in WL_RULES)


def is_pinned(kind, key, exact=False):
    return in_wl(kind, key)


def elite_sources(calls, tri_log, day, cfg=ELITE_CFG):
    """v198: live 30-day record per RULE (only calls inside the rule's slice count). A rule whose last 30 days turn negative
    (≥ 8 calls and net ≤ 0 or PF < 1) is marked OFF and stops feeding the Spider until it recovers."""
    import datetime as _dt
    d0 = str(_dt.date.fromisoformat(str(day)[:10]) - _dt.timedelta(days=cfg["days"]))
    by = defaultdict(list)
    for c in sorted(calls, key=lambda c: (str(c.get("date", "")), str(c.get("time", "")))):
        if c.get("kind") == "PICK" or c.get("status") in _CLOSED_BAD or c.get("pnl_lot") is None or str(c.get("date", "")) < d0:
            continue
        if (c.get("desk") or {}).get("verdict") == "SKIP":       # the Spider never takes a desk-SKIP call → it doesn't count in the record either
            continue
        r = wl_rule(c)
        if r:
            by[r["label"]].append(float(c["pnl_lot"]) - 60)
    for c in sorted(tri_log or [], key=lambda c: (str(c.get("date", "")), str(c.get("time", "")))):
        if c.get("status") in ("OPEN", None) or str(c.get("date", "")) < d0:
            continue
        r = wl_rule(c, "trident")
        if r:
            by[r["label"]].append(float(c.get("pnl") or 0) - 60)
    out = {}
    for r in WL_RULES:
        pn = by.get(r["label"], [])
        a = _agg(pn) if pn else {"n": 0, "win": None, "net": 0}
        pos, neg = sum(x for x in pn if x > 0), -sum(x for x in pn if x < 0)
        a["pf"] = round(pos / neg, 2) if neg > 0 else None
        off = a["n"] >= 8 and (a["net"] <= 0 or (a["pf"] is not None and a["pf"] < 1))
        out[r["label"]] = {"kind": "rule", "key": r["label"], **a, "pinned": True, "auto": not off, "off": off, "drop": off,
                           "why": (f"30 நாள்: {a['n']} closed · win {a['win'] if a['win'] is not None else '–'}% · PF {a['pf'] or '–'} · net ₹{a['net']:,}"
                                   + f" · (முழு record {r['rec']})" + (" · ⛔ கடைசி 30 நாள் நஷ்டம் → OFF" if off else ""))}
    return out


def _rec(elite, kind, key):
    """rule label → its record; a raw source / trident key → the record of the first rule with that name (slice not checked here)."""
    if key in elite:
        return elite[key]
    if kind == "trident":
        r = next((r for r in WL_RULES if r.get("tri") == str(key).lower()), None)
    else:
        k = _wl_name(key)
        r = next((r for r in WL_RULES if k in r.get("names", ())), None)
    return elite.get(r["label"]) if r else None


def silver_calls(calls, tri_log, elite, day, now_hm, cfg=ELITE_CFG):
    """v198: today's OPEN calls that sit INSIDE a winning-list rule (and the rule is not OFF)."""
    def age(tm):
        try:
            h, m = str(tm)[:5].split(":")
            H, M = now_hm.split(":")
            return (int(H) * 60 + int(M)) - (int(h) * 60 + int(m))
        except Exception:
            return 0
    out = []
    rows = [(c, wl_rule(c)) for c in calls if c.get("date") == day and c.get("kind") != "PICK"]
    rows += [(c, wl_rule(c, "trident")) for c in (tri_log or []) if c.get("date") == day]
    for c, r in rows:
        if not r:
            continue
        rec = elite.get(r["label"]) or {"n": 0, "win": None, "net": 0, "auto": True, "why": f"முழு record {r['rec']}"}
        tri = "tri" in r
        st = c.get("status")
        if c.get("exch") != "MCX" and now_hm > "15:30":
            continue
        if st not in ("OPEN", "T1 HIT", "RUNNING", "LIVE"):
            continue
        if (c.get("desk") or {}).get("verdict") == "SKIP":          # v198: the desk said SKIP → the Spider says SKIP too (BANKNIFTY 15-Dec)
            continue
        a = age(c.get("time"))
        if a > cfg["max_age"] and st == "OPEN" and _run_pct(c.get("entry"), c.get("ltp")) > cfg["chase"]:
            continue
        s, txt = entry_advice(c.get("entry"), c.get("sl"), c.get("targets"), c.get("ltp"), st)
        s, txt = money_gate(c.get("entry"), c.get("sl"), c.get("targets"), c.get("lot"), s, txt, cfg, mcx=_is_mcx(c))
        try:
            risk = c.get("risk") or round((float(c["entry"]) - float(c["sl"])) * float(c.get("lot") or 1))
        except Exception:
            risk = None
        if rec.get("off") or c.get("shadow"):
            s, txt = "MONITOR", ("WATCH · 30-day record paused · " + rec["why"]) if rec.get("off") else "WATCH · quality gate"
        if s in ("OK", "ENTRY"):
            from .fastfeed import price
            p, sl, lot, e = (price(c.get(k)) for k in ("ltp", "sl", "lot", "entry"))
            if not (lot and e and 0 < sl < p and p < price((c.get("targets") or [None])[0])):
                s, txt = "WAIT", "Live premium, lot or valid plan pending"
            elif (max(e, p) - sl) * lot > cfg["max_risk"]:
                s, txt = "BIG_RISK", "WATCH · 1 lot risk exceeds cap"
        out.append({"id": c.get("id"), "src": "trident" if tri else "calls", "source": r["label"], "symbol": c.get("market") if tri else c.get("symbol"),
                    "strike": c.get("strike"), "side": c.get("side"), "expiry": c.get("expiry"), "time": c.get("time"), "entry": c.get("entry"),
                    "sl": c.get("sl"), "targets": c.get("targets"), "ltp": c.get("ltp"), "lot": c.get("lot"), "risk": risk, "status": st,
                    "pnl": c.get("pnl") if tri else c.get("pnl_lot"), "exch": c.get("exch"), "token": c.get("token"), "contract": c.get("contract"),
                    "state": s, "advice": txt, "age": a, "rec": rec})
    out.sort(key=lambda x: (x["state"] not in ("ENTRY", "OK"), -(x["rec"].get("net") or 0), str(x["time"])))
    return out
