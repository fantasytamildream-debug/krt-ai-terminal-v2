"""FOOTDEX AI Guide (v247) — reads the footprint and talks on the chart, in simple Tamil.

Two layers
1. Rule guide (always on, free, deterministic): biggest buyer / seller clusters and stacked imbalances of the last hour,
   the nearest line above and below, what has to happen on a COMPLETED 5-min candle for a CE or PE setup, the live flow,
   and — when a signal is live — the footprint entry gate (TAKE / WAIT) and the break quality.
2. Claude (optional, only when the user presses "AI கிட்ட கேள்"): the same facts are sent to Claude, which explains them in
   Tamil and answers the user's question. Read-only, paper, limited per day (FOOTDEX_AI_MAX, default 40), needs
   ANTHROPIC_API_KEY in Render. Claude never places orders and is told never to promise profit.

Everything is ESTIMATED order flow from Angel snap quotes. A "TAKE" is rule agreement, not a promise.
"""
from __future__ import annotations

import json
import os
import time
from collections import Counter

from krt import footdex as F
from krt import footdex_pro as FP

AI = {"day": None, "n": 0, "last": {}}


def _k(x):
    x = abs(x)
    return f"{x / 1e5:.1f}L" if x >= 1e5 else f"{x / 1e3:.1f}k" if x >= 1e3 else f"{x:.0f}"


def entry_gate(tape, side, cfg):
    """Live footprint check at the moment of a paper entry: the last completed minute or the current minute must have delta
    with the trade, and the last two minutes must not hold a 3-level stacked imbalance against it."""
    d = 1 if side == "CE" else -1
    m = [a for a in list(tape.minutes)[-1:] if a.c is not None]
    cur = tape.current
    last = m[-1] if m else None
    dl = (last.delta if last else 0)
    dc = cur.delta if cur.c is not None else 0
    with_flow = dl * d > 0 or (dc * d > 0 and cur.total > 0)
    both = F.merge([x for x in (last, cur) if x is not None and x.c is not None]) if (last or cur.c is not None) else None
    opp = len(F.stacks(both, -d, cfg)[0]) if both and both.c is not None else 0
    ok = with_flow and opp < 3
    why = [("✓" if with_flow else "✗") + f" 1-min delta {'+' if (dl or dc) >= 0 else ''}{_k(dl or dc)} {'with' if with_flow else 'against'} the trade",
           ("✓" if opp < 3 else "✗") + f" opposite stacked imbalance {opp} level(s)"]
    return ok, why


