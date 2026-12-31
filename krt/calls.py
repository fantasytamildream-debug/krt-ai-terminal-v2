"""எல்லா calls: Jackpot, Intraday, Swing 5D/10D — original levels freeze, தினமும் track, profit/loss history."""
import re
import os
import sys
import time
import threading
import pandas as pd
from .config import load_settings
from .store import STORE
from .paper import quote as paper_quote
from .telegram import send as tg

class TracedLock:
    """v136: a normal lock that remembers WHO holds it and since when — so 'server busy' can name the slow code."""

    def __init__(self):
        self._l = threading.Lock()
        self.owner = self.since = self.where = None

    def acquire(self, blocking=True, timeout=-1):
        ok = self._l.acquire(blocking, timeout)
        if ok:
            try:
                f = sys._getframe(1)
                if f.f_code.co_name == "__enter__":
                    f = f.f_back
                self.where = f"{os.path.basename(f.f_code.co_filename)}:{f.f_lineno} {f.f_code.co_name}"
            except Exception:
                self.where = "?"
            self.owner, self.since = threading.current_thread().name, time.time()
        return ok

    def release(self):
        self.owner = self.since = None
        self._l.release()

    def locked(self):
        return self._l.locked()

    def __enter__(self):
        self.acquire()
        return self

    def __exit__(self, *a):
        self.release()

    def held(self):
        s = self.since
        return {"s": int(time.time() - s), "by": self.owner, "at": self.where} if s else None


CALLS_LOCK = TracedLock()

OPEN = ("OPEN", "T1 HIT", "T2 HIT", "T3 HIT", "T4 HIT")
INTRA = ("JACKPOT", "INTRADAY", "GAMMA", "ELITE", "POWER-A", "POWER-B", "ALL ROUNDER", "MACHINE", "V4", "PICK", "GOKI", "MOVERS", "BREAKOUT", "ORB", "VOI", "AIPICK", "STRONG", "MONEYM", "INDEXJP", "CHART", "MANNAN-IDX", "MANNAN-STK", "NEWS", "PREBRK", "DSK", "FOOTPRINT", "COMBO", "MANNAN-GU")
SKIPPED = {"day": None, "n": 0, "items": [], "log": []}


def calibrate_plan(source, plan):
    """≥20 closed calls உள்ள setup-க்கு: premium targets = வரலாற்றில் 60% / 40% / 20% calls அடைந்த max லாப % அளவு."""
    cal = (STORE.data or {}).get("calib", {}).get(source)
    if not cal or not plan or not plan.get("entry"):
        return plan
    e = plan["entry"]
    plan["model_targets"] = plan["targets"]
    plan["targets"] = [round(round(e * (1 + q / 100) / 0.05) * 0.05, 2) for q in cal["t_pct"]]
    plan["calibrated"] = f"{source}: {cal['n']} closed calls அடிப்படையில்"
    return plan


def _f(x):
    try:
        return float(x)
    except Exception:
        return 0.0


MARKET = {"trend": None}

# V5 ₹ rules (user): intraday SL max ₹2,500 · T1 ₹2,000 (premium கஷ்டம்னா ₹1,500) · T2 ₹4,000 · T3 ₹6,000
#                   holding  SL max ₹4,000 · T1 ₹5,000 · T2 ₹8,000 · T3 ₹12,000
# Exit rule எல்லா calls-க்கும் ஒன்றே: SL hit → exit · T1 → SL entry+₹1,000 · T2 → SL T1 · T3 → exit. Time stop / invalidation இல்லை.
RUPEE = {"intra": {"max_sl": 2500, "t": (2000, 4000, 6000), "t1_alt": 1500, "max_t1_move": 35, "min_sl_pct": 8},
         "hold": {"max_sl": 4000, "t": (5000, 8000, 12000), "t1_alt": None, "max_t1_move": 60, "min_sl_pct": 8}}
SIMPLE_EXIT = True
LOCK_RS = 1000          # V5.1: T1 hit ஆனா SL → entry + ₹1,000/lot (profit lock) — T1 ஆன call நஷ்டத்தில் முடியாது


def lock_price(entry, t1, lot):
    """T1 பின் புது SL (profit lock): entry-க்கும் T1-க்கும் நடு (50%), குறைஞ்சது ₹1,000/lot — T1-க்கு கீழே.
    உதா: entry 143, T1 182 → SL ≈ 162.5 (மறுபடி கீழே வந்தாலும் லாபம்)."""
    try:
        gap = float(t1) - float(entry)
        if gap <= 0:
            return entry
        lk = entry + max(0.5 * gap, min(LOCK_RS / float(lot), 0.8 * gap))
        return round(round(lk / 0.05) * 0.05, 2)
    except Exception:
        return entry


def relock(c, when=None):
    """பழைய rule-ல் (SL → entry) trail ஆன calls-ஐ புது lock rule-க்கு மாற்றும்.
    Open: SL-ஐ lock-க்கு உயர்த்தும். Closed 'TRAIL SL' (T1 மட்டும், ≤₹0): விலை T1 → கீழே வந்ததால் lock விலையை கடந்திருக்கும் → lock-ல் exit என re-calc."""
    try:
        t1_hit = any(h.startswith("T1 ") for h in c.get("hits") or [])
        if not t1_hit or not c.get("targets"):
            return False
        lk = lock_price(c["entry"], c["targets"][0], c.get("lot"))
        t2_hit = any(h.startswith("T2 ") for h in c.get("hits") or [])
        if c["status"] in OPEN and not t2_hit and c["sl"] < lk:
            c["sl"] = lk
            c.setdefault("revisions", []).append({"t": when or "", "sl": lk, "why": "T1 → SL lock (V5.2 upgrade)"})
            return True
        if c["status"] == "TRAIL SL" and not t2_hit and (c.get("pnl_lot") or 0) <= 0 and not c.get("recalc"):
            c["exit"], c["sl"] = lk, lk
            c["pnl_lot"] = round((lk - c["entry"]) * c["lot"])
            c["recalc"] = "V5.2 lock rule-ல் மறு கணக்கு (T1 பின் SL = entry–T1 நடு)"
            return True
    except Exception:
        return False
    return False


def _r05(x):
    return round(round(x / 0.05) * 0.05, 2)


def rupee_plan(entry, sl, lot, hold):
    """→ (sl, targets, risk, codes). SL-ஐ ₹ cap-க்குள் கொண்டுவரும்; targets = ₹ அடிப்படையில்."""
    R = RUPEE["hold" if hold else "intra"]
    codes = []
    if not entry or not lot:
        return sl, [], 0, codes
    sl = sl if (sl and sl < entry) else _r05(entry * 0.7)
    if (entry - sl) * lot > R["max_sl"]:
        import math
        sl = round(math.ceil((entry - R["max_sl"] / lot) / 0.05 - 1e-9) * 0.05, 2)   # cap-க்குள் (மேல் round)
    sl = max(0.05, sl)
    t = list(R["t"])
    if R["t1_alt"] and (t[0] / lot) / entry * 100 > 25:
        t[0] = R["t1_alt"]
    tg_ = []
    for x in t:
        v = _r05(entry + x / lot)
        if tg_ and v <= tg_[-1]:
            v = _r05(tg_[-1] + 0.05)
        tg_.append(max(v, _r05(entry + 0.05)))
    if (tg_[0] / entry - 1) * 100 > R["max_t1_move"]:
        codes.append("T1_UNREALISTIC")
    if (entry - sl) / entry * 100 < R["min_sl_pct"]:
        codes.append("SL_TIGHT")
    return sl, tg_, round((entry - sl) * lot), codes
TREND_SRC = {"Breakout/Breakdown", "5-min ORB", "Elite intraday", "Volume+OI", "All rounder"}
PULLBACK_SRC = {"Breakout/Breakdown", "5-min ORB", "Elite intraday", "Volume+OI"}
QCODE_TXT = {"Q_IDX_COUNTER": "Index call against the day's direction", "Q_BAD_PLAN": "Broken plan (SL too far / T1 too small)", "Q_REMOVED": "Module நீக்கப்பட்டது", "Q_MODULE_PAUSED": "Module auto-pause (charges சேர்த்து நஷ்டம்)", "Q_LEARNED": "Learned filter (இந்த condition-ல் நஷ்டம்)", "Q_OPEN_NOISE": "9:45 முன் (opening noise)", "Q_LATE": "2:30 பிறகு", "Q_SL_TIGHT": "SL மிக நெருக்கம் (<15%)",
             "Q_COUNTER": "NIFTY எதிர் side", "Q_DUP": "அதே stock இன்று ஏற்கனவே call", "Q_DAY_MAX": "இன்றைய max calls",
             "Q_DAY_STOP": "இன்றைய loss limit", "Q_SL_STREAK": "தொடர் 3 SL — pause",
             "RVOL_LT_15": "Volume 1.5×-க்கு கீழ் — trend இல்லை", "SL_TIGHT": "Lot பெரிசு — ₹ SL cap-க்கு SL மிக நெருக்கம் (noise-ல் அடிக்கும்)", "DAILY_TOTAL": "இன்றைய மொத்த intraday calls limit முடிந்தது",
             "TIME_OPEN_NOISE": "9:30-க்கு முன் (noise)", "TIME_LUNCH": "11:30–1:15 lunch chop", "AFTER_2PM": "2 PM-க்கு பிறகு",
             "RANGE_DAY": "Range நாள் — breakout off", "COUNTER_TREND": "Market direction எதிர்", "RVOL_LT_2": "Volume 2×-க்கு கீழ்",
             "SPREAD_GT_2": "Spread 2%-க்கு மேல்", "ONE_PER_STOCK": "இந்த stock-க்கு இன்று ஏற்கனவே call", "DAILY_MAX": "இன்று max calls முடிந்தது",
             "SL_STREAK": "தொடர்ந்து 2 SL — இன்று stop", "NIFTY_FLAT": "NIFTY flat (±0.15%) — direction இல்லை",
             "RISK_CAP": "1 lot risk ₹2,500-க்கு மேல்", "T1_UNREALISTIC": "T1-க்கு stock அதிகம் போகணும்", "DAILY_LOSS_STOP": "இன்றைய loss limit தாண்டியது",
             "C_BIGRISK": "grade C + 1 lot risk ₹4,000-க்கு மேல்"}


def _qcfg():
    q = load_settings().get("quality") or {}
    return {"enabled": q.get("enabled", True), "min_rvol": q.get("min_rvol", 2.0), "max_calls": 10 ** 6,          # v107: no daily cap
            "max_spread": q.get("max_spread_pct", 2.0), "pullback": q.get("pullback_entry", True)}


def _regime_side():
    try:
        from .sniper import REGIME
    except Exception:
        REGIME = {}
    if REGIME.get("state") == "TRENDING":
        return {"UP": "CE", "DOWN": "PE"}.get(REGIME.get("dir"))
    if REGIME.get("state") in ("RANGE", "HIGH-VOL"):
        return None
    return {"TRENDING UP": "CE", "TRENDING DOWN": "PE"}.get(MARKET.get("trend"))


def quality_gate(c, calls, now):
    """V3.1 call quality rules. Fail ஆனா call main list-ல் வராது — shadow-ல் (பழைய rule) track ஆகும்."""
    q = _qcfg()
    if not q["enabled"]:
        return []
    codes, mins, intra = [], now.hour * 60 + now.minute, not c.get("hold_until")
    if intra:
        if mins < 9 * 60 + 30:
            codes.append("TIME_OPEN_NOISE")
        elif 11 * 60 + 30 <= mins < 13 * 60 + 15:
            codes.append("TIME_LUNCH")
        elif mins >= 14 * 60:
            codes.append("AFTER_2PM")
    if c["source"] in TREND_SRC:
        side = _regime_side()
        if side is None:
            np_ = MARKET.get("nifty_pct")     # V6: range / unclear நாளில் எல்லா trend setups-க்கும் NIFTY இன்றைய direction போதும்
            side = "CE" if (np_ or 0) >= 0.15 else "PE" if (np_ or 0) <= -0.15 else None
            if side is None:
                # NIFTY flat: stock-க்கு volume ≥2× இருந்தா மட்டும் (B), இல்லைன்னா range day (C)
                codes.append("NIFTY_FLAT" if (c.get("vol_ratio") or 0) >= 2 else "RANGE_DAY")
            elif side != c["side"]:
                codes.append("COUNTER_TREND")
        elif side is None:
            codes.append("RANGE_DAY")
        elif side != c["side"]:
            codes.append("COUNTER_TREND")
        if c.get("vol_ratio") is not None and c["vol_ratio"] < 1.5:
            codes.append("RVOL_LT_15")          # V5: volume இல்லாத breakout = trend இல்லை → Grade C
        elif c.get("vol_ratio") is not None and c["vol_ratio"] < q["min_rvol"]:
            codes.append("RVOL_LT_2")
    if (c.get("spread_pct") or 0) > q["max_spread"]:
        codes.append("SPREAD_GT_2")
    if intra:
        # max calls / one-per-stock / SL streak — Grade A calls (நீங்க எடுப்பவை) மட்டும் எண்ணு
        main = [x for x in calls.values() if x["date"] == c["date"] and not x.get("shadow") and not x.get("hold_until")
                and x.get("grade", "A") == "A"]
        if any(x["symbol"] == c["symbol"] for x in main):
            codes.append("ONE_PER_STOCK")
        if not QV6.get("no_limits") and len(main) >= q["max_calls"]:          # v264 (from the ChatGPT patch): no daily cap when no_limits
            codes.append("DAILY_MAX")
        closed = sorted([x for x in main if x["status"] not in OPEN], key=lambda x: x.get("exit_time") or "")
        if not QV6.get("no_limits") and len(closed) >= 2 and all(x["status"] == "SL HIT" for x in closed[-2:]):
            codes.append("SL_STREAK")
    return codes


def _reject(day, kind, src, r, opt, code, now=None, extra=""):
    """Rejected signal-க்கு reason code பதிவு (Today tab-ல் தெரியும்)."""
    if SKIPPED["day"] != day:
        SKIPPED.update(day=day, n=0, items=[], log=[])
    k = f"{kind}|{r.get('symbol')}|{(opt or {}).get('contract')}|{code}"
    if k in SKIPPED["items"]:
        return
    SKIPPED["items"].append(k)
    SKIPPED["n"] += 1
    SKIPPED["log"].append({"time": now.strftime("%H:%M") if now is not None else "", "kind": kind, "source": src,
                           "symbol": r.get("symbol"), "contract": (opt or {}).get("contract"), "code": code, "detail": extra})
    del SKIPPED["log"][:-400]


def _new(kind, src, r, opt, now, day, hold=0, session=None):
    p = (opt or {}).get("plan")
    if not p or not opt.get("token"):
        return None
    if hold and p.get("risk") is not None:   # Holding (swing / elite hold / pattern): தனி risk cap (default ₹5,000)
        try:
            from .config import load_settings as _ls
            cap_h = (_ls().get("risk") or {}).get("max_risk_holding", 5000)
        except Exception:
            cap_h = 5000
        p = dict(p, risk_ok=p["risk"] <= cap_h)
    force_ = []
    if p.get("risk_ok") is False:      # V3.2: skip இல்லை — Grade C-ஆ வரும் (risk காட்டும்)
        force_.append("RISK_CAP")
    cid = f"{day}|{kind}|{r['symbol']}|{opt['contract']}"
    if not p.get("calibrated") and (STORE.data or {}).get("calib", {}).get(src) and kind not in ("GAMMA", "MACHINE", "GU-CLASSIC", "PICK"):
        p = calibrate_plan(src, dict(p))
    if not p.get("money") and r.get("price"):   # safety net — எல்லா calls-க்கும் ₹ targets
        try:
            from .optmath import money_targets
            p = money_targets(dict(p), opt.get("lot"), r["price"], opt.get("strike"), opt.get("expiry"), opt.get("type"),
                              now.to_pydatetime() if hasattr(now, "to_pydatetime") else now, None, not hold)
        except Exception:
            pass
    sl_, tg_, risk_, rc_ = (None, [], 0, []) if p.get("v4") else rupee_plan(p.get("entry"), p.get("sl"), opt.get("lot"), bool(hold))
    if tg_:
        p = dict(p, sl=sl_, targets=tg_, risk=risk_, risk_ok=True, rupee=True)
        force_ = [x for x in force_ if x != "RISK_CAP"] + rc_
    elif p.get("reward_ok") is False:
        force_.append("T1_UNREALISTIC")
    try:
        from .sniper import REGIME as _RG
        reg_ = (_RG.get("state") or "") + (" " + _RG["dir"] if _RG.get("dir") else "")
    except Exception:
        reg_ = ""
    c = {"force_codes": force_, "ver": "V3.2", "regime": reg_ or None, "spread_pct": opt.get("spread_pct"), "vol_ratio": r.get("vol_ratio"),
         "trail_after_t1": True, "trail_after_t2": True,       # T1 → SL entry, T2 → SL T1, T3 → exit
         "time_stop": None, "id": cid, "kind": kind, "source": src, "date": day, "time": now.strftime("%H:%M"),
         "symbol": r["symbol"], "side": opt["type"], "contract": opt["contract"], "token": opt["token"],
         "exch": opt["exch"], "strike": opt["strike"], "expiry": opt["expiry"], "lot": opt["lot"],
         "ul_price": r.get("price"), "ul_sl": r.get("sl"), "ul_targets": r.get("targets"),
         "entry": p["entry"], "sl": p["sl"], "targets": p["targets"], "risk": p["risk"], "risk_ok": p["risk_ok"],
         "score": r.get("score"), "stars": r.get("stars"), "confidence": r.get("confidence") or f"{r.get('stars', 0)}★",
         "reasons": r.get("reasons") or ([f"{'+'.join(r['levels'])} break"] if r.get("levels") else []),
         "ltp": p["entry"], "status": "OPEN", "hits": [], "exit": None, "exit_time": None, "pnl_lot": 0,
         "calibrated": bool(p.get("calibrated"))}
    if hold:
        c["hold_days"] = hold
        c["hold_until"] = str(pd.bdate_range(session, periods=hold + 1)[-1].date())
    try:
        if not (0 < float(c["sl"]) < float(c["entry"]) < float(c["targets"][0])):
            return None            # Entry ≤ SL / negative RR plan → call இல்லை
    except Exception:
        return None
    c["sl0"] = c["sl"]
    c["signal_time"] = now.strftime("%Y-%m-%d %H:%M")
    try:
        from .ai import feats as _feats
        c["feat"] = r.get("feat") or _feats(src, c["side"], c["time"], score=r.get("score"), vol=r.get("vol_ratio"), vel=r.get("vel"),
                                            pos=r.get("pos"), oi=r.get("oi"), nifty_pct=MARKET.get("nifty_pct"), symbol=c["symbol"])
    except Exception:
        pass
    try:
        c["desk"] = ai_desk(c, now)                     # 🤖 v166: 5 AI agents vote on every call (voice speaks only TAKE)
    except Exception:
        pass
    try:                                               # v266: strike was changed to fit the ₹18k–20k budget → say so on the card
        if (opt or {}).get("budget_note"):
            c["budget_note"] = opt["budget_note"]
            c.setdefault("risk_warn", []).append("💰 " + opt["budget_note"])
    except Exception:
        pass
    try:                                               # v264: 1-lot cost above the ₹20,000 paper budget → warning only (no block)
        cost_ = float(c.get("entry") or 0) * float(c.get("lot") or 0)
        if cost_ > PAPER_BUDGET:
            c["budget_warn"] = round(cost_)
            c.setdefault("risk_warn", []).append(f"⚠ 1 lot செலவு ₹{cost_:,.0f} > ₹{PAPER_BUDGET:,} budget (paper — block இல்லை)")
    except Exception:
        pass
    why = quality_v6(c, now)
    if why and why[0] in SHADOW_CODES:
        c.update(shadow=True, shadow_why=why[1], shadow_code=why[0])     # main list-ல் வராது · paper-ல் track ஆகும் → optimizer recover பார்க்கும்
        return c
    if why:
        try:
            _reject(c["date"], c["kind"], c["source"], c, {"contract": c["contract"]}, why[0], now, why[1])
        except Exception:
            pass
        return None
    return c


