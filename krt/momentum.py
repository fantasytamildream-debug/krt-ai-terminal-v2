"""v257 🚀 KRT MOMENTUM — "Before the Move" scanner.

1. Historical Jackpot Scanner — same strike & same expiry option, daily closes: 1D / 3D / 1W(5) / 10D / 13D / 1M(21 sessions) %,
   2X / 3X / 5X / 10X tags (last close ÷ lowest close of the last 21 sessions).
   Data: Angel ONE_DAY candles of the CURRENT series option contracts (ATM ± 1 strike, CE + PE, every F&O stock), fetched only
   OUTSIDE market hours, a few hundred per run, stopping when the Angel candle lane pauses. Saved in data/cache/momentum/.
2. Past Pattern Learning — for every contract-day: did the premium reach ≥ 2× within the next 10 sessions? Features of the
   underlying that day (tight range, volume pickup, near / above 20-day high-low, above/below 20-DMA, sector 5-day strength,
   premium compression). For each feature: hit-rate WITH vs WITHOUT it (lift) — failures counted, not only winners.
   OI history is not in Angel daily candles → shown as "not available", never guessed.
3. Early Jackpot Watchlist (live) — today's stocks that look like the learned winners: 🟡 FORMING → 🟠 ALMOST READY →
   🟢 CONFIRMED (level broken + volume) → 🔵 BEST SETUP (strike, entry, SL, T1–T3 from the Sector Radar).
4. Self-learning — every evening the watchlist snapshot is saved; later sessions check whether those names really moved, so the
   watchlist gets its own record by stage. Past patterns do NOT guarantee the next move.
"""
import json
import math
import statistics
import threading
import time
from pathlib import Path

DIR = Path(__file__).resolve().parents[1] / "data" / "cache" / "momentum"
WIN = {"1D": 1, "3D": 3, "1W": 5, "10D": 10, "13D": 13, "1M": 21}
CFG = dict(x2=2.0, fwd=10, min_prem=1.0, tight_k=1.8, vol_k=1.3, near_pct=2.0, prem_tight=25.0, per_run=350, gap_s=0.7, market_trickle=40)
STATE = dict(busy=False, last_run=None, last_msg="", learn_t=None)
_LOCK = threading.Lock()


def _ist(now=None):
    t = time.gmtime((now or time.time()) + 19800)
    return t, time.strftime("%Y-%m-%d", t), t.tm_hour * 60 + t.tm_min


def after_hours(now=None):
    t, _, hm = _ist(now)
    return t.tm_wday >= 5 or hm < 9 * 60 or hm >= 15 * 60 + 45


def _load(name, default):
    try:
        return json.loads((DIR / name).read_text())
    except Exception:
        return default


def _save(name, obj):
    try:
        DIR.mkdir(parents=True, exist_ok=True)
        f = DIR / name
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(obj, separators=(",", ":"), default=str))
        tmp.replace(f)
    except Exception:
        pass


# ───────────────────────────────────────────── 1. data: option daily candles (after hours, incremental)
def universe(inst, spots, contracts_fn, today):
    """ATM ± 1 strike CE + PE of the current series (nearest expiry ≥ 3 days away) for every stock with a spot price."""
    out = []
    for sym, px in spots.items():
        try:
            _, rows = contracts_fn(inst, sym, 1)
        except Exception:
            continue
        if not rows or not px:
            continue
        exps = sorted({r[2] for r in rows if str(r[2]) >= today})
        if not exps:
            continue
        exp = next((x for x in exps if (time.mktime(time.strptime(str(x)[:10], "%Y-%m-%d")) - time.mktime(time.strptime(today, "%Y-%m-%d"))) >= 3 * 86400), exps[-1])
        rs = [r for r in rows if r[2] == exp]
        ks = sorted({float(r[3]) for r in rs})
        if not ks:
            continue
        i = min(range(len(ks)), key=lambda j: abs(ks[j] - px))
        pick = set(ks[max(0, i - 1):i + 2])
        for r in rs:
            if float(r[3]) in pick and r[4] in ("CE", "PE"):
                out.append(dict(sym=sym, strike=float(r[3]), side=r[4], expiry=str(r[2]), contract=r[1], token=str(r[0]),
                                exch=r[6] if len(r) > 6 else "NFO", lot=r[5] if len(r) > 5 else None))
    return out


