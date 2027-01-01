"""📋 v269 TODAY SETUPS — one paper call book for the 7 screen modules.

🚀 F&O Advanced · 🧠 KRT AI Intelligence · 🤖 Mannan AI · 📈 Chart Room · 📐 Patterns · 📡 Sector Radar · 🚀 KRT Momentum

Each module's own rule picks the setup (this file does not invent signals). A picked setup becomes ONE dated paper call
(date · time · strike · entry = live premium · SL · T1 / T2 · tag JACKPOT / BREAKOUT), once a day per module + symbol + side.
Tracked on live option quotes: SL → closed · T1 → SL moves to cost · T2 → closed · 15:20 (MCX 23:25) time exit.
P/L = (exit − entry) × lot, paper, before charges. Stored 45 days → History P/L boxes with the same module name + win %.
Information + paper only — no orders.
"""
from __future__ import annotations

MODULES = [
    ("fnoadv", "🚀 F&O Advanced"), ("intel", "🧠 KRT AI Intelligence"), ("mannan", "🤖 Mannan AI"), ("chart", "📈 Chart Room"),
    ("pat", "📐 Patterns"), ("radar", "📡 Sector Radar"), ("mom", "🚀 KRT Momentum"), ("news", "📰 News Intelligence"),
]
NAME = dict(MODULES)
CFG = dict(max_day=8, nse_from="09:20", nse_last="14:45", nse_exit="15:20", mcx_last="22:45", mcx_exit="23:25", keep_days=45,
           max_open=3, stop_after_sl=3, start=None, min_sl_stock=0.12, min_sl_index=0.10, t1_r=1.2, t2_r=2.0)
# v271 per-module limits (31-12 / 01-01 review: Sector Radar took 8 calls in 3 minutes at 09:20–09:23, all SL on a 2.5–4 % premium SL)
LIMITS = {"radar": dict(max_day=4, max_open=2, stop_after_sl=2, start="09:45"), "pat": dict(max_day=5, max_open=2, start="09:45"),
          "mom": dict(max_day=4, max_open=2, start="09:45"), "fnoadv": dict(max_day=5, start="09:30")}
INDEXES = ("NIFTY", "BANKNIFTY", "FINNIFTY", "SENSEX", "MIDCPNIFTY")


def _lim(mod, k):
    return (LIMITS.get(mod) or {}).get(k, CFG.get(k))


def noise_sl(r):
    """premium SL never tighter than 12 % (stock) / 10 % (index) of entry — a 2–4 % option SL is hit by normal 5-min noise.
    Targets keep at least 1.2 R / 2 R from the (new) risk. Returns a copy."""
    e, s_ = float(r["entry"]), float(r["sl"])
    mn = CFG["min_sl_index"] if str(r.get("symbol", "")).upper() in INDEXES else CFG["min_sl_stock"]
    if (e - s_) / e >= mn:
        return r
    s2 = round(e * (1 - mn), 2)
    R = e - s2
    T = [float(t) for t in (r.get("targets") or []) if t]
    t1 = max(T[0] if T else 0, e + CFG["t1_r"] * R)
    t2 = max(T[1] if len(T) > 1 else 0, e + CFG["t2_r"] * R)
    return dict(r, sl=s2, targets=[round(t1, 2), round(t2, 2)], why=(str(r.get("why") or "") + f" · SL ₹{s_:g}→₹{s2:g} (min {int(mn * 100)} %)")[:200])
OPEN = ("OPEN", "T1 HIT")


def _ok_row(r):
    try:
        return bool(r.get("token")) and float(r.get("entry") or 0) > 0 and float(r.get("sl") or 0) > 0 \
            and float(r["sl"]) < float(r["entry"]) and (r.get("side") in ("CE", "PE"))
    except (TypeError, ValueError):
        return False