# 🛡 QUALITY MODE V6 — எல்லா modules-க்கும் ஒரே gate (✋ My pick தவிர). நோக்கம்: குறைவான, சுத்தமான calls → win rate உயர்வு.
PAPER_BUDGET = int(__import__("os").environ.get("KRT_PAPER_BUDGET", "20000"))   # v264: ₹ per lot — warning only
QV6 = {"on": True, "start": 9 * 60 + 45, "end": 14 * 60 + 30, "min_sl_pct": 15, "max_day": 10 ** 6, "day_stop": -7500,
       "sl_streak": 3, "counter_pct": 0.4, "widen_max_risk": 4000, "idx_max": 10 ** 6, "no_limits": True}   # v107: no daily caps, no auto-pause (user choice)
IDX_SYMS = ("NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX", "MIDCPNIFTY")


OWN_POOL = ("AIPICK", "MACHINE", "MANNAN-IDX", "MANNAN-STK", "MANNAN-GU")
PROVEN = {"t": 0, "set": set(), "rows": {}}


def proven_sources(d, now_ts=None):
    """Refresh once a minute, including when no strategy currently qualifies."""
    import time as _t
    if _t.time() - PROVEN["t"] < 60 and PROVEN.get("recent") is not None:
        return PROVEN["set"]
    st = {}
    for x in (d.get("calls") or {}).values():
        if x.get("shadow") or x["status"] in OPEN or x["status"] == "VOID" or x.get("kind") == "PICK":
            continue
        s_ = st.setdefault(x.get("source") or x["kind"], {"n": 0, "w": 0.0, "l": 0.0})
        p_ = x.get("pnl_lot") or 0
        s_["n"] += 1
        s_["w" if p_ > 0 else "l"] += abs(p_)
    ok = {k for k, v in st.items() if v["n"] >= 15 and v["w"] > v["l"] and (v["w"] / v["l"] if v["l"] else 9) >= 1.5}
    rf = recent_form(d)
    PROVEN.update(t=_t.time(), set=ok, rows=st, recent=rf, tiers=strategy_tiers(d, rf))
    return ok     # இவை மற்ற modules-ஓட duplicate / day-max கணக்கில் சேராது (தனி box)


SHADOW_CODES = ("Q_RETIRED", "Q_MODULE_PAUSED", "Q_LEARNED", "Q_WEAK_MODULE", "Q_BREADTH", "Q_COUNTER_LIVE", "Q_DUP_ANY", "Q_SIDE_BRAKE",
                "Q_STOCK_PE", "Q_LOW_VOL", "Q_MCX_LATE", "Q_MOD_BRAKE", "Q_BAD_FLAG", "Q_IDX_COUNTER", "Q_BAD_PLAN")
BEST = {"on": True, "weak_n": 15, "breadth_min": 0.9, "counter": 0.4, "brake_n": 3, "brake_min": 45, "side_stop": -7500}


def breadth_now():
    """Live F&O breadth from the quote cache: (up, down) counts, or None."""
    try:
        from .fullscan import C as _C
        q = [v.get("pct") for v in (_C.get("live_q") or {}).values() if v.get("pct") is not None]
    except Exception:
        return None
    if len(q) < 50:
        return None
    return sum(1 for x in q if x > 0), sum(1 for x in q if x < 0)


def _is_dup_shadow(x):
    return x.get("shadow_code") == "Q_DUP_ANY" or "already called today" in str(x.get("shadow_why") or "") or "|IMM" in str(x.get("id"))


def recent_form(d, n=30, days=30):
    """v124: each module's LAST 30 closed calls (last 30 days) — shown AND hidden (hidden calls are tracked at real prices).
    A module that was hidden for losing could never come back before (its hidden calls were not counted). Duplicates excluded."""
    import pandas as _pd
    cut = str((_pd.Timestamp.now(tz="Asia/Kolkata") - _pd.Timedelta(days=days)).date())
    by = {}
    for x in (d.get("calls") or {}).values():
        if x["status"] in OPEN or x["status"] == "VOID" or x.get("kind") == "PICK" or (x.get("date") or "") < cut or _is_dup_shadow(x):
            continue
        by.setdefault(x.get("source") or x["kind"], []).append(x)
    out = {}
    for k, L in by.items():
        L = sorted(L, key=lambda x: (x.get("date") or "", x.get("time") or ""))[-n:]
        w = sum(x.get("pnl_lot") or 0 for x in L if (x.get("pnl_lot") or 0) > 0)
        l_ = -sum(x.get("pnl_lot") or 0 for x in L if (x.get("pnl_lot") or 0) < 0)
        out[k] = {"n": len(L), "w": w, "l": l_, "net": round(w - l_), "win": round(sum(1 for x in L if (x.get("pnl_lot") or 0) > 0) / len(L) * 100) if L else None}
    return out


def strategy_tiers(d, rf=None):
    """v125: ⚫ RETIRED = big money losers still losing recently · ⭐ STAR = made money over 10+ calls (win ≥55% or profit factor ≥1.5).
    All calls counted (shown + hidden, duplicates excluded) — the full truth of each strategy. → {source: {tier, n, win, net, pf}}"""
    rf = rf if rf is not None else recent_form(d)
    by = {}
    for x in (d.get("calls") or {}).values():
        if x["status"] in OPEN or x["status"] == "VOID" or x.get("kind") == "PICK" or _is_dup_shadow(x):
            continue
        by.setdefault(x.get("source") or x["kind"], []).append(x.get("pnl_lot") or 0)
    out = {}
    for k, L in by.items():
        n = len(L)
        w, l_ = sum(p for p in L if p > 0), -sum(p for p in L if p < 0)
        net, win, pf = w - l_, sum(1 for p in L if p > 0) / n * 100, (w / l_ if l_ else 9.0)
        r = rf.get(k) or {}
        still_losing = r.get("net", 0) < 0 or r.get("n", 0) < 10
        tier = None
        if n >= 5 and still_losing and ((win < 40 and net <= -10000) or (win < 45 and net <= -20000) or (net <= -10000 and pf < 0.5)):
            tier = "RETIRED"
        elif n >= 10 and net > 0 and (win >= 55 or pf >= 1.5):
            tier = "STAR"
        out[k] = {"tier": tier, "n": n, "win": round(win), "net": round(net), "pf": round(pf, 2)}
    return out


HIGHWIN = {"win": 60, "n": 5}


def high_win(src):
    """v240/v242 (user): 🏅 HIGH-WIN strategies are ALWAYS ON — last-30-call win ≥ 60 % (5+ calls). Never removed / paused / hidden.
    A high-win strategy that is still losing money keeps coming, but carries a warning (no 🔥, rating capped)."""
    m = (PROVEN.get("recent") or {}).get(src) or {}
    return bool(m.get("n",0)>=HIGHWIN["n"] and (m.get("win") or 0)>=HIGHWIN["win"])


def best_gate(c, d, now):
    """🏆 v110 BEST-SETUPS gate — quality only, NO count limit. A failing call becomes a shadow call (not shown in the main list,
    still tracked) so we can prove the filter. → None or (code, reason)."""
    if not BEST["on"]:
        return None
    is_idx = c["symbol"] in IDX_SYMS
    proven_sources(d)
    src = c.get("source") or c["kind"]
    tr = (PROVEN.get("tiers") or {}).get(src) or {}
    if high_win(src):
        c["star"] = c["highwin"] = True
        m_ = (PROVEN.get("recent") or {}).get(src) or {}
        if (m_.get("net") or 0) < 0:
            c.setdefault("risk_warn", []).append(f"⚠ {src}: {m_.get('win')}% win but ₹{m_.get('net'):,} over its last {m_.get('n')} calls — wins small, losses big. 1 lot, SL first")
        tr = dict(tr, tier="STAR")
    if tr.get("tier") == "RETIRED" and "Q_RETIRED" in UNLOCK:     # v166: no strategy locked — warning, agents judge
        c.setdefault("risk_warn", []).append(f"⚠ {src}: {tr['win']}% win, ₹{tr['net']:,} over {tr['n']} calls (was removed — unlocked, small size)")
    elif tr.get("tier") == "RETIRED":            # v125: worst strategies removed (still tracked silently so they can come back)
        return ("Q_RETIRED", f"{src} removed — {tr['win']}% win, ₹{tr['net']:,} over {tr['n']} calls, still losing recently")
    star = high_win(src) or (tr.get("tier") == "STAR" and
                              ((PROVEN.get("recent") or {}).get(src,{}).get("net") or 0)>=0)
    c["star"] = star
    m = (PROVEN.get("recent") or {}).get(src)      # v124: recent form (shown + hidden), not all-time
    pf_ = (m["w"] / m["l"]) if m and m["l"] else 9
    if m and not star and m["n"] >= BEST["weak_n"] and m["net"] < 0 and (m["win"] < 45 or pf_ < 0.85) and "Q_WEAK_MODULE" in UNLOCK:
        c.setdefault("risk_warn", []).append(f"⚠ {src} lost in its last {m['n']} calls (net ₹{m['net']:,}, {m['win']}% win) — unlocked, small size")
    elif m and not star and m["n"] >= BEST["weak_n"] and m["net"] < 0 and (m["win"] < 45 or pf_ < 0.85):     # v125: clear losers only
        return ("Q_WEAK_MODULE", f"{src} lost money in its last {m['n']} calls (net ₹{m['net']:,}, {m['win']}% win) — watch-only until it recovers")
    if not is_idx:
        vr = c.get("vol_ratio")
        if vr is not None and float(vr) < 1.5 and not star:
            return ("Q_LOW_VOL", f"volume only {vr}× normal — low-volume stock calls won 6% in your history")
        np_ = MARKET.get("nifty_pct") or 0
        if c.get("side") == "PE" and not star:
            b0 = breadth_now()
            clear_down = np_ <= -0.3 and b0 and b0[1] >= 1.5 * b0[0]
            if not clear_down:
                return ("Q_STOCK_PE", f"stock PE lost ₹-1,003/call over 212 calls — only on a clear down day (NIFTY ≤ −0.3% and 1.5× more stocks falling)")
        if ((c.get("side") == "CE" and np_ <= -BEST["counter"]) or (c.get("side") == "PE" and np_ >= BEST["counter"])) and not _turn_ok(c.get("side")):
            return ("Q_COUNTER_LIVE", f"NIFTY {np_:+.2f}% (live) — against the market")
        b = breadth_now()
        if b:
            up, dn = b
            if c.get("side") == "CE" and up < dn * BEST["breadth_min"]:
                return ("Q_BREADTH", f"breadth {up} up / {dn} down — most stocks falling, no stock CE")
            if c.get("side") == "PE" and dn < up * BEST["breadth_min"]:
                return ("Q_BREADTH", f"breadth {up} up / {dn} down — most stocks rising, no stock PE")
    day = c["date"]
    live = [x for x in d["calls"].values() if x["date"] == day and x.get("kind") != "PICK" and not x.get("shadow") and x["status"] != "VOID"]
    if is_idx:
        same = [x for x in live if x["symbol"] == c["symbol"] and x.get("side") == c.get("side") and x["status"] in OPEN]
        pv = PROVEN["set"]
        upgrade = (c.get("source") in pv) and not any(x.get("source") in pv for x in same)   # a proven module may still add its call
        if same and not upgrade:
            return ("Q_DUP_ANY", f"{c['symbol']} {c.get('side')} already open from another module — one trade per idea")
    elif any(x["symbol"] == c["symbol"] and x.get("side") == c.get("side") for x in live):
        return ("Q_DUP_ANY", f"{c['symbol']} {c.get('side')} already called today — one call per stock per side")
    lane = [x for x in live if (x["symbol"] in IDX_SYMS) == is_idx and x.get("side") == c.get("side") and x["status"] not in OPEN and x.get("exch") != "MCX"]
    lane.sort(key=lambda x: str(x.get("exit_time") or ""))
    net = sum(x.get("pnl_lot") or 0 for x in lane)
    if star:                                   # ⭐ proven strategies are not stopped by other modules' losses on the same side
        return None
    if net <= BEST["side_stop"]:
        if QV6.get("no_limits"):                   # v163 (user: no daily lock) — warning, the call still comes
            c.setdefault("risk_warn", []).append(f"⚠ {c.get('side')} side already lost ₹{-net:,.0f} today — small size")
            return None
        return ("Q_SIDE_BRAKE", f"{c.get('side')} side lost ₹{-net:,.0f} today — no more {c.get('side')} {'index' if is_idx else 'stock'} calls today")
    last = lane[-BEST["brake_n"]:]
    if len(last) == BEST["brake_n"] and all((x.get("pnl_lot") or 0) < 0 for x in last):
        try:
            ago = (now - pd.Timestamp(str(last[-1].get("exit_time"))[:19])).total_seconds() / 60
        except Exception:
            ago = 0
        if ago < BEST["brake_min"] and QV6.get("no_limits"):
            c.setdefault("risk_warn", []).append(f"⚠ last {BEST['brake_n']} {c.get('side')} calls hit SL — wait for a clean entry")
            return None
        if ago < BEST["brake_min"]:
            return ("Q_SIDE_BRAKE", f"last {BEST['brake_n']} {c.get('side')} calls hit SL — {c.get('side')} paused for {BEST['brake_min'] - int(ago)} more min")
    return None


def _turn_ok(side):
    """v138: on a green day that is being sold from its high (profit booking), PE is no longer 'against the market' (mirror for CE)."""
    try:
        from .crash import TURN
        return (side == "PE" and TURN.get("side") == "DOWN") or (side == "CE" and TURN.get("side") == "UP")
    except Exception:
        return False


def market_ok(c):
    """🛡 v113: the LIVE market check, re-run at the moment a pick / Call of the Day / Brain paper / DSK / Machine takes a call
    (a call made when breadth was fine may be picked later when it has turned). → None (ok) or a reason."""
    if not BEST["on"]:
        return None
    try:                                         # 🧠 v117: JARVIS Brain veto — learned losing patterns / module losing in today's regime
        from .jarvis_brain import veto as _veto
        v_ = _veto(c)
        if v_:
            return v_
    except Exception:
        pass
    if c.get("exch") == "MCX" or c.get("symbol") in IDX_SYMS:
        return None
    vr = c.get("vol_ratio")
    if vr is not None and float(vr) < 1.5:
        return f"volume only {vr}×"
    np_ = MARKET.get("nifty_pct") or 0
    side = c.get("side")
    if ((side == "CE" and np_ <= -BEST["counter"]) or (side == "PE" and np_ >= BEST["counter"])) and not _turn_ok(side):
        return f"NIFTY {np_:+.2f}% against the trade"
    b = breadth_now()
    if b:
        up, dn = b
        if side == "CE" and up < dn * BEST["breadth_min"]:
            return f"breadth {up} up / {dn} down — most stocks falling"
        if side == "PE" and not (np_ <= -0.3 and dn >= 1.5 * up):
            return f"stock PE only on a clear down day (breadth {up}/{dn}, NIFTY {np_:+.2f}%)"
    elif side == "PE":
        return "stock PE only on a clear down day"
    return None


# v143 FREE LANE — the user's proven index / order-flow modules must never be silently "gate blocked".
# Only duplicates (same module + symbol + side today) and the ₹ risk cap stop them; every other rule becomes a ⚠ warning on the call.
FREE_KEYS = {"index oi", "oi footprint", "sweep+choch+candle", "sweep choch candle"}


def _src_key(src):
    s_ = re.sub(r"[^a-z0-9+\- ]", " ", str(src or "").lower())
    return " ".join(w for w in s_.split() if w != "v4")