def clusters(tape, n=12):
    bars = FP.five(tape, n)
    w = tape.width
    buy, sell, tb, ts = Counter(), Counter(), {}, {}
    stacks = []
    for b in bars:
        for k, v in b.levels.items():
            buy[k] += v[1]
            sell[k] += v[0]
            if v[1] >= tb.get(k, (0, 0))[1]:
                tb[k] = (b.start // 300 * 300, v[1])
            if v[0] >= ts.get(k, (0, 0))[1]:
                ts[k] = (b.start // 300 * 300, v[0])
        for d in (1, -1):
            keys = [k for k, _ in FP.diag(b, d, FP.CFG["imb_ratio"], FP.CFG["imb_min"])]
            run, best = [], []
            for k in keys:
                run = run + [k] if run and k == run[-1] + 1 else [k]
                best = run if len(run) > len(best) else best
            if len(best) >= 3:
                stacks.append(dict(side="BUY" if d > 0 else "SELL", lo=F.price(best[0] * w), hi=F.price((best[-1] + 1) * w),
                                   t=b.start // 300 * 300, n=len(best)))

    def zones(side, when):
        """Dominance, not raw volume: a buyer zone needs buy ≥ 1.3 × sell at that price (and the reverse for sellers),
        so the POC (heavy on both sides) is not called a buyer AND a seller zone."""
        out = []
        net = Counter({k: (buy[k] - sell[k]) if side == "BUY" else (sell[k] - buy[k]) for k in set(buy) | set(sell)})
        for k, v in net.most_common(8):
            a, b_ = (buy[k], sell[k]) if side == "BUY" else (sell[k], buy[k])
            if v <= 0 or a < 1.3 * max(1, b_) or any(abs(k - z["k"]) <= 1 for z in out):
                continue
            out.append(dict(k=k, side=side, lo=F.price(k * w), hi=F.price((k + 1) * w), vol=a, net=v, t=when.get(k, (None,))[0]))
            if len(out) == 2:
                break
        return out
    return zones("BUY", tb), zones("SELL", ts), stacks[-4:], bars


def guide(engine, sym, now=None):
    now = now or time.time()
    tape = engine.tapes.get(sym)
    if not tape:
        return dict(ok=False, msg="Live ticks இன்னும் வரவில்லை — guide காத்திருக்கிறது.")
    bz, sz, st, bars = clusters(tape)
    if len(bars) < 2:
        return dict(ok=False, msg="2 முடிந்த 5-min candle தேவை — guide இன்னும் கற்றுக்கொள்கிறது.")
    ltp = tape.latest.ltp
    lv = FP.levels(tape)
    msgs, lines, marks = [], [], []
    for z in bz:
        msgs.append(dict(side="BUY", ta=f"🟢 {F.price(z['lo']):g}–{F.price(z['hi']):g}-ல் buyers அதிகம் ({_k(z['vol'])} வாங்குதல், விற்பனையை விட {_k(z['net'])} அதிகம், கடைசி 1 மணி) — இது support. "
                                     f"இதற்கு கீழ் 5-min close ஆனால் buyers தோற்றார்கள் → PE பக்கம் பார்க்கலாம்."))
        if z["t"]:
            marks.append(dict(t=int(z["t"] + 19800), side="BUY", text=f"B {_k(z['vol'])}", price=z["lo"]))
    for z in sz:
        msgs.append(dict(side="SELL", ta=f"🔴 {F.price(z['lo']):g}–{F.price(z['hi']):g}-ல் sellers அதிகம் ({_k(z['vol'])} விற்பனை, வாங்குதலை விட {_k(z['net'])} அதிகம்) — இது resistance. "
                                      f"இதை 5-min close-ல் மேலே உடைத்தால் sellers தோற்றார்கள் → CE பக்கம் பார்க்கலாம்."))
        if z["t"]:
            marks.append(dict(t=int(z["t"] + 19800), side="SELL", text=f"S {_k(z['vol'])}", price=z["hi"]))
    for s in st:
        msgs.append(dict(side=s["side"], ta=("🟩 Stacked BUYERS " if s["side"] == "BUY" else "🟥 Stacked SELLERS ") +
                         f"{s['lo']:g}–{s['hi']:g} ({s['n']} வரிசை, {F.clock(s['t']).strftime('%H:%M')}) — " +
                         ("buyers ஆக்ரோஷமாக வாங்கிய இடம்; திரும்ப வந்தால் support." if s["side"] == "BUY" else "sellers ஆக்ரோஷமாக விற்ற இடம்; திரும்ப வந்தால் resistance.")))
    above = sorted([x for x in [lv.get("vah"), lv.get("poc"), lv.get("day_high"), lv.get("or_high")] + [z["hi"] for z in sz] if x and x > ltp + tape.width])
    below = sorted([x for x in [lv.get("val"), lv.get("poc"), lv.get("day_low"), lv.get("or_low")] + [z["lo"] for z in bz] if x and x < ltp - tape.width], reverse=True)
    up_line = above[0] if above else None
    dn_line = below[0] if below else None
    b = bars[-1]
    tot = b.total or 1
    bp = sum(v[1] for v in b.levels.values())
    sp = sum(v[0] for v in b.levels.values())
    cls = bp + sp or 1
    flow = "BUYERS" if bp / cls >= .55 else "SELLERS" if bp / cls <= .45 else "BALANCED"
    live = engine.live if engine.live and engine.live.get("symbol") == sym else None
    verdict = None
    if live:
        d = 1 if live["side"] == "CE" else -1
        ok, why = entry_gate(tape, live["side"], engine.cfg)
        bq = []
        L = live.get("break_level")
        if L is not None:
            post = [x for x in bars if x.start // 300 * 300 > (live.get("bar_t") or 0)]
            if post:
                x = post[-1]
                beyond = sum(sum(v) for k, v in x.levels.items() if (k * tape.width - L) * d >= 0)
                bq = [("✓" if (x.c - L) * d > 0 else "✗") + f" 5-min close {x.c:g} {'beyond' if (x.c - L) * d > 0 else 'not beyond'} {L:g}",
                      ("✓" if x.delta * d > 0 else "✗") + f" break candle delta {'+' if x.delta >= 0 else ''}{_k(x.delta)}",
                      ("✓" if beyond >= .5 * (x.total or 1) else "✗") + f" volume beyond the line {100 * beyond / (x.total or 1):.0f}%"]
        verdict = dict(gate="TAKE" if ok else "WAIT", why=why, break_quality=bq,
                       ta=("✅ Footprint சரி: இப்போது flow " + ("வாங்கும்" if d > 0 else "விற்கும்") + " பக்கம் — range-க்குள் இருந்தால் paper entry OK.") if ok else
                          "⏳ Footprint இன்னும் எதிர் — 1 நிமிஷ delta திரும்பும் வரை காத்திரு. Entry தானாக நிற்கும்.")
        lines.append(dict(price=L, side=live["side"], text=("▲ BREAK ABOVE " if d > 0 else "▼ BREAK BELOW ") + f"{L:g} → {live['side']}"))
        head = (f"{'🟢' if d > 0 else '🔴'} {live['symbol']} {live.get('strike'):g} {live['side']} setup live · {live.get('break_state') or ''} · "
                f"premium ₹{live.get('trigger')}–₹{live.get('ceiling')} · SL ₹{live.get('sl')}")
    else:
        if up_line:
            lines.append(dict(price=up_line, side="CE", text=f"▲ {up_line:g} 5m close மேல் → CE"))
        if dn_line:
            lines.append(dict(price=dn_line, side="PE", text=f"▼ {dn_line:g} 5m close கீழ் → PE"))
        head = (f"இப்போது {ltp:g}. " + (f"மேலே {up_line:g} ({_line_name(up_line, lv, sz)}) 5-min close-ல் உடைந்தால் CE பக்கம்; " if up_line else "") +
                (f"கீழே {dn_line:g} ({_line_name(dn_line, lv, bz)}) உடைந்தால் PE பக்கம். " if dn_line else "") +
                "நடுவில் இருக்கும்வரை trade வேண்டாம்.")
    flow_ta = (f"கடைசி 5 நிமிஷம்: buyers {100 * bp / cls:.0f}% / sellers {100 * sp / cls:.0f}% · delta {'+' if b.delta >= 0 else '−'}{_k(b.delta)} → "
               + {"BUYERS": "வாங்கும் அழுத்தம்.", "SELLERS": "விற்கும் அழுத்தம்.", "BALANCED": "சமநிலை — காத்திரு."}[flow])
    try:
        board = break_board(engine, tape, up_line, dn_line, now)
    except Exception:
        board = None
    return dict(ok=True, symbol=sym, ltp=ltp, head=head, flow=flow, flow_ta=flow_ta, messages=msgs[:7], lines=lines, marks=marks,
                zones=bz + sz, stacks=st, verdict=verdict, t=now, board=board,
                note="Rule guide from ESTIMATED footprint (Angel snap quote). Lines = conditions, not orders. Paper only.")


def _line_name(x, lv, zs):
    for k, nm in (("vah", "VAH"), ("val", "VAL"), ("poc", "POC"), ("day_high", "day high"), ("day_low", "day low"), ("or_high", "OR high"), ("or_low", "OR low")):
        if lv.get(k) == x:
            return nm
    return "footprint zone" if any(z["lo"] == x or z["hi"] == x for z in zs) else "level"


def context(engine, sym, now):
    tape = engine.tapes.get(sym)
    g = guide(engine, sym, now)
    out = dict(symbol=sym, time_ist=F.clock(now).strftime("%Y-%m-%d %H:%M:%S"), guide=g)
    if tape:
        out["contract"] = tape.contract.contract
        out["levels"] = {k: v for k, v in FP.levels(tape).items() if k in ("poc", "vah", "val", "vwap", "developing_poc", "prev", "day_high", "day_low", "or_high", "or_low", "hvn", "lvn")}
        fp = FP.footprint(engine, tape, "5", 6)
        out["last_5m_candles"] = [{k: c[k] for k in ("t", "o", "h", "l", "c", "total", "buy", "sell", "delta", "delta_pct", "cvd", "max_imb", "poc", "buy_imb", "sell_imb")} for c in fp["candles"]]
        out["detections_on"] = [x["k"] + " (" + x["side"] + ")" for x in FP.detections(tape, FP.five(tape), None, now) if x["on"]]
    if engine.live:
        r = engine.live
        out["live_signal"] = {k: r.get(k) for k in ("symbol", "side", "status", "strategy", "contract", "strike", "expiry", "trigger", "ceiling", "sl", "targets",
                                                   "break_level", "break_state", "fut_plan", "score", "strong", "ltp", "entry", "mark")}
    oi = engine.oi.get(sym)
    if oi and oi.get("ok"):
        out["oi"] = {k: oi.get(k) for k in ("pcr", "bias", "top_call", "top_put", "signals", "dte")}
    return out


SYS = ("You are the FOOTDEX AI guide inside the KRT Terminal (NSE / MCX options, PAPER trading). You read ONLY the JSON facts given: "
       "an ESTIMATED footprint from Angel One snap quotes (buy = ask-side, sell = bid-side volume per price), volume profile levels, "
       "the rule guide, a live paper signal if any, and option OI. Explain in SIMPLE TAMIL (Tamil script, short sentences, numbers as digits): "
       "1) where buyers and where sellers came in (prices and volumes), 2) what that means, 3) the exact condition on a COMPLETED 5-minute candle "
       "that would make a CE setup and the one for a PE setup (line, stoploss line, the first target level from the facts), 4) if a live signal exists: "
       "take / wait and why. Then answer the user's question. Rules: never invent prices that are not in the facts; never promise profit or give a win "
       "probability; say clearly that the footprint is estimated and this is paper trading; if data is missing, say so; max 160 words.")


def ask(engine, sym, q, now=None, _post=None):
    now = now or time.time()
    key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not key and not _post:
        return dict(ok=False, msg="Render → Environment-ல ANTHROPIC_API_KEY இல்லை — rule guide மட்டும் வேலை செய்யும்.")
    day = F.day(now)
    if AI["day"] != day:
        AI.update(day=day, n=0)
    mx = int(os.environ.get("FOOTDEX_AI_MAX", "40"))
    if AI["n"] >= mx:
        return dict(ok=False, msg=f"இன்றைய AI limit {mx} முடிந்தது — rule guide தொடர்ந்து வேலை செய்யும்.")
    with engine.lock:
        ctx = context(engine, sym, now)
    body = {"model": os.environ.get("FOOTDEX_AI_MODEL", os.environ.get("AGENT_MODEL", "claude-sonnet-5-5")), "max_tokens": 1200, "system": SYS,
            "messages": [{"role": "user", "content": "FACTS:\n" + json.dumps(ctx, ensure_ascii=False, default=str)[:24000] +
                          "\n\nUSER QUESTION: " + (q or "இந்த chart-ல் இப்போ என்ன செய்யலாம்?")[:400]}]}
    AI["n"] += 1
    try:
        if _post:
            res = _post(body)
        else:
            import urllib.request
            req = urllib.request.Request(os.environ.get("FABLE_API_URL", "https://api.anthropic.com/v1/messages"), data=json.dumps(body).encode(), method="POST",
                                         headers={"content-type": "application/json", "x-api-key": key, "anthropic-version": "2023-06-01"})
            with urllib.request.urlopen(req, timeout=60) as r:
                res = json.loads(r.read().decode())
    except Exception as exc:
        return dict(ok=False, msg="AI call failed: " + type(exc).__name__)
    txt = "".join(b.get("text", "") for b in res.get("content") or [] if b.get("type") == "text").strip()
    out = dict(ok=True, text=txt or "பதில் இல்லை", t=now, used=AI["n"], max=mx, model=body["model"],
               label="🤖 Claude AI read of the FOOTDEX facts — estimated footprint, paper only, not advice")
    AI["last"][sym] = out
    return out


def _atr5(bars, n=14):
    trs = [max(b.h - b.l, abs(b.h - a.c), abs(b.l - a.c)) for a, b in zip(bars[-n - 1:-1], bars[-n:])]
    return sum(trs) / len(trs) if trs else 0


def break_board(engine, tape, up_line, dn_line, now):
    """v253 indication board: after a CONFIRMED 5-min break → direction + T1/T2/T3 (1R/2R/3R, R = ATR14) with the historical
    reach % of the same kind of break (footdex_reach). Before a break → both sides' preview at the key lines."""
    from krt import footdex_pro as FP, footdex_reach as FR
    bars = FP.five(tape, 30)
    R = _atr5(bars)
    if not bars or not R:
        return None
    od = FR.odds(engine, tape.contract.symbol, now)
    ltp = tape.latest.ltp

    def plan(side, base, entry):
        d = 1 if side == "UP" else -1
        o = od.get(side) or {}
        T = []
        for k in range(3):
            px = round(entry + d * (k + 1) * R, 2)
            T.append(dict(k=k + 1, price=px, p=(o.get("p") or [None] * 3)[k], hit=(ltp - px) * d >= 0))
        return dict(side=side, opt="CE" if d > 0 else "PE", level=round(base, 2), entry=round(entry, 2), sl=round(entry - d * R, 2),
                    R=round(R, 2), targets=T, n=o.get("n", 0), enough=bool(o.get("enough")), stop=o.get("stop"))
    ev = [e for e in tape.__dict__.get("edge_events", []) if e["kind"] == "CONFIRMED BREAK" and now - (e["t"] + 300) <= 1800]
    if ev:
        e = ev[-1]
        side = "UP" if e["side"] == "CE" else "DN"
        P = plan(side, e["price"], e["close"])
        d = 1 if side == "UP" else -1
        failed = (ltp - P["sl"]) * d < 0
        P.update(state="FAILED" if failed else "ACTIVE", t=e["t"], line=e.get("line"),
                 ta=("❌ Break தோல்வி — விலை SL-க்கு திரும்பியது" if failed else
                     ("🚀 மேலே போகிறது" if d > 0 else "🔻 கீழே போகிறது") + f" — {e.get('line')} {e['price']:g} உடைந்தது (5-min close {e['close']:g})"))
        return dict(mode="BREAK", active=P, src=od.get("src"), days=od.get("days"), rule=od.get("rule"),
                    odds={k: (od.get(k) or {}).get("p") for k in ("UP", "DN")})
    pre = []
    if up_line:
        pre.append(dict(plan("UP", up_line, up_line), ta=f"▲ {up_line:g}-க்கு மேல் 5-min close ஆனால்"))
    if dn_line:
        pre.append(dict(plan("DN", dn_line, dn_line), ta=f"▼ {dn_line:g}-க்கு கீழ் 5-min close ஆனால்"))
    return dict(mode="WAIT", pre=pre, src=od.get("src"), days=od.get("days"), rule=od.get("rule"),
                odds={k: (od.get(k) or {}).get("p") for k in ("UP", "DN")})