def backfill(items, candles_fn, paused_fn=None, now=None, per_run=None, sleep=time.sleep, market=False):
    """Fetch / extend ONE_DAY candles for the given option contracts. Returns (fetched, total).
    v265 market=True: a slow trickle during market hours (only candles up to YESTERDAY, never-seen contracts only, not marked as
    updated today → the evening run still adds today's close)."""
    import pandas as pd
    if not after_hours(now) and not market:
        return 0, 0
    store = _load("opt_daily.json", {})
    t, today, _ = _ist(now)
    todo = []
    for it in items:
        s = store.get(it["token"])
        if (not s) if market else (not s or s.get("upd") != today):
            todo.append(it)
    todo.sort(key=lambda it: (it["token"] in store, it["sym"]))        # never-seen contracts first
    n = 0
    end = pd.Timestamp(today) - pd.Timedelta(minutes=1) if market else pd.Timestamp(today) + pd.Timedelta(hours=16)
    for it in todo[:per_run or CFG["per_run"]]:
        if paused_fn and _busy(paused_fn):
            STATE["last_msg"] = "Angel candle lane paused — will continue next run"
            break
        try:
            df = candles_fn(it["exch"], it["token"], "ONE_DAY", end - pd.Timedelta(days=95), end)
        except Exception:
            df = None
        rows = []
        if df is not None and len(df):
            for ix, r in df.iterrows():
                rows.append([str(pd.Timestamp(ix).date()), float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"]), float(r.get("volume") or 0)])
        old = store.get(it["token"]) or {}
        if not rows and not old:                         # v268: Angel gave nothing (busy) → don't store an empty contract (it was never retried)
            sleep(CFG["gap_s"])
            continue
        merged = {r[0]: r for r in (old.get("rows") or [])}
        for r in rows:
            merged[r[0]] = r
        store[it["token"]] = dict(it, rows=[merged[k] for k in sorted(merged)][-80:], upd=("partial" if market else today))
        n += 1
        if n % 25 == 0:
            _save("opt_daily.json", store)
        sleep(CFG["gap_s"])
    # drop expired series
    store = {k: v for k, v in store.items() if str(v.get("expiry", "9999")) >= today}
    _save("opt_daily.json", store)
    return n, len(store)


# ───────────────────────────────────────────── 1b. Top option movers
def movers(store=None, side="ALL", top=40):
    store = store if store is not None else _load("opt_daily.json", {})
    out = []
    for tk, s in store.items():
        R = [r for r in s.get("rows") or [] if r[4] and r[4] > 0]
        if len(R) < 2 or (side != "ALL" and s.get("side") != side):
            continue
        last = R[-1][4]
        ch = {}
        for k, w in WIN.items():
            ch[k] = round((last / R[-1 - w][4] - 1) * 100) if len(R) > w and R[-1 - w][4] >= .05 else None
        lo21 = min(r[4] for r in R[-22:])
        mult = last / lo21 if lo21 >= .05 else None
        tag = next((f"{x}X" for x in (10, 5, 3, 2) if mult and mult >= x), None)
        out.append(dict(token=tk, sym=s["sym"], strike=s["strike"], side=s["side"], expiry=s["expiry"], contract=s.get("contract"), lot=s.get("lot"),
                        last=last, ch=ch, mult=None if mult is None else round(mult, 2), tag=tag, n=len(R), asof=R[-1][0]))
    out.sort(key=lambda x: -(x["ch"].get("1W") if x["ch"].get("1W") is not None else x["ch"].get("1D") or -999))
    return out[:top]


# ───────────────────────────────────────────── 2. pattern learning
def ufeat(D, i, side, sec_ret=None, mkt_ret=None):
    """Underlying features at daily index i (close of that day). D = list of [date, o, h, l, c, v]."""
    if i < 21:
        return None
    c = D[i][4]
    trs = [max(D[j][2] - D[j][3], abs(D[j][2] - D[j - 1][4]), abs(D[j][3] - D[j - 1][4])) for j in range(i - 19, i + 1)]
    atr = sum(trs) / len(trs)
    r5 = max(x[2] for x in D[i - 4:i + 1]) - min(x[3] for x in D[i - 4:i + 1])
    v3 = statistics.mean(x[5] for x in D[i - 2:i + 1])
    v20 = statistics.mean(x[5] for x in D[i - 22:i - 2]) or 1
    hi20 = max(x[2] for x in D[i - 20:i])
    lo20 = min(x[3] for x in D[i - 20:i])
    ma20 = statistics.mean(x[4] for x in D[i - 19:i + 1])
    up = side == "CE"
    f = dict(tight=r5 <= CFG["tight_k"] * atr * 1.0 + 1e-9 if atr else False,
             vol_pickup=v3 / v20 >= CFG["vol_k"],
             near_level=(0 <= (hi20 - c) / c * 100 <= CFG["near_pct"]) if up else (0 <= (c - lo20) / c * 100 <= CFG["near_pct"]),
             breakout=(c > hi20) if up else (c < lo20),
             trend=(c > ma20) if up else (c < ma20))
    if sec_ret is not None and mkt_ret is not None:
        f["sector_lead"] = (sec_ret > mkt_ret) if up else (sec_ret < mkt_ret)
    return f


FEATS = [("tight", "Tight consolidation (5-day range ≤ 1.8× daily ATR)"), ("vol_pickup", "Volume accumulation (3-day avg ≥ 1.3× of 20-day)"),
         ("near_level", "Near previous resistance / support (≤ 2 % from 20-day high / low)"), ("breakout", "Previous 20-day high / low breakout close"),
         ("trend", "Above / below 20-DMA (VWAP behaviour, daily proxy)"), ("sector_lead", "Sector 5-day strength vs market"),
         ("prem_tight", "Premium compression (5-day option range ≤ 25 %)")]


def learn(store, under, sec_of=None, now=None):
    """under: {sym: [[date,o,h,l,c,v], ...]} closed daily candles. Returns stats + examples (winners AND failures)."""
    sec_of = sec_of or {}
    # sector & market 5-day returns per date
    ret5 = {}
    for s, D in under.items():
        for i in range(5, len(D)):
            if D[i - 5][4]:
                ret5.setdefault(D[i][0], {})[s] = D[i][4] / D[i - 5][4] - 1
    secd, mktd = {}, {}
    for d, m in ret5.items():
        mktd[d] = statistics.median(m.values()) if m else 0
        by = {}
        for s, r in m.items():
            if sec_of.get(s):
                by.setdefault(sec_of[s], []).append(r)
        secd[d] = {k: statistics.mean(v) for k, v in by.items()}
    rows, wins, fails = [], [], []
    for tk, s in store.items():
        P = [r for r in s.get("rows") or [] if r[4] and r[4] > 0]
        D = under.get(s["sym"])
        if len(P) < CFG["fwd"] + 6 or not D:
            continue
        di = {r[0]: k for k, r in enumerate(D)}
        for j in range(5, len(P) - CFG["fwd"]):
            d, c = P[j][0], P[j][4]
            if c < CFG["min_prem"] or d not in di:
                continue
            fut = max(r[4] for r in P[j + 1:j + 1 + CFG["fwd"]])
            hit = fut >= CFG["x2"] * c
            sr = (secd.get(d) or {}).get(sec_of.get(s["sym"]))
            f = ufeat(D, di[d], s["side"], sr, mktd.get(d))
            if not f:
                continue
            p5 = P[j - 4:j + 1]
            lo, hi = min(r[3] for r in p5), max(r[2] for r in p5)
            f["prem_tight"] = (hi / lo - 1) * 100 <= CFG["prem_tight"] if lo > 0 else False
            rows.append((f, hit))
            core = f.get("tight") and f.get("vol_pickup") and f.get("near_level")
            if hit and len(wins) < 400:
                wins.append(dict(sym=s["sym"], strike=s["strike"], side=s["side"], date=d, prem=c, peak=fut, x=round(fut / c, 1), f=f))
            elif core and not hit and len(fails) < 400:
                fails.append(dict(sym=s["sym"], strike=s["strike"], side=s["side"], date=d, prem=c, peak=fut, x=round(fut / c, 2), f=f))
    N = len(rows)
    H = sum(1 for _, h in rows if h)
    base = round(100 * H / N, 1) if N else None
    stats = []
    for k, label in FEATS:
        w = [h for f, h in rows if f.get(k)]
        wo = [h for f, h in rows if k in f and not f.get(k)]
        hw = round(100 * sum(w) / len(w), 1) if w else None
        hwo = round(100 * sum(wo) / len(wo), 1) if wo else None
        stats.append(dict(k=k, label=label, n_with=len(w), hit_with=hw, n_without=len(wo), hit_without=hwo,
                          lift=round(hw / base, 2) if hw is not None and base else None))
    combos = {}
    for name, ks in (("core: tight + volume + near level", ("tight", "vol_pickup", "near_level")),
                     ("core + sector lead", ("tight", "vol_pickup", "near_level", "sector_lead")),
                     ("core + premium compression", ("tight", "vol_pickup", "near_level", "prem_tight")),
                     ("breakout + volume", ("breakout", "vol_pickup"))):
        sel = [h for f, h in rows if all(f.get(k) for k in ks)]
        combos[name] = dict(n=len(sel), hit=round(100 * sum(sel) / len(sel), 1) if sel else None, keys=list(ks))
    wins.sort(key=lambda x: -x["x"])
    out = dict(t=now or time.time(), n=N, hits=H, base=base, stats=stats, combos=combos, wins=wins[:40], fails=fails[-40:],
               fwd=CFG["fwd"], x2=CFG["x2"], oi="OI history Angel daily candles-ல் இல்லை — OI buildup கணக்கில் இல்லை (guess பண்ணலை)")
    return out


# ───────────────────────────────────────────── 3. live Early Jackpot Watchlist
def watchlist(radar, under, learned=None):
    """radar = Sector Radar build() output (live). under = daily candles. Stage rules are the learned winner shape."""
    if not radar or not radar.get("setups"):
        return []
    sec = {x["sector"]: x for x in radar.get("sectors") or []}
    best = {(c["sym"], c["side"]): c for c in radar.get("best") or []}
    dist = {x["sym"]: x for x in radar.get("distance") or []}
    out = []
    for x in radar["setups"]:
        D = under.get(x["sym"])
        try:                                             # v268: no daily history yet → still list it from the live radar checks (was skipped → empty tab)
            f = (ufeat(D, len(D) - 1, x["side"]) or {}) if D and len(D) >= 25 else {}
        except Exception:
            f = {}
        S = sec.get(x["sector"]) or {}
        lead = bool(S) and S.get("pct", 0) * (1 if x["side"] == "CE" else -1) > 0 and S is (radar["sectors"][0] if x["side"] == "CE" else radar["sectors"][-1])
        vol_now = any(c["k"] == "Volume" and c["ok"] for c in x["checks"])
        level_ok = any(c["k"] in ("Weekly", "First 5m") and c["ok"] for c in x["checks"])
        dd = dist.get(x["sym"])
        have = dict(tight=bool(f.get("tight")), vol=bool(f.get("vol_pickup")) or vol_now, near=bool(f.get("near_level")) or bool(dd and dd["dist"] <= .5),
                    sector=lead or bool(S and S.get("pct", 0) * (1 if x["side"] == "CE" else -1) > .3))
        k = sum(have.values())
        b = best.get((x["sym"], x["side"]))
        if b:
            stage = "BEST SETUP"
        elif x["status"] == "ALL PASS" or (level_ok and vol_now and k >= 3):
            stage = "CONFIRMED"
        elif k >= 3 and (not dd or dd["dist"] <= .6):
            stage = "ALMOST READY"
        elif k >= 2 and (have["tight"] or not f):
            stage = "FORMING"
        else:
            continue
        pat = "Tight range" if have["tight"] else "Base forming" if have["near"] else "Volume pickup"
        wait = []
        if not have["vol"]:
            wait.append("Volume pickup")
        if not level_ok:
            wait.append("15m close above high" if x["side"] == "CE" else "15m close below low")
        if not have["sector"]:
            wait.append("Sector support")
        out.append(dict(sym=x["sym"], side=x["side"], strike=x.get("strike"), stage=stage, pattern=pat, have=have,
                        to_level=dd["dist"] if dd else None, level=dd["level"] if dd else None, wait=wait or ["Premium breakout"],
                        ltp=x["ltp"], pct=x["pct"], sector=x.get("sector"), best=b))
    order = {"BEST SETUP": 0, "CONFIRMED": 1, "ALMOST READY": 2, "FORMING": 3}
    out.sort(key=lambda z: (order[z["stage"]], z["to_level"] if z["to_level"] is not None else 9))
    return out[:30]


# ───────────────────────────────────────────── 4. self-learning record
def snapshot(wl, day):
    """Save today's watchlist (once per day, evening) so later sessions can score it."""
    J = _load("watch_hist.json", {})
    if day in J or not wl:
        return
    J[day] = [dict(sym=w["sym"], side=w["side"], stage=w["stage"], ltp=w["ltp"]) for w in wl]
    _save("watch_hist.json", dict(list(J.items())[-60:]))


def record(under, move_pct=3.0, days=5):
    """Did yesterday's watched names move ≥ 3 % on the call side within 5 sessions? Win % by stage."""
    J = _load("watch_hist.json", {})
    res = {}
    for day, L in J.items():
        for w in L:
            D = under.get(w["sym"]) or []
            i = next((k for k, r in enumerate(D) if r[0] > day), None)
            if i is None or len(D) < i + 1:
                continue
            fw = D[i:i + days]
            if not fw:
                continue
            d = 1 if w["side"] == "CE" else -1
            best = max((r[2] - w["ltp"]) if d > 0 else (w["ltp"] - r[3]) for r in fw) / w["ltp"] * 100
            R = res.setdefault(w["stage"], [0, 0])
            R[0] += 1
            R[1] += best >= move_pct
    return {k: dict(n=v[0], hit=round(100 * v[1] / v[0]) if v[0] else None) for k, v in res.items()}


def _busy(paused_fn, limit=10):
    """v268: Angel paused() returns SECONDS to wait (1 s spacing counted as 'busy' before → the job never ran in market hours)."""
    try:
        v = paused_fn()
        return (v is True) or (not isinstance(v, bool) and float(v or 0) > limit)
    except Exception:
        return False


def run_evening(items_fn, candles_fn, paused_fn, under_fn, sec_of, now=None):
    """Background job (outside market hours): backfill → learn → save. Safe to call often; does work at most every 10 min."""
    mkt = not after_hours(now)
    if STATE["busy"] or (mkt and not CFG.get("market_trickle")):
        return
    if STATE["last_run"] and time.time() - STATE["last_run"] < (300 if mkt else 600):
        return
    STATE["busy"] = True
    try:
        items = items_fn()
        if mkt:                                         # v265: market hours → slow trickle (≤ market_trickle contracts / 10 min) so the tab fills the first day
            if paused_fn and _busy(paused_fn):
                STATE["last_msg"] = "market நேரம் · Angel candle lane busy — அடுத்த 5 நிமிடம்"
                return
            got, total = backfill(items, candles_fn, paused_fn, now, per_run=CFG["market_trickle"], market=True)
            STATE["last_msg"] = f"market trickle: {got} contracts (up to yesterday) · {total} stored · முழு backfill 15:45-க்கு பிறகு"
        else:
            got, total = backfill(items, candles_fn, paused_fn, now)
            STATE["last_msg"] = f"backfill {got} contracts this run · {total} stored"
        _, today, _ = _ist(now)
        L = _load("learn.json", {})
        if L.get("day") != today or got:
            store = _load("opt_daily.json", {})
            under = under_fn(sorted({s["sym"] for s in store.values()}))
            res = learn(store, under, sec_of, now)
            res["day"] = today
            _save("learn.json", res)
            STATE["learn_t"] = time.time()
    except Exception as e:
        STATE["last_msg"] = f"momentum job error: {type(e).__name__} {e}"
    finally:
        STATE["last_run"] = time.time()
        STATE["busy"] = False


def explain(m, L=None):
    """v262: plain Tamil — is this premium going up or down, what it means for the stock, what to do, history chance. Not a promise."""
    ch = m.get("ch") or {}
    d1, d3, w1 = ch.get("1D"), ch.get("3D"), ch.get("1W")
    up = [v for v in (d1, d3) if v is not None]
    ce = m.get("side") == "CE"
    if up and all(v > 0 for v in up):
        trend, tcls = "🚀 Premium ஏறிக்கொண்டிருக்கு", "up"
    elif up and all(v < 0 for v in up):
        trend, tcls = "🔻 Premium இறங்கிக்கொண்டிருக்கு", "dn"
    else:
        trend, tcls = "↔ திசை மாறுது (நேற்று ஒரு பக்கம், இன்று வேறு)", "yl"
    stock = ("stock ஏறுது" if ce else "stock இறங்குது") if tcls == "up" else ("stock இறங்குது" if ce else "stock ஏறுது") if tcls == "dn" else "stock திசை தெளிவில்லை"
    mult, last = m.get("mult") or 0, m.get("last") or 0
    if tcls == "up" and mult >= 2:
        act = f"ஏற்கனவே {mult:g}× ஏறிடுச்சு — இப்போ துரத்த வேண்டாம். அடுத்த நாள் pullback ஆகி 15-min candle மறுபடி {m['side']} பக்கம் close ஆனா மட்டும் paper."
    elif tcls == "up":
        act = f"ஏறுது — stock அதே திசையில் 15-min close உடைத்தால் {m['sym']} {m['strike']:g} {m['side']} paper entry (premium ≈ ₹{last:g}). SL = premium 30% கீழ்."
    elif tcls == "dn":
        opp = "PE" if ce else "CE"
        act = f"விழுது — இந்த {m['side']} வேண்டாம். அதே stock {opp} பக்கம் ஏறுதான்னு பார்."
    else:
        act = "காத்திரு — 2 நாள் ஒரே திசை வந்தால் மட்டும் பார்."
    base = (L or {}).get("base")
    fwd = (L or {}).get("fwd") or CFG["fwd"]
    chance = (f"கடந்த history-ல் இது போன்ற contract {CFG['x2']:g}× ஆனது {base}% ({fwd} sessions-க்குள்)" if base is not None else
              "History இன்னும் சேகரிக்கிறது — chance % evening backfill-க்கு பிறகு வரும்")
    lot = m.get("lot")
    return dict(m, trend=trend, tcls=tcls, stock=stock, act=act, chance=chance, cost=round(last * lot) if lot and last else None)


def build(radar=None, under=None, side="ALL"):
    store = _load("opt_daily.json", {})
    L = _load("learn.json", {})
    mv = [explain(m, L) for m in movers(store, side)]
    wl = watchlist(radar, under or {}, L) if radar else []
    return dict(ok=True, movers=mv, learn=L or None, watch=wl, record=record(under or {}), stored=len(store), state=dict(STATE),
                note="Past patterns do not guarantee the next move. % = what happened in stored history. Paper only.")


def replay(token, under):
    """Before the Move: underlying daily candles + the option's daily closes, the first 'early watch' day (core shape seen)
    and the breakout day, so you can SEE what happened before the jump."""
    store = _load("opt_daily.json", {})
    s = store.get(str(token))
    if not s:
        return dict(ok=False, msg="contract history இல்லை")
    D = under.get(s["sym"]) or []
    P = [r for r in s.get("rows") or [] if r[4]]
    if not D or len(P) < 3:
        return dict(ok=False, msg="history குறைவு")
    pmap = {r[0]: r for r in P}
    days = [r for r in D if r[0] >= P[0][0]][-40:]
    di = {r[0]: k for k, r in enumerate(D)}
    flags = []
    for r in days:
        f = ufeat(D, di[r[0]], s["side"]) or {}
        flags.append(dict(d=r[0], **{k: bool(v) for k, v in f.items()}))
    pk = max(range(len(P)), key=lambda k: P[k][4])
    pk_d = P[pk][0]
    early = next((x["d"] for x in flags if x["d"] < pk_d and x.get("tight") and (x.get("vol_pickup") or x.get("near_level"))), None)
    brk = next((x["d"] for x in flags if x["d"] < pk_d and x["d"] >= (early or "") and x.get("breakout")), None)
    return dict(ok=True, contract=s.get("contract"), sym=s["sym"], strike=s["strike"], side=s["side"], under=days,
                prem=[pmap.get(r[0]) for r in days], flags=flags, early=early, breakout=brk, peak=pk_d,
                checks=dict(tight=any(x.get("tight") for x in flags if early and x["d"] <= early),
                            volume=any(x.get("vol_pickup") for x in flags if brk and x["d"] <= brk),
                            level=bool(brk)))