def green_list():
    """🟢 v146 GREEN LANE AI — every module whose closed calls made money overall (net > 0, the green rows of Module ratings,
    e.g. Index Jackpot, Gamma Unwind Classic, Order Flow, Index OI, Mannan Commodity, 5-min ORB, Silver Bullet …).
    These can never be gate-blocked; their gate reasons become warnings. Re-checked every 30 min from the real results."""
    try:
        if not PROVEN.get("rows") or __import__("time").time() - PROVEN.get("t", 0) > 1800:
            proven_sources(STORE.load())
    except Exception:
        pass
    out = []
    for k, v in (PROVEN.get("rows") or {}).items():
        if v.get("n", 0) >= 1 and v.get("w", 0) > v.get("l", 0):
            out.append({"source": k, "n": v["n"], "net": round(v["w"] - v["l"])})
    out.sort(key=lambda x: -x["net"])
    return out


def free_lane(c):
    k = _src_key(c.get("source") or c.get("kind"))
    if k in FREE_KEYS or k.replace(" ", "") in {x.replace(" ", "") for x in FREE_KEYS}:
        return True
    try:
        v = (PROVEN.get("rows") or {}).get(c.get("source"))
        if v and v.get("w", 0) > v.get("l", 0):            # 🟢 green list (net-profitable module)
            return True
    except Exception:
        pass
    try:
        return (PROVEN.get("tiers") or {}).get(c.get("source"), {}).get("tier") == "STAR"
    except Exception:
        return False


# 🧯 v148 SMART BRAKE — learned from every closed call (green lane cannot skip it).
#  1) Module 2-SL stop: after a module's 2nd SL today, its later calls same day lost (390 calls · 43% win · −₹2.52 L).
#     Applied only to modules whose own history says "after 2 SLs = loss" (5-min ORB / Top Movers stayed profitable → exempt).
#  2) Bad flag for this module: a quality flag (lunch chop, low volume, range day…) that lost for THIS module (≥5 calls, win <35%, net <0).
#  3) Too many warnings: 3+ flags lost overall (67 calls · 21% win) → blocked where that module lost with 3+ flags.
BRAKE = {"t": 0, "day": None, "mods": {}, "combos": {}, "many": {}, "on": True}   # v149: warn-only (calls are never hidden by it)
BRAKE_CFG = {"sl_n": 2, "min_n": 5, "max_win": 0.35, "many": 3}


def _bk_rows(calls, before_day):
    seen, out = set(), []
    for x in calls.values():
        if x.get("pnl_lot") is None or x.get("status") in OPEN or x.get("status") == "VOID" or x.get("kind") == "PICK":
            continue
        if str(x.get("source", "")).startswith("My pick") or x["date"] >= before_day:
            continue
        k = (x["date"], x["time"], x["symbol"], x.get("side"), x.get("source"))
        if k not in seen:
            seen.add(k)
            out.append(x)
    return out


def _bk_flags(x, codes):
    """Quality flags + 'C_BIGRISK' (grade C with 1-lot risk > ₹4,000: 51 calls · 18% win · −₹47k across modules)."""
    out = list(codes)
    if x.get("grade") == "C" and (x.get("risk") or 0) > 4000:
        out.append("C_BIGRISK")
    return out


def learn_brake(calls, today):
    """Re-learn the brake tables from history before `today` (no look-ahead). Cached 30 min."""
    import time as _t
    if BRAKE["day"] == today and _t.time() - BRAKE["t"] < 1800:
        return BRAKE
    rows = _bk_rows(calls, today)
    by = {}
    for x in rows:
        by.setdefault((_src_key(x.get("source")), x["date"]), []).append(x)
    mods, combos, many = {}, {}, {}
    for (m, _d), rs in by.items():
        ls = sorted(str(x.get("exit_time") or "")[11:16] for x in rs if x["pnl_lot"] < 0)
        cut = ls[BRAKE_CFG["sl_n"] - 1] if len(ls) >= BRAKE_CFG["sl_n"] else "99"
        for x in rs:
            if x["time"] >= cut:
                a = mods.setdefault(m, [0, 0, 0.0])
                a[0] += 1; a[1] += x["pnl_lot"] > 0; a[2] += x["pnl_lot"]
    for x in rows:
        m, q = _src_key(x.get("source")), _bk_flags(x, x.get("qcodes") or [])
        for f in q:
            a = combos.setdefault((m, f), [0, 0, 0.0])
            a[0] += 1; a[1] += x["pnl_lot"] > 0; a[2] += x["pnl_lot"]
        if len(q) >= BRAKE_CFG["many"]:
            a = many.setdefault(m, [0, 0, 0.0])
            a[0] += 1; a[1] += x["pnl_lot"] > 0; a[2] += x["pnl_lot"]
    BRAKE.update(t=_t.time(), day=today, mods=mods, combos=combos, many=many)
    return BRAKE


def _bad(a):
    return a and a[0] >= BRAKE_CFG["min_n"] and a[1] / a[0] < BRAKE_CFG["max_win"] and a[2] < 0


def brake_check(c, calls, codes, now):
    """→ None or (code, plain reason). Shadow (hidden + tracked) — not deleted, so we can keep checking it was right."""
    if not BRAKE["on"] or c.get("kind") == "PICK" or c.get("hold_until"):
        return None
    day, m = c["date"], _src_key(c.get("source"))
    b = learn_brake(calls, day)
    hm = b["mods"].get(m)
    if hm is None or hm[0] < BRAKE_CFG["min_n"] or hm[2] < 0:     # unknown module → brake on (safe default)
        t_ = now.strftime("%Y-%m-%d %H:%M:%S")
        hit = {x["symbol"] + str(x.get("side")) for x in calls.values()
               if x["date"] == day and not x.get("shadow") and _src_key(x.get("source")) == m and x.get("status") == "SL HIT"
               and str(x.get("exit_time") or "") <= t_}
        if len(hit) >= BRAKE_CFG["sl_n"]:
            past = f" — before, its calls after 2 SLs won {hm[1] / hm[0] * 100:.0f}% (₹{hm[2]:,.0f}, {hm[0]} calls)" if hm and hm[0] else ""
            return ("Q_MOD_BRAKE", f"{c.get('source')} already hit SL {len(hit)} times today — stopped for today{past}")
    for f in _bk_flags(c, codes):
        a = b["combos"].get((m, f))
        if _bad(a):
            return ("Q_BAD_FLAG", f"{QCODE_TXT.get(f, f)} — {c.get('source')} lost in this condition before "
                                  f"({a[0]} calls · {a[1] / a[0] * 100:.0f}% win · ₹{a[2]:,.0f})")
    if len(codes) >= BRAKE_CFG["many"] and _bad(b["many"].get(m)):
        a = b["many"][m]
        return ("Q_BAD_FLAG", f"{len(codes)} warnings at once ({', '.join(QCODE_TXT.get(f, f) for f in codes[:3])}) — "
                              f"{c.get('source')} with 3+ warnings: {a[0]} calls · {a[1] / a[0] * 100:.0f}% win · ₹{a[2]:,.0f}")
    return None


def brake_state(calls, today):
    b = learn_brake(calls, today)
    stop = [{"module": m, "n": a[0], "win": round(a[1] / a[0] * 100), "net": round(a[2])}
            for m, a in b["mods"].items() if a[0] >= BRAKE_CFG["min_n"] and a[2] < 0]
    bad = [{"module": m, "flag": QCODE_TXT.get(f, f), "n": a[0], "win": round(a[1] / a[0] * 100), "net": round(a[2])}
           for (m, f), a in b["combos"].items() if _bad(a)]
    return {"stop_after_2sl": sorted(stop, key=lambda r: r["net"]), "bad_flags": sorted(bad, key=lambda r: r["net"])}


MCX_LATE_HIDE = False     # v163: evening commodity calls show (warning only)


UNLOCK = {"Q_RETIRED", "Q_MODULE_PAUSED", "Q_WEAK_MODULE", "Q_LEARNED"}   # v166 (user): no strategy is locked — the agents judge instead


def ai_desk(c, now):
    """🤖 v166 FIVE AI AGENTS (rule-based, each checks ONE thing; nothing invented):
      🧭 Direction · ⏱ Timing · 📊 Record (this module's real recent results) · 💰 Risk · 🐋 Flow.
    TAKE = 4+ agents pass and neither Direction nor Risk objects · WAIT = 3 · else SKIP. Voice / notification speak only TAKE."""
    A = []
    sym, side = c.get("symbol"), c.get("side")
    is_idx = sym in ("NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX", "MIDCPNIFTY")
    mcx = c.get("exch") == "MCX" or c.get("kind") in ("MCX", "MANNAN-CMD")
    # 🧭 direction
    p_ = (MARKET.get("idx_pct") or {}).get(sym) if is_idx else None
    np_ = float(MARKET.get("nifty_pct") or 0)
    p_ = float(p_) if p_ is not None else np_
    if mcx:
        A.append(("🧭 Direction", True, "commodity — follows its own trend (checked by the strategy)"))
    elif _turn_ok(side):
        A.append(("🧭 Direction", True, f"day is turning {'down' if side == 'PE' else 'up'} — {side} fits"))
    elif abs(p_) < 0.25:
        A.append(("🧭 Direction", not is_idx, f"{'index' if is_idx else 'NIFTY'} {p_:+.2f}% — no clear direction" + (" (index: wait)" if is_idx else "")))
    else:
        ok = (side == "CE") == (p_ > 0)
        A.append(("🧭 Direction", ok, f"{sym if is_idx else 'NIFTY'} {p_:+.2f}% — {side} {'with' if ok else 'AGAINST'} the day"))
    # ⏱ timing
    hm = now.strftime("%H:%M")
    late_nse = (not mcx) and (hm < "09:25" or hm > "14:45")
    exp_today = str(c.get("expiry") or "")[:10] == str(now.date()) and hm >= "13:00"
    A.append(("⏱ Timing", not (late_nse or exp_today),
              "expires today after 1 PM — premium melts" if exp_today else f"{hm} — {'outside 9:25–2:45' if late_nse else 'good time'}"))
    # 📊 record
    m = (PROVEN.get("recent") or {}).get(c.get("source"))
    if not m or m.get("n", 0) < 8:
        A.append(("📊 Record", True, "few recent calls for this module — no record yet"))
    else:
        pf_ = (m["w"] / m["l"]) if m.get("l") else 9
        ok = m["net"] >= 0 and m["win"] >= 40 and pf_ >= 0.9
        A.append(("📊 Record", ok, f"last {m['n']} calls: {m['win']}% win · net ₹{m['net']:,}"))
    # 💰 risk
    bad = plan_sane(c)
    rl = c.get("risk")
    try:
        e, sl, t2 = float(c["entry"]), float(c["sl"]), float((c.get("targets") or [0, 0])[1] if len(c.get("targets") or []) > 1 else 0)
        rr = (t2 - e) / (e - sl) if e > sl and t2 else None
    except Exception:
        rr = None
    rok = not bad and (rl is None or float(rl) <= 2500) and (rr is None or rr >= 1.5)
    A.append(("💰 Risk", rok, bad[1] if bad else f"1-lot risk ₹{rl if rl is not None else '?'}" + (f" · R:R T2 1:{rr:.1f}" if rr else "")))
    # 🐋 flow
    vr = c.get("vol_ratio")
    if is_idx:
        b = breadth_now()
        if b:
            up, dn = b
            ok = (up > dn) == (side == "CE")
            A.append(("🐋 Flow", ok, f"breadth {up}↑ / {dn}↓ — {'agrees' if ok else 'disagrees'}"))
        else:
            A.append(("🐋 Flow", True, "breadth not available"))
    elif vr is not None:
        A.append(("🐋 Flow", float(vr) >= 1.5, f"volume {float(vr):.1f}× normal"))
    else:
        A.append(("🐋 Flow", True, "no volume data"))
    npass = sum(1 for a in A if a[1])
    veto = not A[0][1] or not A[3][1]
    v = "TAKE" if npass >= 4 and not veto else "WAIT" if npass >= 3 and not veto else "SKIP"
    return {"verdict": v, "pass": npass, "agents": [{"name": a[0], "ok": a[1], "why": a[2]} for a in A], "time": hm}


IDX_DIR = {"on": True, "pct": 0.4}


def index_dir_gate(c):
    """🧭 v165 ONE MARKET DIRECTION for index options. 1 Dec: NIFTY gapped down −0.7 %, bounced to 26,044, then fell to 25,907.
    Index OI / Order Flow / 2K / Gamma gave FINNIFTY · BANKNIFTY · SENSEX CE on that bounce → 5 SL hits (−₹17.6k) while every PE
    worked. Index calls were EXEMPT from the counter-market rule (and free-lane modules from every rule). Now: when the index is
    ≥ 0.4 % against the call's side today, the call is hidden (tracked) — unless the crash-radar TURN says the day is reversing."""
    if not IDX_DIR["on"] or c.get("symbol") not in ("NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX", "MIDCPNIFTY") or c.get("kind") == "PICK":
        return None
    p_ = (MARKET.get("idx_pct") or {}).get(c["symbol"])
    if p_ is None:
        p_ = MARKET.get("nifty_pct")
    if p_ is None:
        return None
    p_ = float(p_)
    if ((c.get("side") == "CE" and p_ <= -IDX_DIR["pct"]) or (c.get("side") == "PE" and p_ >= IDX_DIR["pct"])) and not _turn_ok(c.get("side")):
        return ("Q_IDX_COUNTER", f"{c['symbol']} {p_:+.2f}% today — {c.get('side')} is against the day's direction (index calls follow the trend)")
    return None


def plan_sane(c):
    """🧪 v165: refuse broken plans — SL more than 40 % below entry, or T1 paying less than half the risk (1 Dec AI pick: NIFTY PE
    entry 47.25 · SL 22.15 · T1 52.15 → risking ₹25 to make ₹5)."""
    try:
        e, sl = float(c["entry"]), float(c["sl"])
        t1 = float((c.get("targets") or [0])[0])
    except Exception:
        return None
    if e <= 0 or sl <= 0 or sl >= e:
        return None
    risk = e - sl
    if risk / e > 0.40:
        return ("Q_BAD_PLAN", f"SL ₹{sl:g} is {risk / e * 100:.0f}% below entry ₹{e:g} — not a real stop")
    if t1 and t1 > e and (t1 - e) < 0.5 * risk:
        return ("Q_BAD_PLAN", f"T1 ₹{t1:g} pays ₹{t1 - e:.2f} for ₹{risk:.2f} risk — reward too small")
    return None


def quality_v6(c, now):
    """→ None (pass) அல்லது (code, காரணம்). FREE LANE modules: only duplicates block; the rest become warnings."""
    hard = index_dir_gate(c) or plan_sane(c)          # v165: these two apply to EVERY module, free lane included
    if hard:
        return hard
    why = _quality_v6(c, now)
    if why and free_lane(c) and why[0] not in ("Q_DUP", "Q_DUP_ANY", "Q_REMOVED", "Q_MCX_LATE"):
        c.setdefault("risk_warn", []).append(f"⚠ {why[1]} (free lane — call still comes)")
        c["free_lane"] = True
        return None
    return why