def record(book, mod, rows, day, hm):
    """rows: dicts with symbol, side, strike, expiry, contract, token, exch, lot, entry, sl, targets, why, tag, score.
    Returns the number of new calls. Never more than CFG['max_day'] a module a day."""
    L = book.setdefault("list", [])
    have = {(x["mod"], x["symbol"], x["side"]) for x in L if x["date"] == day}
    mine = [x for x in L if x["date"] == day and x["mod"] == mod]
    n_day = len(mine)
    n_open = sum(1 for x in mine if x["status"] in OPEN)
    streak = 0
    for x in sorted([x for x in mine if x["status"] not in OPEN], key=lambda x: x.get("exit_time") or x["time"]):
        streak = streak + 1 if str(x["status"]).startswith("SL") else 0
    st_ = _lim(mod, "start")
    if streak >= _lim(mod, "stop_after_sl") or (st_ and hm < st_):
        return 0                                     # 2–3 SL in a row → that module rests for the day · no entry in the opening noise
    new = 0
    for r in rows or []:
        if n_day >= _lim(mod, "max_day") or n_open >= _lim(mod, "max_open") or not _ok_row(r):
            continue
        r = noise_sl(r)
        k = (mod, str(r["symbol"]).upper(), r["side"])
        if k in have:
            continue
        mcx = (r.get("exch") or "NFO") == "MCX"
        if not (CFG["nse_from"] <= hm <= (CFG["mcx_last"] if mcx else CFG["nse_last"])):
            continue
        T = [float(t) for t in (r.get("targets") or []) if t and float(t) > float(r["entry"])][:3]
        if not T:
            e, s = float(r["entry"]), float(r["sl"])
            T = [round(e + 1.5 * (e - s), 2), round(e + 3 * (e - s), 2)]
        L.append({"mod": mod, "name": NAME.get(mod, mod), "date": day, "time": hm, "symbol": k[1], "side": r["side"],
                  "strike": r.get("strike"), "expiry": r.get("expiry"), "contract": r.get("contract"), "token": str(r["token"]),
                  "exch": r.get("exch") or "NFO", "lot": int(r.get("lot") or 1), "entry": round(float(r["entry"]), 2),
                  "sl": round(float(r["sl"]), 2), "sl0": round(float(r["sl"]), 2), "targets": [round(t, 2) for t in T],
                  "ltp": round(float(r["entry"]), 2), "status": "OPEN", "pnl": 0, "why": str(r.get("why") or "")[:160],
                  "tag": r.get("tag") or "", "score": r.get("score"), "high": round(float(r["entry"]), 2)})
        have.add(k)
        n_day += 1
        n_open += 1
        new += 1
    return new


def track(book, quotes, day, hm):
    """quotes: {token: ltp}. Updates open calls of today; yesterday's still-open NSE calls close at their last price."""
    ch = 0
    for x in book.get("list") or []:
        if x["status"] not in OPEN:
            continue
        mcx = x.get("exch") == "MCX"
        if x["date"] != day:
            x["status"], x["exit_time"] = "TIME EXIT", "EOD"
            ch += 1
            continue
        p = quotes.get(str(x["token"]))
        if p:
            x["ltp"] = round(float(p), 2)
            x["high"] = max(x.get("high") or 0, x["ltp"])
        T = x.get("targets") or []
        px = x["ltp"]
        if px <= x["sl"]:
            x["status"] = "SL HIT" if x["status"] == "OPEN" else "T1 → COST"
            x["exit_time"] = hm
        elif len(T) > 1 and px >= T[1]:
            x["status"], x["exit_time"] = "T2 HIT ✓", hm
        elif T and px >= T[0] and x["status"] == "OPEN":
            x["status"], x["sl"] = "T1 HIT", x["entry"]
        elif hm >= (CFG["mcx_exit"] if mcx else CFG["nse_exit"]):
            x["status"], x["exit_time"] = "TIME EXIT", hm
        x["pnl"] = round((x["ltp"] - x["entry"]) * (x.get("lot") or 1))
        ch += 1
    return ch


def prune(book, cutoff):
    book["list"] = [x for x in book.get("list") or [] if x.get("date", "") >= cutoff][-1500:]


def _stats(L):
    done = [x for x in L if x["status"] not in OPEN]
    w = sum(1 for x in done if (x.get("pnl") or 0) > 0)
    return {"n": len(L), "open": len(L) - len(done), "closed": len(done), "wins": w,
            "win": round(w / len(done) * 100) if done else None, "net": round(sum(x.get("pnl") or 0 for x in L))}


def view(book, day, extra=None):
    """→ {modules: [{key, name, today, stats_today, stats_all}], top: today's JACKPOT / BREAKOUT calls first}."""
    L = list(book.get("list") or []) + list(extra or [])
    out = []
    for key, name in MODULES:
        M = [x for x in L if x["mod"] == key]
        T = sorted([x for x in M if x["date"] == day], key=lambda x: (x["status"] not in OPEN, not x.get("tag"), x["time"]), reverse=False)
        out.append({"key": key, "name": name, "today": T, "st_today": _stats(T), "st_all": _stats(M)})
    allT = [x for x in L if x["date"] == day]
    top = sorted([x for x in allT if x.get("tag")], key=lambda x: (x["status"] not in OPEN, x["time"]))[:10]
    return {"modules": out, "top": top, "today": _stats(allT), "all": _stats(L)}


def book_rows(book, extra=None):
    """call-book shape for the History P/L strategy boxes (same module name)."""
    return [{"source": x["name"], "kind": "MOD", "date": x["date"], "time": x["time"], "symbol": x["symbol"], "strike": x.get("strike"),
             "side": x["side"], "entry": x["entry"], "sl": x.get("sl"), "sl0": x.get("sl0"), "targets": x.get("targets"), "lot": x.get("lot"),
             "exit": x.get("ltp"), "status": "OPEN" if x["status"] in OPEN else x["status"], "pnl_lot": x.get("pnl") or 0}
            for x in list(book.get("list") or []) + list(extra or []) if x.get("entry")]