def _quality_v6(c, now):
    if BEST["on"] and c.get("kind") in ("MCX", "MANNAN-CMD") and now.hour * 60 + now.minute >= 13 * 60 + 30:
        if MCX_LATE_HIDE:
            return ("Q_MCX_LATE", "MCX calls after 1:30 PM lost ₹-1,276/call (56 calls) — watch-only; MCX 9:00–1:30 made +₹58,593")
        # v163 (user: commodity calls all day till 11:30 PM) — the call COMES; the old record is shown as a warning, half size
        c.setdefault("risk_warn", []).append("⚠ evening MCX: in the past, calls after 1:30 PM lost ₹1,276/call (56 calls) — half size, strict SL")
    if not QV6["on"] or c.get("kind") in ("PICK", "MCX", "MANNAN-CMD") or c.get("hold_until"):
        return None
    if str(c.get("kind", "")).startswith("POWER"):
        return ("Q_REMOVED", "POWER OI module நீக்கப்பட்டது (user request)")
    mins = now.hour * 60 + now.minute
    if mins < QV6["start"] and not (c.get("kind") == "STRONG" and mins >= 9 * 60 + 30) \
            and not (c.get("source") == "Index OI" and mins >= 9 * 60 + 20):      # v117: Index OI before 9:45 won (+₹2,131/call, 7 calls)
        return ("Q_OPEN_NOISE", "before 9:45 — opening noise (5-min ORB before 9:45 lost ₹1,946/call)")
    if mins > QV6["end"]:
        return ("Q_LATE", "2:30 பிறகு புது intraday call இல்லை")
    e, sl = float(c["entry"]), float(c["sl"])
    is_idx = c["symbol"] in ("NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX", "MIDCPNIFTY")
    need = 8 if is_idx else QV6["min_sl_pct"]          # stock options 15% · index 8%
    if (e - sl) / e * 100 < need:
        # v100: reject பண்ணாம SL-ஐ minimum-க்கு widen (₹2,500 rupee SL பெரிய lots-ல் 10% ஆகி எல்லா modules-ம் இங்கே block ஆச்சு)
        lot = float(c.get("lot") or 1)
        new_sl = round(e * (1 - need / 100), 2)
        new_risk = (e - new_sl) * lot
        if new_risk > QV6["widen_max_risk"] and not QV6.get("no_limits"):
            return ("Q_SL_TIGHT", f"SL {(e - sl) / e * 100:.0f}% மட்டும் · {need}%-க்கு widen பண்ணா risk ₹{new_risk:,.0f} (> ₹{QV6['widen_max_risk']:,})")
        k = (e - new_sl) / (e - sl) if e > sl else 1
        old_pct = (e - sl) / e * 100
        c["targets"] = [round(e + (t - e) * k, 2) for t in (c.get("targets") or [])]
        c.update(sl=new_sl, sl0=new_sl, risk=round(new_risk), risk_ok=new_risk <= 2500,
                 sl_widened=f"SL {old_pct:.0f}% → {need}% (noise-ல் அடிக்காம) · targets அதே RR · 1 lot risk ₹{new_risk:,.0f}"
                            + ("" if new_risk <= 2500 else " ⚠ ₹2,500-க்கு மேல் — size கவனம்"))
    if c.get("kind") != "AIPICK":
        try:
            from .ai import blocked as _blk
            b_ = _blk(c)
            if b_ and b_[0] in UNLOCK:
                c.setdefault("risk_warn", []).append("⚠ " + b_[1] + " (unlocked — AI agents judge it)")
                b_ = None
            if b_:
                if not QV6.get("no_limits"):
                    return b_
                c.setdefault("risk_warn", []).append("⚠ " + b_[1])        # v107: paused / learned filter → warning, call still comes
        except Exception:
            pass
    np_ = MARKET.get("nifty_pct") or 0
    if (c["side"] == "CE" and np_ <= -QV6["counter_pct"]) or (c["side"] == "PE" and np_ >= QV6["counter_pct"]):
        if c["symbol"] not in ("NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX") and QV6.get("no_limits"):
            c.setdefault("risk_warn", []).append(f"⚠ against market — NIFTY {np_:+.2f}%")
        elif c["symbol"] not in ("NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX"):
            return ("Q_COUNTER", f"NIFTY {np_:+.2f}% — எதிர் side stock call இல்லை")
    try:
        d = STORE.load()
    except Exception:
        return None
    bg = best_gate(c, d, now)
    if bg:
        return bg
    day = c["date"]
    live = [x for x in d["calls"].values() if x["date"] == day and x["kind"] != "PICK" and x["status"] != "VOID" and not x.get("hold_until") and not x.get("shadow")]
    if c["symbol"] in IDX_SYMS:
        # v106 INDEX LANE: stock calls used to fill the shared 12/day and "1 call per symbol" let only the first module call NIFTY —
        # V4 Silver Bullet / Order Flow / Index OI index calls were silently blocked. Index calls now have their own lane.
        mine = [x for x in live if x["symbol"] in IDX_SYMS]
        if any(x["symbol"] == c["symbol"] and x.get("source") == c.get("source") and x.get("side") == c.get("side") for x in mine):
            return ("Q_DUP", f"{c['symbol']} {c.get('side')} இன்று இதே module-ல் ஏற்கனவே call இருக்கு")
        if len(mine) >= QV6["idx_max"]:
            return ("Q_DAY_MAX", f"இன்றைய index calls max {QV6['idx_max']} முடிந்தது")
    else:
        pv = c.get("source") in proven_sources(d)                # v98: நிரூபிச்ச module-க்கு தனி lane
        mine = [x for x in live if x["symbol"] not in IDX_SYMS and (x.get("source") == c.get("source") if pv else
                (x["kind"] == c["kind"] if c["kind"] in OWN_POOL else x["kind"] not in OWN_POOL))]
        if any(x["symbol"] == c["symbol"] for x in mine):
            return ("Q_DUP", f"{c['symbol']} இன்று ஏற்கனவே call இருக்கு — ஒரு stock-க்கு ஒரு நாள் ஒரு call")
        if len(mine) >= QV6["max_day"]:
            return ("Q_DAY_MAX", f"இன்றைய max {QV6['max_day']} calls முடிந்தது")
    closed = sorted([x for x in mine if x["status"] not in OPEN], key=lambda x: str(x.get("exit_time") or ""))
    net_ = sum(x.get("pnl_lot") or 0 for x in closed)
    last = closed[-QV6["sl_streak"]:]
    streak_ = len(last) == QV6["sl_streak"] and all((x.get("pnl_lot") or 0) < 0 for x in last)
    if QV6.get("no_limits"):                     # v107: loss stops → warning on the call (call still comes)
        if net_ <= QV6["day_stop"]:
            c.setdefault("risk_warn", []).append(f"⚠ today's loss ₹{net_:,.0f} crossed ₹{-QV6['day_stop']:,} — take a smaller size")
        if streak_:
            c.setdefault("risk_warn", []).append(f"⚠ last {QV6['sl_streak']} calls hit SL — market may be against this side")
        return None
    if net_ <= QV6["day_stop"]:
        return ("Q_DAY_STOP", f"இன்றைய நஷ்டம் ₹{-QV6['day_stop']:,} தாண்டியது — இன்று போதும்")
    if streak_:
        return ("Q_SL_STREAK", f"தொடர்ந்து {QV6['sl_streak']} SL — market எதிரா இருக்கு, pause")
    return None


IMPORTANT_KINDS = ("V4", "ELITE", "ELITE HOLD", "JACKPOT", "GAMMA", "GU-INTRADAY", "GU-HOLDING", "SWING 5D", "SWING 10D")


def guide(c, now):
    """ஒவ்வொரு call-க்கும் இப்போ என்ன செய்யலாம் — rule-based வழிகாட்டல் (advice இல்லை)."""
    st, ltp, e = c["status"], c.get("ltp") or 0, c["entry"] or 0
    mins = now.hour * 60 + now.minute
    intra = c["kind"] in INTRA or c.get("intraday")
    tg_ = c.get("targets") or []
    if st not in OPEN:
        return "CLOSED", f"முடிந்தது — {st}"
    if intra and mins >= 15 * 60:
        return "EXIT", "3:20-க்கு முன் exit பண்ணுங்க (intraday)"
    if c.get("hold_until") and str(now.date()) >= c["hold_until"]:
        return "EXIT", "இன்று holding கடைசி நாள் — exit"
    if any(h.startswith("T2 ") for h in c["hits"]):
        nxt = f" · அடுத்த target ₹{tg_[2]}" if len(tg_) > 2 else ""
        return "BOOK", f"T2 ✅ — SL-ஐ T1 ₹{tg_[0]}-க்கு மாத்துங்க (லாபம் lock){nxt}"
    if any(h.startswith("T1 ") for h in c["hits"]):
        return "BOOK", f"T1 ✅ — SL-ஐ entry ₹{e}-க்கு மாத்துங்க (இனி நஷ்டம் இல்லை)"
    if intra and mins >= 14 * 60 + 45:
        return "LATE", "நேரம் முடிந்தது — புது entry வேண்டாம்"
    if e and ltp > e * 1.04:
        return "LATE", f"Entry-ஐ விட {((ltp / e - 1) * 100):.0f}% மேலே — chase வேண்டாம், pullback-க்கு காத்திருங்க"
    if e and ltp < e * 0.9:
        return "WEAK", f"Entry-க்கு கீழே — SL ₹{c['sl']} கவனிங்க, புது entry வேண்டாம்"
    return "ENTRY", f"Entry zone-க்குள் (₹{e}) — rules படி எடுக்கலாம், SL ₹{c['sl']}"


def _close(c, status, price, when):
    c.update(status=status, exit=price, exit_time=when)
    c["pnl_lot"] = round((price - c["entry"]) * c["lot"])


def update_calls(ag, session, now, live, best, orb, voi, idx, swing, add=True, patterns=(), gamma=(), gu=(),
                 elite=(), elite_hold=(), footprint=(), power=(), gex=()):
    with CALLS_LOCK:
        return _update_calls(ag, session, now, live, best, orb, voi, idx, swing, add, patterns, gamma, gu, elite,
                             elite_hold, footprint, power, gex)


def _gu_call(sig, now, day):
    """V3 PRO: INTRADAY (hard SL, 15:20 exit) / HOLDING (hard SL, T1→SL entry, T2→SL T1, max 5 days / expiry-1)."""
    e, sl = sig["entry"], sig["sl"]
    eng = sig.get("engine", "INTRADAY")
    opt = {"token": sig["token"], "exch": sig["exch"], "contract": sig["contract"], "strike": sig["strike"],
           "type": sig["side"], "expiry": sig["expiry"], "lot": sig["lot"],
           "plan": {"entry": e, "sl": sl, "targets": sig["targets"], "risk": sig["risk"], "risk_ok": sig["risk"] <= 2500}}
    r = {"symbol": sig["symbol"], "price": sig.get("ul_close"), "sl": sig["edge"], "targets": [], "stars": 5,
         "confidence": f"{sig['score']}/100 {sig['tier']}",
         "reasons": [f"{sig['setup']} · {sig['trigger']} @ {sig['time']}", f"Zone {sig['zone'][0]}–{sig['zone'][1]}",
                     f"OI drop {(sig.get('oi') or {}).get('drop', '–')}% · RV {sig.get('rv')}×", f"ID {sig['id']}"]}
    c = _new("GU-" + eng, "Gamma unwind V3", r, opt, now, day)
    if not c:
        return None
    c.update(trail_after_t1=True, trail_after_t2=(eng == "HOLDING"), zone=sig["zone"], ul_token=sig.get("ul_token"),
             intraday=(eng == "INTRADAY"), signal_id=sig["id"], engine=eng)
    if eng == "HOLDING":
        hu = pd.bdate_range(now.normalize(), periods=6)[-1].date()
        exp_minus1 = (pd.Timestamp(sig["expiry"]) - pd.tseries.offsets.BDay(1)).date()
        c["hold_until"] = str(min(hu, exp_minus1))
    tg(f"🚀 GU {eng} ENTRY tracked: {c['symbol']} {c['strike']:g} {c['side']} @ {e} · SL {sl} · " +
       " · ".join(f"T{i+1} {t}" for i, t in enumerate(c["targets"])), f"trk|{c['id']}")
    return c


def _apply_px(c, ltp, now, tg):
    """Core price tracking for one OPEN call: LTP, MFE/MAE, SL, T1/T2/T3 (+trailing). → (changed, closed).
    Shared by the 30-sec deep tracker and the v110 5-sec fast tracker (paper trades update fast + better SL fills)."""
    changed = False
    try:
        age = (now - pd.Timestamp(c.get("signal_time") or f"{c['date']} {c['time']}")).total_seconds()
    except Exception:
        age = 9e9
    if not c.get("seen") and not c.get("hits") and c.get("kind") != "PICK" and age <= 180 and ltp <= c["sl"]:
        c.update(seen=1, status="VOID", ltp=ltp, exit=ltp, exit_time=str(now), pnl_lot=0,
                 void_why=f"stale entry — premium was already ₹{ltp} (below SL ₹{c['sl']}) when the call came")
        return True, True
    c["seen"] = 1
    c["ltp"] = ltp
    c["updated"] = now.strftime("%d-%m %H:%M")
    c["max_ltp"] = max(c.get("max_ltp") or c["entry"], ltp)
    c["min_ltp"] = min(c.get("min_ltp") or c["entry"], ltp)
    c["mfe_pct"] = round((c["max_ltp"] - c["entry"]) / c["entry"] * 100, 1) if c["entry"] else 0
    c["mae_pct"] = round((c["min_ltp"] - c["entry"]) / c["entry"] * 100, 1) if c["entry"] else 0
    gu_ = c["kind"].startswith("GU") or c["kind"] == "GAMMA-UNWIND"
    if ltp <= c["sl"] and not (c.get("no_sl_before_t1") and not c["hits"]):
        c["hits"].append(f"SL {now:%d-%m %H:%M}")
        # Trail SL (T1 பின்) = stop order — SL விலையில் exit (paper). முதல் SL = LTP-ல்.
        _close(c, "SL HIT" if not c["hits"][:-1] else "TRAIL SL", (c["sl"] if c["hits"][:-1] else ltp), str(now))
        if gu_:
            tg(f"GAMMA-UNWIND exit: {c['symbol']} {c['strike']} {c['side']} @ {ltp} ({c['status']}) P/L/lot ₹{c['pnl_lot']}")
        changed = True
        return True, True
    for i, tgt in enumerate(c["targets"], 1):
        if ltp >= tgt and not any(h.startswith(f"T{i} ") for h in c["hits"]):
            c["hits"].append(f"T{i} {now:%d-%m %H:%M}")
            c["status"] = f"T{i} HIT"
            if i == 1 and (c.get("trail_after_t1") or SIMPLE_EXIT):
                c["sl"] = lock_price(c["entry"], c["targets"][0], c.get("lot"))  # T1 பின் SL → entry + ₹1,000 lock
                c.setdefault("revisions", []).append({"t": now.strftime("%H:%M"), "sl": c["sl"], "why": "T1 → SL lock (entry–T1 நடு, min ₹1,000)"})
                if gu_:
                    tg(f"🔁 Trailing stop update: {c['symbol']} {c['strike']:g} {c['side']} SL → {c['sl']}")
            if i == 2 and (c.get("trail_after_t2") or SIMPLE_EXIT):
                c["sl"] = c["targets"][0]
                c.setdefault("revisions", []).append({"t": now.strftime("%H:%M"), "sl": c["sl"], "why": "T2 → SL T1"})
                if gu_:
                    tg(f"🔁 Trailing stop update: {c['symbol']} {c['strike']:g} {c['side']} SL → {c['sl']} (T1)")
            if c["kind"] in IMPORTANT_KINDS and not gu_:
                tg(f"✅ T{i} HIT · {c['kind']} · {c['symbol']} {c['strike']:g} {c['side']} @ ₹{ltp} (entry ₹{c['entry']})\n" +
                   (f"👉 SL → entry ₹{c['entry']}" if i == 1 else f"👉 SL → T1 ₹{c['targets'][0]}" if i == 2 else "👉 T3 — full exit"), f"t{i}|{c['id']}")
            if gu_:
                tg(f"GAMMA-UNWIND T{i} HIT ✅ {c['symbol']} {c['strike']} {c['side']} @ {ltp}" + (" · SL → entry" if i == 1 else ""))
            changed = True
    if c["status"] == f"T{len(c['targets'])} HIT":
        _close(c, f"T{len(c['targets'])} DONE", ltp, str(now))
        return True, True
    return changed, False


def fast_track(ag, now):
    """⚡ v110: every 5 sec — ONE quote call for only the OPEN calls / paper trades → LTP, SL, T1/T2/T3, P&L.
    (The deep tracker runs every 30 sec; paper trades used to lag up to 40 sec and SL exits filled late.)"""
    with CALLS_LOCK:
        d = STORE.load()
        opn = [(c["id"], c.get("exch") or "NFO", str(c["token"])) for c in d["calls"].values() if c.get("status") in OPEN and c.get("token")]
    if not opn:
        return 0
    req = {}
    for _, ex, tk in opn:
        if tk not in req.setdefault(ex, []):
            req[ex].append(tk)
    qs = ag.quotes(req) or {}                         # API call OUTSIDE the lock
    n, persist = 0, False
    with CALLS_LOCK:
        d = STORE.load()
        for cid, _, tk in opn:
            c = d["calls"].get(cid)
            if not c or c.get("status") not in OPEN:
                continue
            ltp = _f((qs.get(tk) or {}).get("ltp"))
            manual = c.get("kind") == "PICK"
            if manual:
                if c.get("date") != str(now.date()):
                    continue
                tick = paper_quote(c, qs.get(tk), now)
                if tick is None:
                    continue
                ltp, c["paper_tick"] = tick
            if not ltp:
                continue
            changed, closed = _apply_px(c, ltp, now, tg)
            if manual and not closed and c.get("exch") != "MCX" and now.hour*60+now.minute >= 920:
                _close(c, "EOD EXIT", ltp, str(now))
                changed = closed = True
            persist |= manual and changed
            if not closed:
                c["pnl_lot"] = round((c["ltp"] - c["entry"]) * c["lot"])
            n += 1
        if n:
            STORE.dirty = True
        if persist:
            STORE.save(force=True)
    return n


def bad_price(c):
    """v267 data-error guard (all strategies): a premium that drops ≥ 70 % from entry while the loss is ≥ 5× the planned risk
    (entry − first SL) is a wrong quote / wrong contract, not a trade (e.g. FINNIFTY 28400 PE 30-12: entry ₹3,751.75 → ₹384.75 = −₹2,02,020
    on a ₹31 SL). Such a call is VOID. Returns the reason or None."""
    try:
        if c.get("status") in ("VOID", "CANCELLED"):
            return None
        e = float(c.get("entry") or 0)
        sl0 = float(c.get("sl0") or (c.get("plan") or {}).get("sl") or c.get("sl") or 0)
        px = float(c.get("exit") or c.get("ltp") or 0)
        risk = e - sl0
        if e <= 0 or px <= 0 or risk <= 0:
            return None
        if px <= e * 0.30 and (e - px) >= 5 * risk:
            return f"⚠ wrong price data: entry ₹{e:,.2f} → ₹{px:,.2f} with a ₹{risk:,.2f} SL — VOID (P/L கணக்கில் இல்லை)"
    except (TypeError, ValueError):
        return None
    return None


def strategy_boxes(base, now=None, allc=None):
    """v265 History P/L boxes: every strategy (call book + KRT 65 + Trident) since HIST_FROM — net after charges, win %, open (running),
    active today, last call. Nothing here blocks a call."""
    from .ai import net_of as _net, EXTRA as _EX, HIST_FROM as _HF
    OPN = ("OPEN", "T1 HIT", "T2 HIT", "T3 HIT", "T4 HIT")
    rows = list(base)
    every = list(allc if allc is not None else base)
    for fn in _EX:
        try:
            ex_ = list(fn() or [])
        except Exception:
            ex_ = []
        rows += [c for c in ex_ if str(c.get("date") or "") >= _HF]
        every += ex_
    hist = {}                                            # v266: ALL-TIME record per strategy (shown under each box; decisions still use 29-12 +)
    rows = [c for c in rows if not bad_price(c)]
    every = [c for c in every if not bad_price(c)]
    for c in every:
        if c.get("status") in OPN or c.get("status") in ("VOID", "CANCELLED") or not c.get("entry"):
            continue
        k = c.get("source") or c.get("kind")
        H = hist.setdefault(k, {"n": 0, "w": 0, "net": 0})
        x = round(_net(c))
        H["n"] += 1
        H["w"] += x > 0
        H["net"] += x
    today = str(now.date()) if now is not None else max([str(c.get("date") or "") for c in rows] or [""])
    out = {}
    for c in rows:
        if c.get("status") in ("VOID", "CANCELLED") or not c.get("entry"):
            continue
        k = c.get("source") or c.get("kind")
        B = out.setdefault(k, {"name": k, "calls": 0, "closed": 0, "wins": 0, "net": 0, "open": 0, "open_pl": 0, "today": 0, "today_net": 0,
                               "last": "", "days": {}})
        B["calls"] += 1
        d = str(c.get("date") or "")
        B["last"] = max(B["last"], f"{d} {c.get('time') or ''}".strip())
        if d == today:
            B["today"] += 1
        if c.get("status") in OPN:
            B["open"] += 1
            B["open_pl"] += round(c.get("pnl_lot") or 0)
        else:
            x = round(_net(c))
            B["closed"] += 1
            B["wins"] += x > 0
            B["net"] += x
            B["worst"] = min(B.get("worst", 0), x)
            B["days"][d] = B["days"].get(d, 0) + x
            if d == today:
                B["today_net"] += x
    for k, H in hist.items():                            # strategies with history but no call since HIST_FROM still get a box
        if k not in out and k:
            out[k] = {"name": k, "calls": 0, "closed": 0, "wins": 0, "net": 0, "open": 0, "open_pl": 0, "today": 0, "today_net": 0, "last": "", "days": {}}
    L = []
    for B in out.values():
        H = hist.get(B["name"]) or {"n": 0, "w": 0, "net": 0}
        B["hist"] = {"n": H["n"], "win": round(H["w"] / H["n"] * 100) if H["n"] else None, "net": H["net"]}
        B["top"] = bool(H["n"] >= 10 and H["net"] > 0 and H["w"] / H["n"] >= .6)
        B["avg"] = round(B["net"] / B["closed"]) if B["closed"] else None
        B["win"] = round(B["wins"] / B["closed"] * 100) if B["closed"] else None
        B["state"] = "RUNNING" if B["open"] else "ACTIVE" if B["today"] else "IDLE"
        B["verdict"] = "WORKING" if B["closed"] and B["net"] > 0 else "LOSING" if B["closed"] and B["net"] < 0 else "NEW"
        L.append(B)
    # v267 ranking = real P/L since HIST_FROM (changes every day, auto) — Rank 1 = most profit. No-call strategies last (by history).
    L.sort(key=lambda B: (B["calls"] == 0, -(B["net"] + B["open_pl"]) if B["calls"] else -B["hist"]["net"]))
    for i, B in enumerate(L):
        B["rank"] = i + 1 if B["calls"] else None
    return {"since": _HF, "today": today, "rows": L, "net": sum(B["net"] for B in L), "open": sum(B["open"] for B in L),
            "working": sum(B["verdict"] == "WORKING" for B in L), "losing": sum(B["verdict"] == "LOSING" for B in L)}


def _update_calls(ag, session, now, live, best, orb, voi, idx, swing, add, patterns, gamma, gu, elite=(), elite_hold=(),
                  footprint=(), power=(), gex=()):
    try:
        _d = STORE.load()
        if any(relock(x, now.strftime("%H:%M")) for x in list(_d["calls"].values()) if x["date"] == str(now.date())):
            STORE.dirty = True
        for x in _d["calls"].values():
            # V6: BSE (BFO) stock option calls — trade இல்லாத contract → VOID (P/L கணக்கில் இல்லை)
            if x["status"] in OPEN and x.get("exch") == "BFO" and x["symbol"] not in ("SENSEX", "BANKEX"):
                x.update(status="VOID", exit=x.get("ltp"), exit_time=str(now), pnl_lot=0,
                         recalc="BSE stock option (trade இல்லை) — NSE strike-ல் மறுபடி வரும்")
                STORE.dirty = True
    except Exception:
        pass
    d = STORE.load()
    calls, pub = d["calls"], d["published"]
    day = str(session.date())
    flag = pub.setdefault(day, {})
    changed = False

    def add(c):
        nonlocal changed
        if not c:
            return None
        if now.weekday() >= 5 or not (9 * 60 + 15 <= now.hour * 60 + now.minute < 15 * 60 + 30):
            return None            # Market closed → புது live call இல்லை
        intra_ = not c.get("hold_until")
        for x in calls.values():   # ஒரே contract ஒரே நாள் வேறு setup-லும் வந்தா → புது call இல்லை, source சேர்த்து ஒரே call
            if (x["date"] == c["date"] and x["contract"] == c["contract"]
                    and (x.get("exch") or "NFO") == (c.get("exch") or "NFO")
                    and (not x.get("hold_until")) == intra_
                    and x["kind"] not in ("MACHINE","PICK") and c["kind"] not in ("MACHINE","PICK")):
                # Keep an earlier filtered copy from swallowing a later valid signal.
                if x.get("shadow") and not c.get("shadow") and x["id"]!=c["id"]:
                    continue
                srcs = x.setdefault("sources", [x.get("source") or x["kind"]])
                if c["source"] not in srcs:
                    srcs.append(c["source"])
                    x["source_label"] = " + ".join(srcs)
                    changed = True
                return None
        risk_cfg = load_settings().get("risk") or {}
        if not c.get("hold_until"):
            day_net = sum(x.get("pnl_lot") or 0 for x in calls.values() if x["date"] == c["date"] and not x.get("shadow")
                          and x.get("grade", "A") == "A" and x["status"] not in OPEN)   # Grade A closed calls மட்டும்
            if day_net <= -abs(risk_cfg.get("daily_loss_limit", 5000)):       # v107: warning only — the call still comes
                c.setdefault("risk_warn", []).append(f"⚠ today's loss ₹{day_net:,.0f} crossed the daily loss limit — take a smaller size")
            if risk_cfg.get("breakeven_after_t1", True):
                c.setdefault("trail_after_t1", True)     # T1 பிறகு SL → entry (break-even)
        codes = (c.get("force_codes") or []) + quality_gate(c, calls, now)   # V3.2: block இல்லை — grade மட்டும்
        hard_ = {"TIME_OPEN_NOISE", "AFTER_2PM", "COUNTER_TREND", "RANGE_DAY", 
                 "RISK_CAP", "T1_UNREALISTIC"}
        hard_ = hard_ | {"SL_TIGHT", "RVOL_LT_15"}
        c["grade"] = "A" if not codes else ("C" if any(x in hard_ for x in codes) else "B")
        qs_ = load_settings().get("quality") or {}
        if not c.get("hold_until") and qs_.get("block_grade_c", True):
            if c["grade"] == "C" and free_lane(c):      # v143: free-lane module → warning, not a block
                c.setdefault("risk_warn", []).append("⚠ grade C: " + ", ".join(QCODE_TXT.get(x, x) for x in codes) + " — smaller size")
            elif c["grade"] == "C":       # V5: Grade C intraday call வராது — rejected log-ல் மட்டும்
                _reject(c["date"], c["kind"], c["source"], c, {"contract": c["contract"]}, codes[0] if codes else "GRADE_C", now,
                        ", ".join(QCODE_TXT.get(x, x) for x in codes))
                return None
            n_day = sum(1 for x in calls.values() if x["date"] == c["date"] and not x.get("hold_until") and not x.get("shadow"))
            if n_day >= qs_.get("max_total_calls_day", 12) and not QV6.get("no_limits"):
                # v111: this old 12/day cap counted EVERY call (picks, MCX, Movers…) and silently blocked the deep-scan modules —
                # 5-min ORB (none since 11 Nov), Index OI (none since 2 Nov), Breakout… Best Mode quality gate replaces it.
                _reject(c["date"], c["kind"], c["source"], c, {"contract": c["contract"]}, "DAILY_TOTAL", now)
                return None
        c["qcodes"] = codes
        c["qtext"] = [QCODE_TXT.get(x, x) for x in codes]
        try:
            bk_ = brake_check(c, calls, codes, now)
        except Exception:
            bk_ = None
        if bk_:      # v149 (user): never stop calls — the brake is now a warning + ranking penalty, the call still comes
            c["brake"] = bk_[1]
            c.setdefault("risk_warn", []).append("⚠ " + bk_[1])
        if (not c.get("shadow") and c["grade"] == "A" and c["source"] in PULLBACK_SRC
                and not c.get("hold_until") and _qcfg()["pullback"] and c.get("ul_price")):
            try:
                from .instruments import _MEM
                ul_tok = ((_MEM.get("data") or {}).get("eq") or {}).get(c["symbol"])
                from .fullscan import C as _FC
                atr_ = ((_FC.get("feat") or {}).get(c["symbol"]) or {}).get("atr")
            except Exception:
                ul_tok, atr_ = None, None
            if ul_tok:
                imm = dict(c, id=c["id"] + "|IMM", shadow=True, variant="IMMEDIATE", hits=[])   # பழைய rule: உடனே entry
                calls[imm["id"]] = imm
                d.setdefault("pending", {})[c["id"]] = {"call": c, "created": str(now), "sig_ul": c["ul_price"], "ul_sl": c.get("ul_sl"),
                                                        "atr": atr_ or c["ul_price"] * 0.01, "ul_token": ul_tok,
                                                        "hi": c["ul_price"], "lo": c["ul_price"], "pulled": False}
                changed = True
                return None
        if (d.get("edge") or {}).get(c["source"])=="NEGATIVE" and not high_win(c["source"]):
            c.setdefault("risk_warn",[]).append("Negative past P/L · paper review")
            c["review_negative"]=True
        if c["id"] not in calls:
            calls[c["id"]] = c
            changed = True
            return None if c.get("shadow") else c["id"]

    # Never change historical, duplicate or risk-filtered rows on an ordinary scan.
    # A loss record changes the review label of new signals, not scanner availability.
    # பழைய duplicate calls-ஐ ஒன்றாக்கு (ஒரே நாள் · ஒரே contract · intraday/holding ஒன்று)
    seen_ = {}
    for cid_ in sorted(calls, key=lambda k: (calls[k]["date"], calls[k]["time"])):
        x = calls[cid_]
        if x.get("kind") == "PICK":
            continue  # distinct user entries must survive the scanner's de-duplication
        k_ = (x["date"], x["contract"], bool(x.get("hold_until")), bool(x.get("shadow")), x.get("variant"), x["kind"] if x["kind"] in ("MACHINE", "PICK") else "")
        if k_ in seen_:
            keep = calls[seen_[k_]]
            srcs = keep.setdefault("sources", [keep.get("source") or keep["kind"]])
            if (x.get("source") or x["kind"]) not in srcs:
                srcs.append(x.get("source") or x["kind"])
            keep["source_label"] = " + ".join(srcs)
            del calls[cid_]
            changed = True
        else:
            seen_[k_] = cid_

    mins = now.hour * 60 + now.minute
    if live and mins < 15 * 60 + 15:
        for r in list(elite) + list(elite_hold):
            hold = r in elite_hold
            rr = dict(r)
            rr["reasons"] = (["👑 ELITE JACKPOT — இரண்டு scanner"] if r.get("jackpot") else []) + (r.get("why") or [])
            rr["confidence"] = f"{r['confidence']}%"
            c = _new("ELITE HOLD" if hold else "ELITE", "Elite holding" if hold else "Elite intraday", rr, r.get("option"),
                     now, day, 10 if hold else 0, session)
            if c and hold:
                exp2 = (pd.Timestamp(c["expiry"]) - pd.tseries.offsets.BDay(2)).date()
                c["hold_until"] = min(c["hold_until"], str(exp2))
            cid = add(c)
            if cid and r.get("jackpot"):
                o = r.get("option") or {}
                p = o.get("plan") or {}
                tg("🟢👑 ELITE JACKPOT\n" + f"{r['symbol']} {o.get('strike', ''):g} {r['side']} — {'HOLDING' if hold else 'INTRADAY'}" +
                   (" (mirror PE)" if r.get("mirror") else "") +
                   f"\nEntry ₹{p.get('entry')} · SL ₹{p.get('sl')}\n" +
                   " · ".join(f"T{i+1} ₹{t}" for i, t in enumerate(p.get("targets") or [])) +
                   f"\nConfidence {r['confidence']}% · Expiry {o.get('expiry')}\n" + "\n".join("• " + w for w in r.get("why", [])[:5]) +
                   "\n(Paper/alert only — not advice)", f"elite|{cid}")
    if add and live and mins < 15 * 60 + 15:
        # Jackpot: ஒரு நாளுக்கு ஒரு CE + ஒரு PE — 4★+, CONFIRMED, liquid option, risk limit உள்ளே
        for side in ("CE", "PE"):
            if flag.get(f"jackpot_{side}"):
                continue
            c = [r for r in best if r["side"] == side and r.get("stars", 0) >= 4 and not r.get("low_rr")
                 and ((r.get("option") or {}).get("plan") or {}).get("risk_ok")]
            if c:
                cid = add(_new("JACKPOT", "Best setup", c[0], c[0]["option"], now, day))
                if cid:
                    flag[f"jackpot_{side}"] = cid
        for r in best:
            add(_new("INTRADAY", "Breakout/Breakdown", r, r.get("option"), now, day))
        for r in orb:
            if r.get("status") == "CONFIRMED":
                add(_new("INTRADAY", "5-min ORB", r, r.get("option"), now, day))
        for r in voi:
            add(_new("INTRADAY", "Volume+OI", r, r.get("option"), now, day))
        for x in idx:
            pl = (x.get("plans") or {}).get(x.get("suggest"))
            if pl and x.get("confidence") == "OI bias":
                add(_new("INTRADAY", "Index OI", {"symbol": x["index"], "price": x["spot"], "sl": pl["ul_sl"],
                                                  "targets": pl["ul_targets"]}, pl["option"], now, day))
            mg = x.get("mgu")                                      # 👑 Mannan Gamma Unwind (Index)
            plm = (x.get("plans") or {}).get((mg or {}).get("side"))
            if mg and plm:
                add(_new("MANNAN-GU", "👑 Mannan Gamma Unwind", {"symbol": x["index"], "price": x["spot"], "sl": plm["ul_sl"], "targets": plm["ul_targets"],
                                                              "score": 90, "stars": 5, "reasons": ["👑 " + mg["why"]]}, plm["option"], now, day))
    if live and 9 * 60 + 30 <= mins <= 14 * 60 + 30:
        for r in power:   # 🎯 POWER OI: gates எல்லாம் pass ஆன ENTRY CONFIRMED மட்டும்
            o = r.get("option")
            if not o or not o.get("plan"):
                continue
            kind = "POWER-B" if r.get("model") == "B" else "POWER-A"
            rr = {"symbol": r["symbol"], "price": r["ltp"], "sl": r["ul_inval"], "targets": [], "stars": r.get("stars", 4),
                  "confidence": f"{r['grade']} {r['score']}",
                  "reasons": [f"Model {r['model']} · {r.get('level_name')} {r['level']}", f"Retest {r.get('retest_bar', '–')} · entry bar {r.get('entry_bar', '–')}",
                              f"RVOL {r['rvol']}× · RS {r['rs_vs_nifty']:+.2f}%"]}
            src_pw = "POWER OI (reversal research)" if kind == "POWER-B" else ("POWER OI (range mode)" if r.get("range_mode") else "POWER OI")
            if r.get("range_mode"):
                rr["reasons"].insert(0, "🟡 Range mode — stock தனி trend + RS + volume (NIFTY trending இல்லை)")
            c = _new(kind, src_pw, rr, o, now, day)
            if c:
                c.update(ul_token=r.get("ul_token"), ul_inval=r["ul_inval"], trail_after_t1=True, trail_after_t2=True)
                if add(c):
                    tg(f"🎯 POWER OI {r['grade']} ENTRY · Model {r['model']}\n{r['symbol']} {o['strike']:g} {r['side']} ({o['moneyness']}, Δ {o.get('delta')})\n"
                       f"Entry ₹{o['plan']['entry']} · SL ₹{o['plan']['sl']} · T1 ₹{o['plan']['targets'][0]} · T2 ₹{o['plan']['targets'][1]} · T3 ₹{o['plan']['targets'][2]}\n"
                       f"Stock invalidation {r['ul_inval']} · Risk ₹{o['plan']['risk']} · Score {r['score']}\n(Paper/alert only)", f"pw|{c['id']}")
        for x in footprint:   # OI footprint: writers bias உள்ள index — ஒரு index-க்கு ஒரு நாளைக்கு ஒரு call
            pl = x.get("plan")
            fk = f"fp_{x['index']}"
            if not x.get("bias") or not pl or flag.get(fk):
                continue
            r = {"symbol": x["index"], "price": x.get("spot"), "sl": pl.get("ul_sl"), "targets": pl.get("ul_targets"),
                 "stars": 4, "confidence": "OI writers bias", "reasons": [x.get("why", "")]}
            cid = add(_new("INTRADAY", "OI Footprint", r, pl.get("option"), now, day))
            if cid:
                flag[fk] = cid
    if live and mins < 15 * 60 + 15:
        for sig in gu:
            add(_gu_call(sig, now, day))
        GEX_OK = ("GAMMA BREAKOUT", "GAMMA BREAKDOWN", "CALL WALL REJECTION", "PUT WALL REJECTION")
        if 9 * 60 + 45 <= mins <= 14 * 60 + 30:
            for g in gex:     # ⚡ Gamma V3 (GEX): completed 5-min candle wall break / rejection → index ATM call, index/side-க்கு நாளைக்கு ஒன்று
                if g.get("status") != "ESTIMATED":
                    continue
                for sg in g.get("signals") or []:
                    if sg.get("type") not in GEX_OK:
                        continue
                    gk = f"gex_{g['index']}_{sg['side']}"
                    pl = (g.get("plans") or {}).get(sg["side"]) or {}
                    if flag.get(gk) or not (pl.get("option") or {}).get("plan"):
                        continue
                    r = {"symbol": g["index"], "price": g.get("spot"), "sl": pl.get("ul_sl"), "targets": pl.get("ul_targets"),
                         "stars": 4, "confidence": f"GEX {sg['type']}",
                         "reasons": [f"⚡ {sg['type']} — {sg.get('why', '')}", f"Call wall {g.get('call_wall')} · Put wall {g.get('put_wall')} · flip {g.get('flip')}",
                                     g.get("zone", "")]}
                    cid = add(_new("GAMMA", "Gamma V3 (GEX)", r, pl["option"], now, day))
                    if cid:
                        flag[gk] = cid
                        tg(f"⚡ GAMMA V3 · {g['index']} {sg['type']} → {sg['side']}\n{g['index']} {pl['option'].get('strike')} {sg['side']} · Entry ₹{pl['option']['plan'].get('entry')} · SL ₹{pl['option']['plan'].get('sl')}\n(Paper/alert only)", f"gex|{cid}")
        for gm in gamma:  # Gamma: trigger ஆனவுடன் (30-sec tick-லும்) call சேரும், ஒரு index/side-க்கு ஒன்று
            gk = f"gamma_{gm['name']}_{gm['side']}"
            if flag.get(gk) or not (gm.get("option") or {}).get("plan"):
                continue
            r = {"symbol": gm["name"], "price": gm["spot"], "sl": gm["day_low"] if gm["side"] == "CE" else gm["day_high"],
                 "targets": [], "stars": 5, "confidence": "HIGH RISK", "reasons": gm.get("reasons")}
            cid = add(_new("GAMMA", "Gamma blast", r, gm["option"], now, day))
            if cid:
                flag[gk] = cid
    if add and live and mins < 15 * 60 + 15:
        npc = MARKET.get("nifty_pct") or 0
        for p in patterns:
            # V5.3 Pattern 5D upgrade (win 22% இருந்தது): CONFIRMED / TRIGGERED + score ≥70 + NIFTY direction எதிர் இல்லை + 10:00–2:00
            if p.get("status") not in ("CONFIRMED", "TRIGGERED") or (p.get("score") or 0) < 70:
                continue
            if not (10 * 60 <= mins <= 14 * 60):
                continue
            if (p.get("side") == "CE" and npc < -0.15) or (p.get("side") == "PE" and npc > 0.15):
                continue
            if p.get("status") == "TRIGGERED" and not p.get("vol_dry"):
                continue          # breakout முன் volume dry-up இல்லாத triggered pattern = fake break அதிகம்
            r = dict(p)
            r["reasons"] = [f"{p['pattern']} ({p['timeframe']}) {p['status']}", p["confirm_rule"], p.get("note", "")]
            r["confidence"] = f"{p.get('stars', 0)}★"
            add(_new("PATTERN 5D", "Chart pattern", r, p.get("option"), now, day, 5, session))
    # Swing: 3:00 PM-க்கு பிறகு ஒரு முறை publish (அன்றைய close அருகில் confirm)
    if add and live and 14 * 60 + 30 <= mins <= 15 * 60 + 25 and not flag.get("swing"):
        n_ = 0
        for key in ("10", "5"):
            for r in swing.get(key, []):
                n_ += bool(add(_new(f"SWING {key}D", "Swing", r, r.get("option"), now, day, int(key), session)))
        if n_ or mins >= 15 * 60 + 20:     # ஒண்ணும் சேரலைன்னா 3:20 வரை மீண்டும் முயற்சி
            flag["swing"] = now.strftime("%H:%M")
            changed = True

    # ---- update open calls ----
    open_ = [c for c in calls.values() if c["status"] in OPEN]
    for c in open_:
        if (c["kind"] in INTRA or c.get("intraday")) and c["date"] < day and c.get("exch") != "MCX":     # MCX → commodity tracker (இரவு 11:20)
            _close(c, "EOD EXIT", c["ltp"], c["date"] + " 15:20")
            changed = True
    open_ = [c for c in calls.values() if c["status"] in OPEN]
    toks = {}
    pend = d.setdefault("pending", {})
    for k_, pd_ in list(pend.items()):
        if pd_["call"]["date"] != day:
            del pend[k_]
            changed = True
            continue
        toks.setdefault("NSE", []).append(pd_["ul_token"])
        toks.setdefault(pd_["call"]["exch"], []).append(pd_["call"]["token"])
    for c in open_:
        toks.setdefault(c["exch"], []).append(c["token"])
        if c.get("ul_token"):
            toks.setdefault("NSE", []).append(c["ul_token"])
    qs = ag.quotes(toks) if (toks and live) else {}
    # 📥 Pullback entry: breakout-க்கு பிறகு 0.25 ATR pullback → signal price-ஐ மீண்டும் தாண்டினா தான் entry
    for k_, pd_ in list(pend.items()):
        c = pd_["call"]
        uq, oq = qs.get(pd_["ul_token"]), qs.get(c["token"])
        u, o = (_f(uq.get("ltp")) if uq else 0), (_f(oq.get("ltp")) if oq else 0)
        if not u:
            continue
        ce = c["side"] == "CE"
        pd_["hi"], pd_["lo"] = max(pd_["hi"], u), min(pd_["lo"], u)
        if (ce and u <= pd_["hi"] - 0.25 * pd_["atr"]) or (not ce and u >= pd_["lo"] + 0.25 * pd_["atr"]):
            pd_["pulled"] = True
        if pd_["pulled"]:          # pullback-ன் கடைசி low (CE) / high (PE)
            pd_["pl"] = min(pd_.get("pl", u), u) if ce else max(pd_.get("pl", u), u)
        inval = pd_.get("ul_sl") and ((u < pd_["ul_sl"]) if ce else (u > pd_["ul_sl"]))
        expired = now - pd.Timestamp(pd_["created"]) > pd.Timedelta(minutes=45) or mins >= 14 * 60
        if inval or expired:
            _reject(day, c["kind"], c["source"], c, {"contract": c["contract"]}, "PULLBACK_FAILED" if inval else "NO_PULLBACK", now,
                    "stock SL உடைந்தது" if inval else "45 நிமிடத்தில் pullback entry வரல")
            del pend[k_]
            changed = True
            continue
        resumed = pd_["pulled"] and ((u > pd_["sig_ul"] and u >= pd_["pl"] + 0.1 * pd_["atr"]) if ce
                                     else (u < pd_["sig_ul"] and u <= pd_["pl"] - 0.1 * pd_["atr"]))
        if resumed and o:
            ratio = o / c["entry"] if c["entry"] else 1
            from .optmath import MONEY
            mins_ = MONEY.get("mins", (1200, 3000, 6000))
            c["entry"], c["sl"] = round(o, 2), round(c["sl"] * ratio, 2)
            c["targets"] = [round(max(t * ratio, o + m / c["lot"]), 2) for t, m in zip(c["targets"], mins_)]
            c["risk"] = round((o - c["sl"]) * c["lot"] + 150)
            sl_, tg_, risk_, _rc = rupee_plan(c["entry"], c["sl"], c["lot"], False)
            if tg_:
                c.update(sl=sl_, targets=tg_, risk=risk_)
            del pend[k_]
            changed = True
            if c["risk"] > ((load_settings().get("risk") or {}).get("max_risk_per_trade", 2500)):
                _reject(day, c["kind"], c["source"], c, {"contract": c["contract"]}, "RISK_CAP", now, f"pullback entry risk ₹{c['risk']}")
                continue
            c.update(id=c["id"] + "|PB", time=now.strftime("%H:%M"), entry_type="PULLBACK", ltp=o, max_ltp=o, min_ltp=o,
                     time_stop=None)
            calls[c["id"]] = c
            tg(f"📥 PULLBACK ENTRY · {c['source']}\n{c['symbol']} {c['strike']:g} {c['side']} @ ₹{o}\nSL ₹{c['sl']} · " +
               " · ".join(f"T{i+1} ₹{t}" for i, t in enumerate(c["targets"])) + "\nT1 → SL entry+₹1,000 · T2 → SL T1\n(Paper/alert only)",
               f"pb|{c['id']}")
    open_ = [c for c in calls.values() if c["status"] in OPEN]
    for c in open_:
        q = qs.get(c["token"])
        ltp = _f(q.get("ltp")) if q else 0
        if c["kind"] == "PICK":
            tick = paper_quote(c, q, now) if c["date"] == str(now.date()) else None
            if tick is None:
                continue
            ltp, c["paper_tick"] = tick
        if ltp:
            ch_, closed_ = _apply_px(c, ltp, now, tg)
            changed = changed or ch_
            if closed_:
                continue
            gu_ = c["kind"].startswith("GU") or c["kind"] == "GAMMA-UNWIND"
            if not SIMPLE_EXIT and c.get("exit_at") and any(h.startswith(f"T{c['exit_at']} ") for h in c["hits"]):
                _close(c, f"T{c['exit_at']} EXIT", ltp, str(now))
                changed = True
                continue
            if (not SIMPLE_EXIT and c.get("time_stop") and not c.get("hold_until") and not c["kind"].startswith("POWER")
                    and str(now) >= c["time_stop"] and not c["hits"] and ltp < c["entry"] * 1.10):
                _close(c, "TIME STOP", ltp, str(now))      # 30 நிமிடத்தில் +10% வரல → exit
                changed = True
                continue
            if c["kind"] == "GU-CLASSIC" and c.get("ul_token") and c.get("ul_sl"):
                uq = qs.get(c["ul_token"])
                u = _f(uq.get("ltp")) if uq else 0
                if u and ((u < c["ul_sl"]) if c["side"] == "CE" else (u > c["ul_sl"])):
                    _close(c, "STOCK SL", ltp, str(now))
                    tg(f"🛑 GU CLASSIC stock SL: {c['symbol']} {c['strike']:g} {c['side']} — stock ₹{u} zone ₹{c['ul_sl']} தாண்டியது · P/L/lot ₹{c['pnl_lot']}")
                    changed = True
                    continue
            if c["kind"].startswith("POWER") and not SIMPLE_EXIT:
                uq = qs.get(c.get("ul_token")) if c.get("ul_token") else None
                u = _f(uq.get("ltp")) if uq else 0
                if u and ((u < c["ul_inval"]) if c["side"] == "CE" else (u > c["ul_inval"])):
                    _close(c, "INVALIDATED", ltp, str(now))
                    tg(f"❌ POWER OI invalidated: {c['symbol']} {c['strike']:g} {c['side']} @ ₹{ltp} · P/L/lot ₹{c['pnl_lot']}")
                    changed = True
                    continue
                if c.get("time_stop") and str(now) >= c["time_stop"] and not c["hits"] and ltp < c["entry"] * 1.05:
                    _close(c, "TIME STOP", ltp, str(now))
                    changed = True
                    continue
                if mins >= 15 * 60 + 15:
                    _close(c, "EOD EXIT", ltp, str(now))
                    changed = True
                    continue
            if c["kind"].startswith("GU-") and c.get("zone") and c.get("ul_token") and not SIMPLE_EXIT:
                uq = qs.get(c["ul_token"])
                u = _f(uq.get("ltp")) if uq else 0
                inv = u and ((u < c["zone"][0]) if c["side"] == "CE" else (u > c["zone"][1]))
                if inv and (c.get("intraday") or mins >= 15 * 60 + 25):
                    _close(c, "INVALIDATED", ltp, str(now))
                    tg(f"❌ Signal invalidated (stock back in zone): {c['symbol']} {c['strike']:g} {c['side']} @ {ltp} · P/L/lot ₹{c['pnl_lot']}")
                    changed = True
                    continue
            if c["kind"] == "GAMMA-UNWIND" and c.get("zone") and not c["hits"] and mins >= 15 * 60 + 25 and not SIMPLE_EXIT:
                uq = qs.get(c.get("ul_token")) if c.get("ul_token") else None
                u = _f(uq.get("ltp")) if uq else 0
                if u:
                    beyond = u > c["zone"][1] if c["side"] == "CE" else u < c["zone"][0]
                    if beyond:
                        c["zone_broken"] = day
                    elif c.get("zone_broken") and c["zone_broken"] < day:
                        _close(c, "ZONE FAIL EXIT", ltp, str(now))
                        tg(f"GAMMA-UNWIND zone fail exit: {c['symbol']} {c['strike']} {c['side']} @ {ltp}")
                        changed = True
                        continue
        c["pnl_lot"] = round((c["ltp"] - c["entry"]) * c["lot"])
        if live and (c["kind"] in INTRA or c.get("intraday")) and mins >= 15 * 60 + 20 and c["status"] in OPEN and c.get("exch") != "MCX":
            _close(c, "EOD EXIT", c["ltp"], str(now))
            if c["kind"].startswith("GU"):
                tg(f"🕒 15:20 exit: {c['symbol']} {c['strike']:g} {c['side']} @ {c['ltp']} · P/L/lot ₹{c['pnl_lot']}")
            changed = True
        if c.get("hold_until") and c["status"] in OPEN and (
                day > c["hold_until"] or (day == c["hold_until"] and mins >= 15 * 60 + 20)):
            _close(c, "TIME EXIT", c["ltp"], str(now))
            if c["kind"].startswith("GU"):
                tg(f"⏱ Time/expiry exit: {c['symbol']} {c['strike']:g} {c['side']} @ {c['ltp']} · P/L/lot ₹{c['pnl_lot']}")
            changed = True

    for c in calls.values():                              # v267: wrong-price (bad tick / wrong contract) calls → VOID, out of every P/L
        why = bad_price(c)
        if why:
            c.update(status="VOID", pnl_lot=0, recalc=why, void_pl=c.get("pnl_lot"))
            changed = True
    if changed:
        STORE.dirty = True
    STORE.save(force=changed and live)

    allc = sorted(calls.values(), key=lambda c: (c["date"], c["time"]), reverse=True)

    def stats(rows):
        closed = [c for c in rows if c["status"] not in OPEN]
        wins = [c for c in closed if c["pnl_lot"] > 0]
        return {"calls": len(rows), "closed": len(closed), "wins": len(wins),
                "win_rate": round(len(wins) / len(closed) * 100) if closed else None,
                "t1": sum(any(h.startswith("T1") for h in c["hits"]) for c in rows),
                "net": sum(c["pnl_lot"] for c in rows)}
    # v263: History P/L + decisions start from HIST_FROM (29-12-2026) — older calls kept, shown separately as OLD_ALL
    from .ai import HIST_FROM as _HF
    base = [c for c in allc if str(c.get("date") or "") >= _HF]
    # V10: calls உள்ள எல்லா kinds (புது modules — Mannan / Strong / MCX / Chart / AI Pick… தானா சேரும்)
    summary = {k: stats([c for c in base if c["kind"] == k]) for k in sorted({c["kind"] for c in base} | {"INTRADAY", "JACKPOT", "V4", "GOKI"})}
    summary["ALL"] = stats(base)
    summary["ALL"]["since"] = _HF
    try:
        from .ai import net_of as _net, charges as _chg
        for x in allc:
            if x["status"] not in OPEN:
                x["charges"] = _chg(x)
                x["net_lot"] = (x.get("pnl_lot") or 0) - x["charges"]
        summary["ALL"]["net_after"] = round(sum(_net(x) for x in base if x["status"] not in OPEN))
        summary["ALL"]["charges"] = round(sum(_chg(x) for x in base if x["status"] not in OPEN))
    except Exception:
        pass
    try:
        summary["BY_SRC"] = strategy_boxes(base, now, allc)          # v265: one box per strategy (calls since HIST_FROM) — old record removed from the view
    except Exception as e:
        summary["BY_SRC"] = {"err": str(e)[:120]}
    # 🩺 Module health: இன்று calls · மொத்தம் · இன்றைய rejected காரணங்கள்
    health = {}
    for k_ in ("POWER-A", "POWER-B", "ELITE", "ELITE HOLD", "SWING 5D", "SWING 10D", "PATTERN 5D", "GU-INTRADAY", "GU-HOLDING",
               "GAMMA", "ALL ROUNDER", "JACKPOT", "INTRADAY", "MACHINE", "V4", "GOKI"):
        rej = {}
        for x in SKIPPED.get("log") or []:
            if x["kind"] == k_ or (k_ == "SWING 5D" and x["kind"] == "SWING 5D") :
                rej[x["code"]] = rej.get(x["code"], 0) + 1
        health[k_] = {"today": sum(1 for c in allc if c["kind"] == k_ and c["date"] == day), "all": sum(1 for c in allc if c["kind"] == k_),
                      "rejects": sorted(rej.items(), key=lambda kv: -kv[1])[:4]}
    # Setup type ranking — எந்த setup உண்மையில் வேலை செய்கிறது
    groups = {}
    for c in base:
        key = "JACKPOT" if c["kind"] == "JACKPOT" else c.get("source") or c["kind"]
        groups.setdefault(key, []).append(c)
    ranking = []
    for k, rows in groups.items():
        st = stats(rows)
        st["source"] = k
        st["avg"] = round(st["net"] / len(rows)) if rows else 0
        st["t1_rate"] = round(st["t1"] / len(rows) * 100) if rows else 0
        ranking.append(st)
    import numpy as _np
    for k, rows in groups.items():
        st_ = next(x for x in ranking if x["source"] == k)
        n_ = len(rows) or 1
        for i in (1, 2, 3):
            st_[f"t{i}_rate"] = round(sum(any(h.startswith(f"T{i} ") for h in c["hits"]) for c in rows) / n_ * 100)
        st_["sl_rate"] = round(sum(c["status"] == "SL HIT" for c in rows) / n_ * 100)
        closed = [c for c in rows if c["status"] not in OPEN and c.get("mfe_pct") is not None]
        if closed:
            st_["mfe_med"] = round(float(_np.median([c["mfe_pct"] for c in closed])), 1)
            st_["expectancy"] = round(sum(c["pnl_lot"] for c in closed) / len(closed))
        st_["closed_mfe"] = len(closed)
    # Calibration: source வாரியாக (Jackpot calls-ம் அதன் source-க்குள் சேரும்)
    calib, edge = {}, {}
    by_src, by_all = {}, {}
    for c in allc:
        for src_x in (c.get("sources") or [c.get("source") or c["kind"]]):
            by_all.setdefault(src_x, []).append(c)
            if str(c.get("date") or "") >= _HF:
                by_src.setdefault(src_x, []).append(c)
    for k, rows in by_all.items():                     # v263: auto-target calibration still learns from ALL history (targets only, no block)
        closed = [c for c in rows if c["status"] not in OPEN and c.get("mfe_pct") is not None and not c.get("variant")]
        if len(closed) >= 20:
            m = _np.array([c["mfe_pct"] for c in closed])
            calib[k] = {"n": len(closed), "t_pct": [max(5.0, round(float(_np.quantile(m, x)), 1)) for x in (0.4, 0.6, 0.8)]}
    for k, rows in by_src.items():                     # edge (POSITIVE / NEGATIVE → Jackpot) only from calls since HIST_FROM
        # A/B shadow (FILTERED / IMMEDIATE) calls setup-ன் edge-ஐ பாதிக்கக்கூடாது
        closed = [c for c in rows if c["status"] not in OPEN and c.get("mfe_pct") is not None and not c.get("variant")]
        if len(closed) >= 20:
            exp_ = sum(c["pnl_lot"] for c in closed) / len(closed)
            edge[k] = "POSITIVE" if exp_ > 0 else "NEGATIVE"
        else:
            edge[k] = f"DATA {len(closed)}/20"
    for st_ in ranking:
        src_ = st_["source"] if st_["source"] != "JACKPOT" else "Breakout/Breakdown"
        st_["edge"] = edge.get(src_, "DATA 0/20")
        st_["calib"] = (calib.get(src_) or {}).get("t_pct")
    d["calib"] = calib
    d["edge"] = edge
    ranking.sort(key=lambda x: (-(x["win_rate"] or 0), -x["net"]))
    # இன்றைய best calls (live P/L)
    today_rank = sorted([c for c in allc if c["date"] == day], key=lambda c: -c["pnl_lot"])
    best_ids = [c["id"] for c in today_rank[:3] if c["pnl_lot"] > 0]
    today_all = [c for c in allc if c["date"] == day]
    today = [c for c in today_all if not c.get("shadow")]
    paused_today = [c for c in today_all if c.get("shadow")]
    for c in allc[:400]:
        c["action"], c["guide"] = guide(c, now)
    # Segment வாரியாக: இன்று / நேற்று / இந்த வாரம் / இந்த மாதம் / மொத்தம் + நாள் வாரியாக + சமீபத்திய calls
    dts = sorted({c["date"] for c in allc}, reverse=True)
    yday = next((d_ for d_ in dts if d_ < day), None)
    wk = str((pd.Timestamp(day) - pd.Timedelta(days=pd.Timestamp(day).weekday())).date())
    mo = day[:8] + "01"

    def pstat(rows):
        cl = [c for c in rows if c["status"] not in OPEN]
        return {"calls": len(rows), "wins": sum(c["pnl_lot"] > 0 for c in cl), "closed": len(cl),
                "net": sum(c["pnl_lot"] for c in rows),
                "win_rate": round(sum(c["pnl_lot"] > 0 for c in cl) / len(cl) * 100) if cl else None}
    segments = {}
    for src, rows in by_src.items():
        daily = {}
        for c in rows:
            daily.setdefault(c["date"], []).append(c)
        segments[src] = {
            "periods": {"today": pstat([c for c in rows if c["date"] == day]),
                        "yday": pstat([c for c in rows if c["date"] == yday]) if yday else pstat([]),
                        "week": pstat([c for c in rows if c["date"] >= wk]),
                        "month": pstat([c for c in rows if c["date"] >= mo]), "all": pstat(rows)},
            "all_rows": [{"date": c["date"], "closed": c["status"] not in OPEN, "pnl": c.get("pnl_lot") or 0} for c in rows if not c.get("shadow")],
            "daily": [{"date": d_, **pstat(v)} for d_, v in sorted(daily.items(), reverse=True)[:15]],
            "recent": rows[:30]}
    seg_rank = sorted([{"source": k, **v["periods"]["all"],
                        "avg": round(v["periods"]["all"]["net"] / max(v["periods"]["all"]["calls"], 1))}
                       for k, v in segments.items() if v["periods"]["all"]["closed"] >= 10],
                      key=lambda x: (-(x["win_rate"] or 0) * 0 - x["avg"]))
    try:
        from .v3 import validation as _val
        valid = _val(by_src)
    except Exception:
        valid = []
    def ab_stat(rows):
        cl = [c for c in rows if c["status"] not in OPEN]
        return {"calls": len(rows), "closed": len(cl), "win": round(sum(c["pnl_lot"] > 0 for c in cl) / len(cl) * 100) if cl else None,
                "net": sum(c["pnl_lot"] for c in rows), "avg": round(sum(c["pnl_lot"] for c in cl) / len(cl)) if cl else None}
    v31 = [c for c in allc if c.get("ver") == "V3.1" or c.get("variant")]
    ab = {"Grade A — எல்லா rules ✓": ab_stat([c for c in allc if c.get("grade") == "A" and not c.get("shadow")]),
          "Grade B — சின்ன குறை": ab_stat([c for c in allc if c.get("grade") == "B" and not c.get("shadow")]),
          "Grade C — முக்கிய rule fail": ab_stat([c for c in allc if c.get("grade") == "C" and not c.get("shadow")]),
          "Grade A pullback-க்கு பதில் உடனே entry (shadow)": ab_stat([c for c in v31 if c.get("variant") == "IMMEDIATE"])}
    pend_list = [{"symbol": v["call"]["symbol"], "side": v["call"]["side"], "contract": v["call"]["contract"], "source": v["call"]["source"],
                  "since": str(v["created"])[11:16], "pulled": v["pulled"], "sig_ul": v["sig_ul"]} for v in (d.get("pending") or {}).values()]
    return {"ab": ab, "pending": pend_list, "validation": valid, "rejected_today": list(reversed(SKIPPED["log"])) if SKIPPED["day"] == day else [],
            "paused_today": paused_today, "paused_sources": [],
            "skipped_today": SKIPPED["n"] if SKIPPED["day"] == day else 0, "segments": segments, "best_setup": seg_rank[:3], "today": today, "rows": today, "jackpot": [c for c in allc if c["kind"] == "JACKPOT"][:40],
            "jackpot_today": [c for c in today if c["kind"] == "JACKPOT"],
            "swing_open": [c for c in allc if c.get("hold_until") and c["status"] in OPEN],
            "history": base[:150], "summary": summary, "health": health, "ranking": ranking, "best_ids": best_ids, "swing_published": flag.get("swing"),
            "store": "GitHub (நிரந்தரம்)" if STORE.remote else "Server disk (restart / deploy-ல் அழியலாம்)",
            "store_error": STORE.error,
            "note": "5-min snapshot LTP அடிப்படையில் — இடையில் தொட்டு திரும்பியதை miss பண்ணலாம். Paper tracking மட்டும்."}



def add_all_rounder(rows, now):
    """🏅 ALL ROUNDER (≥3 modules + TAKE) → paper call, ஒரு stock/side-க்கு ஒரு நாளைக்கு ஒன்று."""
    mins = now.hour * 60 + now.minute
    if not (9 * 60 + 30 <= mins <= 15 * 60) or now.weekday() >= 5:
        return 0
    n = 0
    with CALLS_LOCK:
        d = STORE.load()
        day = str(now.date())
        flag = d["published"].setdefault(day, {})
        for a in rows:
            if not ((a.get("option") or {}).get("plan")) or not a.get("pro_ok"):
                continue        # V4: ALL ROUNDER PRO rules pass ஆனது மட்டும் (V3.2-ல் 2-module rows எல்லாம் call ஆகி 40 calls/நாள், win 18%)
            if mins > 14 * 60:
                continue
            if sum(1 for x in d["calls"].values() if x["date"] == day and x["kind"] == "ALL ROUNDER") >= 5:
                break
            k = f"ar_{a['symbol']}_{a['side']}"
            if flag.get(k):
                continue
            o = a.get("option") or {}
            r = {"symbol": a["symbol"], "price": a.get("price"), "sl": None, "targets": [], "stars": a["stars"],
                 "confidence": f"{a['confidence']}% · {a['count']} modules",
                 "reasons": [f"{m}: {v['note']}" for m, v in a["modules"].items()] + [f"Strike from {a.get('option_from')}"]}
            r["vol_ratio"] = a.get("vol_ratio")
            c = _new("ALL ROUNDER", "All rounder", r, o, now, day)
            if c and c["id"] not in d["calls"]:
                codes = (c.get("force_codes") or []) + quality_gate(c, d["calls"], now)
                hard_ = {"TIME_OPEN_NOISE", "AFTER_2PM", "COUNTER_TREND", "RANGE_DAY", 
                         "RISK_CAP", "T1_UNREALISTIC", "SL_TIGHT", "RVOL_LT_15"}
                c.update(grade="A" if not codes else ("C" if any(x in hard_ for x in codes) else "B"), qcodes=codes,
                         qtext=[QCODE_TXT.get(x, x) for x in codes])
                if c["grade"] == "C":
                    _reject(day, "ALL ROUNDER", "All rounder", c, {"contract": c["contract"]}, (codes or ["GRADE_C"])[0], now)
                    continue
                c["reasons"] = ["🏅 ALL ROUNDER PRO ✓"] + c["reasons"]
                d["calls"][c["id"]] = c
                flag[k] = c["id"]
                STORE.dirty = True
                n += 1
                if not c.get("shadow"):  # v110: filtered (shadow) calls send no alert
                    tg(f"🏅 ALL ROUNDER · {a['count']} modules\n{a['symbol']} {o.get('strike', ''):g} {a['side']}\n"
                       f"Entry ₹{c['entry']} · SL ₹{c['sl']} · " + " · ".join(f"T{i+1} ₹{t}" for i, t in enumerate(c["targets"])) +
                       f"\nConfidence {a['confidence']}% · " + ", ".join(a["modules"].keys()) + "\n(Paper/alert only)", f"ar|{c['id']}")
        if n:
            STORE.save(force=True)
    return n


def add_machine(rows, now):
    """💰 2K PROFIT MACHINE → paper call. T1 = ₹2,000/lot-ல் exit. நாளைக்கு max 5 · ₹10K target / ₹-4,500 stop."""
    from .fullscan import machine_day, MACHINE as MC
    mins = now.hour * 60 + now.minute
    if not (9 * 60 + 30 <= mins <= 14 * 60) or now.weekday() >= 5:
        return 0
    n = 0
    with CALLS_LOCK:
        d = STORE.load()
        day = str(now.date())
        for m in rows:
            dd = machine_day(now)
            if dd["stop"] or f"{m['symbol']}|{m['side']}" in dd["symbols"]:
                continue
            opt = {"token": m.get("token"), "exch": m.get("exch") or "NFO", "contract": m["contract"],
                   "strike": m["strike"], "type": m["side"], "expiry": m["expiry"], "lot": m["lot"],
                   "plan": {"entry": m["entry"], "sl": m["sl"], "targets": m["targets"], "risk": m["risk"],
                            "risk_ok": m["risk"] <= MC["max_risk"], "money": True, "reward_ok": True}}
            r = {"symbol": m["symbol"], "price": None, "sl": None, "targets": [], "stars": 5, "vol_ratio": m.get("vol_ratio"),
                 "confidence": f"Machine score {m['score']}",
                 "reasons": ["💰 2K PROFIT MACHINE — T1 ₹2,000/lot-ல் exit"] + m["why"] + ["Modules: " + ", ".join(m["modules"])]}
            c = _new("MACHINE", "2K Profit Machine", r, opt, now, day)
            if not c or c["id"] in d["calls"]:
                continue
            c.update(trail_after_t1=True, trail_after_t2=True, grade="A", qcodes=[], qtext=[])
            d["calls"][c["id"]] = c
            STORE.dirty = True
            n += 1
            if not c.get("shadow"):  # v110: filtered (shadow) calls send no alert
                tg(f"💰 2K PROFIT MACHINE\n{m['symbol']} {m['strike']:g} {m['side']} · expiry {m['expiry']}\nEntry ₹{m['entry']} · SL ₹{m['sl']} · "
                   f"T1 ₹{m['targets'][0]} (≈₹2,000/lot)\nScore {m['score']} · " + ", ".join(m["why"][:3]) + "\n(Paper/alert only — guarantee இல்லை)",
                   f"mc|{c['id']}")
        if n:
            STORE.save(force=True)
    return n


def pick_hours(row, now):
    end = 23 * 60 if row.get("exch") == "MCX" else 15 * 60 + 20
    return now.weekday() < 5 and 9 * 60 + 15 <= now.hour * 60 + now.minute < end


def pick_retry(calls, row):
    rid = row.get("request_id")
    if not isinstance(rid, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{6,72}", rid):
        return None
    return next((c for c in calls.values() if c.get("kind") == "PICK" and c.get("request_id") == rid
                 and c.get("contract") == row.get("contract") and c.get("exch") == row.get("exch")), None)


def add_pick(row, ltp, now, lots=1):
    """✋ My pick (Live Board-ல் நீங்க தேர்ந்தது) → paper call. Entry = இப்போ LTP. ₹ rules: SL ≤ ₹2,500 · T1 ₹2K · T2 ₹4K · T3 ₹6K."""
    mcx_ = row.get("exch") == "MCX"
    if not pick_hours(row, now):
        return None, "Market நேரம் இல்லை" + (" (MCX 9:15 AM – 11:00 PM)" if mcx_ else "")
    if not (row.get("token") and row.get("contract") and row.get("lot") and ltp):
        return None, "Option data இல்லை (strike / token)"
    day = str(now.date())
    with CALLS_LOCK:
        d = STORE.load()
        prev = pick_retry(d["calls"],row)
        if prev:
            return prev, "ஏற்கெனவே பதிவாகியுள்ளது"
        if any(x["date"] == day and x["kind"] == "PICK" and x["contract"] == row["contract"] and x["status"] in OPEN for x in d["calls"].values()):
            return None, "இதை ஏற்கனவே pick பண்ணிட்டீங்க"
        opt = {"token": str(row["token"]), "exch": row.get("exch") or "NFO", "contract": row["contract"], "strike": row.get("strike"),
               "type": row["side"], "expiry": row.get("expiry"), "lot": int(row["lot"]),
               "plan": {"entry": float(ltp), "sl": float(row.get("sl") or ltp * 0.7), "targets": [float(ltp) * 1.2], "risk": 0,
                        "risk_ok": True, "money": True, "reward_ok": True}}
        r = {"symbol": row["symbol"], "price": None, "sl": None, "targets": [], "stars": 0, "confidence": "My pick",
             "reasons": ["✋ நீங்க Live Board-ல் pick பண்ணது"] + ([f"Modules: {', '.join(row.get('src_modules') or [])}"] if row.get("src_modules") else [])
                        + ([f"🟠 Early: {row['early']}"] if row.get("early") else [])}
        c = _new("PICK", "My pick", r, opt, now, day)
        if not c:
            return None, "Plan உருவாக்க முடியல (SL / target)"
        base = c["id"]
        seq = 1
        while c["id"] in d["calls"]:
            seq += 1
            c["id"] = f"{base}|{seq}"
        if row.get("paper_tick"):
            c["paper_tick"] = row["paper_tick"]
        if row.get("request_id"):
            c["request_id"] = str(row["request_id"])[:72]
        c.update(grade="P", qcodes=[], qtext=[], picked_rank=row.get("rank"), lots=max(1, int(lots or 1)), paper=True,
                 from_src=row.get("from_src") or "Smart Rank")
        d["calls"][c["id"]] = c
        STORE.dirty = True
        STORE.save(force=True)
    return c, "✓ Pick ஆச்சு — live-ஆ track ஆகும்"


def cancel_pick(cid, now):
    with CALLS_LOCK:
        d = STORE.load()
        c = d["calls"].get(cid)
        if not c or c["kind"] != "PICK" or c["status"] not in OPEN:
            return False
        c.update(status="CANCELLED", exit=c.get("ltp"), exit_time=now.strftime("%H:%M"))
        STORE.dirty = True
        STORE.save(force=True)
    return True


def add_goki(rows, now):
    """👑 Goki Mannan Jackpot → paper call (top 3, score ≥70, scanner 9/9). நாளைக்கு max 5 · symbol+side-க்கு ஒன்று."""
    if now.weekday() >= 5 or not (9 * 60 + 30 <= now.hour * 60 + now.minute <= 15 * 60 + 20):
        return 0
    rows = [r for r in rows if r.get("hold") or now.hour * 60 + now.minute <= 14 * 60 + 30]
    n = 0
    day = str(now.date())
    with CALLS_LOCK:
        d = STORE.load()
        mine = [x for x in d["calls"].values() if x["date"] == day and x["kind"] == "GOKI"]
        for r in rows:
            if len(mine) + n >= 5:
                break
            if any(x["symbol"] == r["symbol"] and x["side"] == r["side"] for x in mine):
                continue
            o = r.get("option") or {}
            if not ((o.get("plan") or {}).get("entry") and o.get("token")):
                continue
            rr = {"symbol": r["symbol"], "price": r["price"], "sl": r["sl"], "targets": r.get("targets") or [], "stars": 5,
                  "vol_ratio": r.get("vol_ratio"), "confidence": f"Goki score {r['score']}",
                  "reasons": [f"👑 {r['scanner']} {'9/9' if r['full'] else '8/9'}"] + [f"{'✓' if v else '✗'} {k}" for k, v in r["chk"].items()]}
            c = _new("GOKI", "Goki Mannan Jackpot", rr, o, now, day, hold=r.get("hold") or 0, session=pd.Timestamp(day) if r.get("hold") else None)
            if not c or c["id"] in d["calls"]:
                continue
            c.update(grade="A", qcodes=[], qtext=[], goki={"scanner": r["scanner"], "score": r["score"], "found": r.get("found")})
            d["calls"][c["id"]] = c
            mine.append(c)
            n += 1
            if not c.get("shadow"):  # v110: filtered (shadow) calls send no alert
                tg(f"👑 GOKI MANNAN JACKPOT\n{r['symbol']} {o.get('strike'):g} {r['side']} · {r['scanner']}\nEntry ₹{c['entry']} · SL ₹{c['sl']} · "
                   f"T1 ₹{c['targets'][0]} / T2 ₹{c['targets'][1]} / T3 ₹{c['targets'][2]}\nScore {r['score']} (paper/alert only)", f"goki|{c['id']}")
        if n:
            STORE.dirty = True
            STORE.save(force=True)
    return n


def exit_pick(cid, ltp, now, tick=None):
    """📝 Paper trade manual exit — இப்போ LTP-ல் close."""
    with CALLS_LOCK:
        d = STORE.load()
        c = d["calls"].get(cid)
        if not c or c["kind"] != "PICK" or c["status"] not in OPEN:
            return False, "Open paper trade இல்லை"
        if not ltp or (tick and c.get("paper_tick") and tick < c["paper_tick"]):
            return False, "Quote பழையது. மீண்டும் முயற்சி செய்யுங்க."
        px = float(ltp)
        if tick:
            c["paper_tick"] = tick
        c["ltp"] = px
        _close(c, "MANUAL EXIT", px, str(now))
        STORE.dirty = True
        STORE.save(force=True)
    return True, f"Exit ₹{px} — P/L ₹{c['pnl_lot'] * c.get('lots', 1):,}"


def add_movers(rows, now):
    """🚀 Top Movers → paper call. நாளைக்கு max 4 · symbol-க்கு ஒன்று."""
    n = 0
    day = str(now.date())
    with CALLS_LOCK:
        d = STORE.load()
        mine = [x for x in d["calls"].values() if x["date"] == day and x["kind"] == "MOVERS"]
        for r in rows:
            if len(mine) + n >= 25:
                break
            if any(x["symbol"] == r["symbol"] and x["side"] == r["side"] for x in mine):
                continue
            o = r.get("option") or {}
            if not ((o.get("plan") or {}).get("entry") and o.get("token")):
                continue
            rr = {"symbol": r["symbol"], "price": r["price"], "sl": r["sl"], "targets": r.get("targets") or [], "stars": 4,
                  "vol_ratio": r.get("vol_ratio"), "confidence": f"Movers score {r['score']}", "reasons": ["🚀 Top mover"] + r["why"]}
            c = _new("MOVERS", "Top Movers", rr, o, now, day)
            if not c or c["id"] in d["calls"]:
                continue
            c.update(grade="A" if r["score"] >= 80 else "B", qcodes=[], qtext=[])
            d["calls"][c["id"]] = c
            mine.append(c)
            n += 1
            if not c.get("shadow"):  # v110: filtered (shadow) calls send no alert
                tg(f"🚀 TOP MOVER · {r['symbol']} {o.get('strike'):g} {r['side']} ({r['pct']:+.2f}%, vol {r['vol_ratio']}×)\nEntry ₹{c['entry']} · SL ₹{c['sl']} · T1 ₹{c['targets'][0]} (paper)", f"mov|{c['id']}")
        if n:
            STORE.dirty = True
            STORE.save(force=True)
    return n


def add_breakouts(rows, now):
    """📈 Breakout CE / 📉 Breakdown PE V2 → call. side-க்கு நாளைக்கு max 3 · symbol-க்கு ஒன்று."""
    n = 0
    day = str(now.date())
    with CALLS_LOCK:
        d = STORE.load()
        mine = [x for x in d["calls"].values() if x["date"] == day and x["kind"] == "BREAKOUT"]
        for r in rows:
            if sum(1 for x in mine if x["side"] == r["side"]) >= 3:
                continue
            if any(x["symbol"] == r["symbol"] for x in mine):
                continue
            o = r.get("option") or {}
            if not ((o.get("plan") or {}).get("entry") and o.get("token")):
                continue
            src = "Breakout CE" if r["side"] == "CE" else "Breakdown PE"
            rr = {"symbol": r["symbol"], "price": r["price"], "sl": r["sl"], "targets": r.get("targets") or [], "stars": r["stars"],
                  "vol_ratio": r.get("vol_ratio"), "confidence": f"{r['stars']}★ · score {r['score']}", "reasons": [f"{'📈' if r['side'] == 'CE' else '📉'} {src}"] + r["why"]}
            c = _new("BREAKOUT", src, rr, o, now, day)
            if not c or c["id"] in d["calls"]:
                continue
            c.update(grade="A" if r["score"] >= 75 else "B", qcodes=[], qtext=[])
            d["calls"][c["id"]] = c
            mine.append(c)
            n += 1
            if not c.get("shadow"):  # v110: filtered (shadow) calls send no alert
                tg(f"{'📈' if r['side'] == 'CE' else '📉'} {src} {r['stars']}★ · {r['symbol']} {o.get('strike'):g} {r['side']}\nEntry ₹{c['entry']} · SL ₹{c['sl']} · T1 ₹{c['targets'][0]} (paper)", f"bo|{c['id']}")
        if n:
            STORE.dirty = True
            STORE.save(force=True)
    return n


def add_simple(kind, src, rows, now, max_day=10 ** 6):
    """V2 modules (5-min ORB / Volume+OI) → நேரடி call. நாளைக்கு max · symbol+side-க்கு ஒன்று."""
    n = 0
    day = str(now.date())
    with CALLS_LOCK:
        d = STORE.load()
        mine = [x for x in d["calls"].values() if x["date"] == day and x["kind"] == kind]
        for r in rows:
            if len(mine) >= max_day:
                break
            if any(x["symbol"] == r["symbol"] and x["side"] == r["side"] for x in mine):
                continue
            o = r.get("option") or {}
            rr = {"symbol": r["symbol"], "price": r.get("price"), "sl": r.get("sl"), "targets": r.get("targets") or [], "stars": r.get("stars", 3),
                  "vol_ratio": r.get("vol_ratio"), "confidence": f"{r.get('stars', 3)}★ · score {r.get('score')}",
                  "reasons": [f"⚡ {src} V2"] + list(r.get("reasons") or [])[:4]}
            c = _new(kind, src, rr, o, now, day)
            if not c or c["id"] in d["calls"]:
                continue
            c.update(grade="A" if (r.get("score") or 0) >= 75 else "B", qcodes=[], qtext=[])
            d["calls"][c["id"]] = c
            mine.append(c)
            n += 1
            if not c.get("shadow"):  # v110: filtered (shadow) calls send no alert
                tg(f"⚡ {src} {r.get('stars', 3)}★ · {r['symbol']} {o.get('strike'):g} {r['side']}\nEntry ₹{c['entry']} · SL ₹{c['sl']} · T1 ₹{c['targets'][0]} (paper)", f"v2|{c['id']}")
        if n:
            STORE.dirty = True
            STORE.save(force=True)
    return n


def add_aipick(rows, now, max_day=10 ** 6):
    """🤖 AI Pick → call (feat + p_win save). நாளைக்கு max 5 · symbol-க்கு ஒன்று."""
    n = 0
    day = str(now.date())
    with CALLS_LOCK:
        d = STORE.load()
        mine = [x for x in d["calls"].values() if x["date"] == day and x["kind"] == "AIPICK"]
        for r in rows:
            if len(mine) >= max_day:
                break
            if any(x["symbol"] == r["symbol"] for x in mine):
                continue
            o = r["option"]
            rr = {"symbol": r["symbol"], "price": r.get("price"), "sl": r.get("sl"), "targets": r.get("targets") or [], "stars": 5,
                  "vol_ratio": r.get("vol"), "score": r.get("score"), "feat": r["feat"],
                  "confidence": f"AI {round((r.get('p') or 0) * 100)}%" if r.get("p") else f"AI (learning) score {r.get('score')}",
                  "reasons": [f"🤖 AI pick · from {r['src']}"] + list(r.get("why") or [])}
            c = _new("AIPICK", "🤖 AI Pick", rr, o, now, day)
            if not c or c["id"] in d["calls"]:
                continue
            c.update(grade="A", qcodes=[], qtext=[], ai_p=r.get("p"), ai_from=r["src"])
            d["calls"][c["id"]] = c
            mine.append(c)
            n += 1
            if not c.get("shadow"):  # v110: filtered (shadow) calls send no alert
                tg(f"🤖 AI PICK · {r['symbol']} {o.get('strike'):g} {r['side']} · win வாய்ப்பு {round((r.get('p') or 0) * 100)}%\nEntry ₹{c['entry']} · SL ₹{c['sl']} · T1 ₹{c['targets'][0]} (paper)", f"ai|{c['id']}")
        if n:
            STORE.dirty = True
            STORE.save(force=True)
    return n


def add_gu_classic(c0, ev, now, K, lite=False):
    """🎯 GU CLASSIC → swing call: targets +25/50/75/100% premium · option SL 40% cap + stock zone SL ·
    max 5 நாள் · expiry-க்கு முந்தைய நாள் exit. நாளைக்கு max 5 · symbol-க்கு ஒன்று."""
    day = str(now.date())
    with CALLS_LOCK:
        d = STORE.load()
        mine = [x for x in d["calls"].values() if x["date"] == day and x["kind"] == "GU-CLASSIC"]
        if any(x["symbol"] == c0["symbol"] for x in mine):        # v107: no daily cap
            return 0
        if lite and sum(1 for x in mine if (x.get("gu") or {}).get("lite")) >= K.get("lite_max", 3):
            return 0
        opt = {"token": c0["token"], "exch": c0["exch"], "contract": c0["contract"], "strike": c0["strike"], "type": c0["side"],
               "expiry": c0["expiry"], "lot": c0["lot"],
               "plan": {"entry": ev["entry"], "sl": ev["sl"], "targets": ev["targets"], "risk": round((ev["entry"] - ev["sl"]) * c0["lot"]),
                        "risk_ok": True, "money": True, "reward_ok": True, "v4": True}}
        r = {"symbol": c0["symbol"], "price": None, "sl": ev.get("ul_sl"), "targets": [], "stars": 5,
             "confidence": f"GU CLASSIC · OI −{ev['drop']}%{' (strong)' if ev.get('strong') else ''}",
             "reasons": [("🎯 GU CLASSIC LITE — 0.9.2 gates ✓ + OI unwind + " + str(ev.get("core_n")) + "/4 core checks") if lite
                         else "🎯 GU CLASSIC (0.9.2 rules) — 5 checks ஒரே 5-min candle-ல் ✓"] + [f"{'✓' if v else '✗'} {k}" for k, v in ev["checks"].items()]
                        + [f"ℹ {k}: {'✓' if v else '✗' if v is False else '–'}" for k, v in (ev.get("info") or {}).items()]}
        c = _new("GU-CLASSIC", "Gamma Unwind Classic", r, opt, now, day, hold=K["hold_days"], session=pd.Timestamp(day))
        if not c or c["id"] in d["calls"]:
            return 0
        exp_prev = str((pd.Timestamp(c0["expiry"]) - pd.tseries.offsets.BDay(1)).date())
        c["hold_until"] = min(c.get("hold_until") or exp_prev, exp_prev)
        c.update(grade="A" if not lite else "B", qcodes=[], qtext=[], ul_token=c0.get("ul_token"), ul_sl=ev.get("ul_sl"),
                 trail_after_t1=True, trail_after_t2=True, gu={"lite": lite, "drop": ev.get("drop")}, source_label="GU Classic LITE" if lite else "GU Classic")
        if (ev.get("checks") or {}).get("C · Quiet base (4–12 bars ≤1 ATR)"):        # v128: quiet-base GU calls won 4/4 (Oct 30–Nov 17; small sample)
            c["source_label"] = ("GU Classic ⭐ quiet base")
            c["reasons"] = list(c.get("reasons") or []) + ["⭐ Quiet base ✓ — every past GU call with a quiet base won (4/4, small sample)"]
        d["calls"][c["id"]] = c
        STORE.dirty = True
        STORE.save(force=True)
        if not c.get("shadow"):  # v110: filtered (shadow) calls send no alert
            tg(f"🎯 GU CLASSIC{' LITE' if lite else ''} TRADE ALERT\n{c0['symbol']} {c0['strike']:g} {c0['side']} · expiry {c0['expiry']}\nEntry ₹{c['entry']} · SL ₹{c['sl']} (stock zone ₹{ev.get('ul_sl')})\n"
               + " / ".join(f"T{i+1} ₹{t}" for i, t in enumerate(c["targets"])) + f"\nOI −{ev['drop']}% · hold ≤5 நாள் · {c['hold_until']} exit\n(alert only · not advice)", f"guc|{c['id']}")
    return 1



PAUSED_SRC = set()


def module_health(d, now, runs=None):
    """🩺 ஒவ்வொரு module-ம் வேலை செய்யுதா: கடைசி call · இன்று calls · இன்று reject ஆனது (எந்த gate) · நிலை."""
    import collections
    from .rising241 import GAMMA
    day = str(now.date())
    runs = runs or {}
    calls = [x for x in (d.get("calls") or {}).values()
             if x.get("kind")!="PICK" and x.get("status")!="VOID" and not _is_dup_shadow(x)]
    joined = collections.Counter()
    last, today, hid, hid_pl, hid_why = {}, collections.Counter(), collections.Counter(), collections.Counter(), {}
    for x in calls:
        src = x.get("source") or x["kind"]
        k = f"{x['date']} {x.get('time') or ''}"
        if k > last.get(src, ""):
            last[src] = k
        if x["date"] == day:
            if x.get("shadow"):
                if not _is_dup_shadow(x):
                    hid[src] += 1
                    hid_pl[src] += x.get("pnl_lot") or 0
                    hid_why.setdefault(src, x.get("shadow_why"))
            else:
                today[src] += 1
        for other in set(x.get("sources") or []) - {src}:
            if other:
                last[other] = max(k,last.get(other,""))
                if x["date"] == day:
                    joined[other] += 1
    recent = recent_form(d)
    tiers = strategy_tiers(d, recent)
    rej = collections.defaultdict(collections.Counter)
    if SKIPPED.get("day") == day:
        for r in SKIPPED["log"]:
            rej[r.get("source") or r.get("kind")][r["code"]] += 1
    pv = proven_sources(d)
    rows = []
    for src in set(last) | set(rej) | set(runs) | set(GAMMA):
        lk = last.get(src, "")
        days = (pd.Timestamp(day) - pd.Timestamp(lk[:10])).days if lk else None
        rc = rej.get(src) or collections.Counter()
        tr_ = tiers.get(src) or {}
        rf = recent.get(src) or {}
        if today[src]:
            st="🟢 இன்று call பதிவு"
        elif hid[src]:
            st=f"🟡 Paper WATCH · {hid_why.get(src) or 'quality filter'}"
        elif joined[src]:
            st="🟢 மற்றொரு signal உடன் இணைந்தது"
        elif rc:
            st="🟡 Filter · "+rc.most_common(1)[0][0]
        else:
            st="⚪ இன்று தனி signal இல்லை"
        if joined[src]:
            st+=f" · merged {joined[src]}"
        if runs.get(src):
            st+=" · "+runs[src]
        if rf.get("n",0)>=5 and (rf.get("win") or 0)>=60 and rf.get("net",0)>0:
            st+=" · 🏅 high-win"
        elif rf.get("net",0)<0 or (tr_.get("tier")=="RETIRED" and not rf):
            st+=" · ⚠ negative P/L"
        rows.append({"source": src, "last": lk, "days": days, "today": today[src], "hidden": hid[src], "hidden_pl": round(hid_pl[src]),
                     "recent": f"last {rf['n']}: {rf['win']}% win · ₹{rf['net']:+,}" if rf else None, "rejects": sum(rc.values()),
                     "top": [f"{k} ×{v}" for k, v in rc.most_common(2)], "status": st, "proven": src in pv})
    # v120: V4 strategies always listed (they used to vanish when no call came) — with the live setup and why it is not a call yet
    try:
        from . import v4 as _V4
        S4 = _V4.settings()
        have = {r["source"] for r in rows}
        for k in _V4.STRATS:
            src = f"V4 {_V4.SNAME[k]}"
            on = S4["strategies"].get(k, True)
            ss = [x for x in (_V4.STATE.get("setups") or []) if x.get("strategy") == k]
            st_ = (ss[0] if ss else None)
            info = (f"{st_['index']} {st_['side']} · {st_['status']} · score {st_['score']}/{st_.get('bar', S4['min_score']):g}"
                    + (f" · ⛔ {st_['block'][0]}" if st_.get("block") else "")) if st_ else "no setup forming right now"
            if src in have:
                for r in rows:
                    if r["source"] == src:
                        r["v4"] = info
                        r["status"] += " · V4 OFF" if not on else " · "+info
                continue
            rows.append({"source": src, "last": last.get(src, ""), "days": None, "today": today[src], "rejects": 0, "top": [],
                         "status": ("⚪ V4 enabled · " if on else "⛔ OFF in V4 settings · ") + info, "proven": src in pv, "v4": info})
    except Exception:
        pass
    rows.sort(key=lambda r: ({"🔴": 0, "🟡": 1, "⏸": 2, "⚪": 3, "🟢": 4}.get(r["status"][:1], 5), r["source"]))
    return rows



def index_diag(d, now):
    """📊 Index calls today: calls made per index + every rejection (gate code + module) — shows exactly why an index call did not come."""
    day = str(now.date())
    out = {}
    for ix in ("NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX"):
        calls = sorted([{k: x.get(k) for k in ("time", "source", "side", "strike", "status", "pnl_lot")} for x in (d.get("calls") or {}).values()
                        if x.get("date") == day and x.get("symbol") == ix and x.get("kind") != "PICK" and not x.get("shadow")], key=lambda r: str(r["time"]))
        rej = [r for r in (SKIPPED["log"] if SKIPPED.get("day") == day else []) if r.get("symbol") == ix][-12:]
        out[ix] = {"calls": calls, "rejects": rej[::-1]}
    return out
