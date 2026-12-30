"""v260 🩺 STRATEGY DOCTOR — reads the real call book (closed paper calls, after costs) and, per strategy:

  • record: calls, win %, net, profit factor, avg win / avg loss, worst loss
  • WHERE the money was lost: net by time of day, side, market direction (with / against NIFTY), score, volume, R:R, premium size
  • the best "skip when …" filter (one or two), chosen on the OLDER 70 % of trading days and accepted only if it ALSO improves the
    NEWER 30 % (out-of-sample) and keeps ≥ 50 % of the winners. Accepted filters are applied as an extra gate (paper) for that
    strategy; each rejected candidate shows the reason "🩺 Doctor filter".
  • for profitable strategies: why no call came (persisted gate reasons per day, survives restarts)

Small samples are flagged; nothing here guarantees future results.
"""
import json
import threading
import time
from collections import Counter, defaultdict
from pathlib import Path

from .adaptive import net
from . import strategy_guard as SG

OPEN = {"OPEN", "T1 HIT", "T2 HIT", "T3 HIT", "T4 HIT", "LIVE", "RUNNING"}
MIN_N, MIN_REMOVED, KEEP_WIN = 20, 4, 0.5
_C = {"t": 0, "n": -1, "res": None}
_LK = threading.Lock()
import os
LOG = Path(os.environ.get("DOCTOR_LOG") or Path(__file__).resolve().parents[1] / "logs" / "strategy_reasons.json")


def key_of(c):
    return c.get("guard259") or SG.identify(c.get("kind"), c.get("source")) or ("src:" + str(c.get("source") or c.get("kind")))


def label(k):
    return SG.LABELS.get(k) or (k[4:] if k.startswith("src:") else k)


def _num(x):
    try:
        return float(x)
    except Exception:
        return None


def features(c):
    from .ai import feat_of_call
    f = dict(feat_of_call(c) or {})
    f.pop("module", None)
    e, sl, t = _num(c.get("entry")), _num(c.get("sl0") or c.get("sl")), (c.get("targets") or [None])[0]
    t = _num(t)
    if e and sl and t and e > sl:
        rr = (t - e) / (e - sl)
        f["rr"] = "<1" if rr < 1 else "1-2" if rr < 2 else "2+"
    if e:
        f["premium"] = "<₹10" if e < 10 else "₹10-50" if e < 50 else "₹50-200" if e < 200 else "₹200+"
    f["side"] = c.get("side") or "?"
    tm = str(c.get("time") or "")
    if len(tm) >= 4:
        h = int(tm[:2]) * 60 + int(tm[3:5])
        f["clock"] = "09:15-10:00" if h < 600 else "10:00-12:00" if h < 720 else "12:00-13:30" if h < 810 else "13:30-15:30" if h < 930 else "evening"
    return f


def _closed(calls):
    out = []
    for c in calls:
        if c.get("status") in OPEN or c.get("status") in ("VOID", "CANCELLED", None) or c.get("kind") == "PICK":
            continue
        a, est = net(c)
        if a is None:
            continue
        lots = _num(c.get("lots")) or 1
        out.append((str(c.get("date")), a * lots, c))
    out.sort(key=lambda r: (r[0], str(r[2].get("time"))))
    return out


def _stats(rows):
    n = len(rows)
    w = [a for _, a, _ in rows if a > 0]
    l = [a for _, a, _ in rows if a <= 0]
    gp, gl = sum(w), -sum(l)
    return dict(n=n, win=round(100 * len(w) / n) if n else None, net=round(gp - gl), pf=round(gp / gl, 2) if gl else None,
                avg_win=round(gp / len(w)) if w else None, avg_loss=round(-gl / len(l)) if l else None, worst=round(min(l)) if l else None)


def _filters(rows):
    cand = defaultdict(list)
    for i, (_, a, c) in enumerate(rows):
        for k, v in features(c).items():
            cand[(k, str(v))].append(i)
    return cand


def _gain(rows, idx):
    removed = [rows[i][1] for i in idx]
    return -sum(removed), sum(1 for a in removed if a > 0), len(removed)


def best_filter(rows):
    """Choose on the older 70 % of days, accept only if the newer 30 % also improves."""
    days = sorted({d for d, _, _ in rows})
    if len(rows) < MIN_N or len(days) < 5:
        return None, "sample குறைவு (≥20 closed calls, ≥5 days தேவை)"
    cut = days[int(len(days) * .7) - 1]
    tr = [r for r in rows if r[0] <= cut]
    te = [r for r in rows if r[0] > cut]
    if len(te) < 4:
        return None, "out-of-sample calls குறைவு"
    wins_tr = sum(1 for _, a, _ in tr if a > 0) or 1
    best = None
    ctr = _filters(tr)
    for f, idx in ctr.items():
        g, wl, nr = _gain(tr, idx)
        if nr < MIN_REMOVED or g <= 0 or (wins_tr - wl) < KEEP_WIN * wins_tr:
            continue
        if best is None or g > best[1]:
            best = (f, g, nr, wl)
    if not best:
        return None, "நஷ்டத்தை குறைக்கும் தனி filter கிடைக்கவில்லை"
    f = best[0]
    te_idx = [i for i, (_, a, c) in enumerate(te) if str(features(c).get(f[0])) == f[1]]
    g2, wl2, nr2 = _gain(te, te_idx)
    ok = g2 > 0 and nr2 >= 1
    return dict(feature=f[0], value=f[1], train_saved=round(best[1]), train_removed=best[2], train_wins_lost=best[3],
                test_saved=round(g2), test_removed=nr2, test_wins_lost=wl2, validated=ok,
                ta=f"'{f[0]} = {f[1]}' ஆன calls-ஐ skip செய்திருந்தால்: பழைய நாட்களில் ₹{best[1]:,.0f} மிச்சம் ({best[2]} calls, {best[3]} winners இழப்பு)"
                   + (f"; புதிய நாட்களில் (சோதனை) ₹{g2:,.0f} மிச்சம் ✓" if ok else f"; ஆனால் புதிய நாட்களில் உதவவில்லை ({g2:+,.0f}) ✗")), None


def where(rows):
    out = {}
    for k in ("clock", "side", "trend", "score", "volume", "rr", "premium", "type"):
        b = defaultdict(lambda: [0, 0, 0.0])
        for _, a, c in rows:
            v = features(c).get(k)
            if v is None:
                continue
            s = b[str(v)]
            s[0] += 1
            s[1] += a > 0
            s[2] += a
        if b:
            out[k] = sorted(({"v": v, "n": s[0], "win": round(100 * s[1] / s[0]), "net": round(s[2])} for v, s in b.items()), key=lambda z: z["net"])
    return out


def analyze(calls, now=None):
    by = defaultdict(list)
    for r in _closed(calls):
        by[key_of(r[2])].append(r)
    res = []
    for k, rows in by.items():
        st = _stats(rows)
        flt, why = best_filter(rows)
        last = max((r[2].get("date") for r in rows), default=None)
        res.append(dict(key=k, label=label(k), trial=k in SG.TRIAL, last=last, **st, where=where(rows), filter=flt, filter_why=why,
                        verdict="PROFIT" if st["net"] > 0 and (st["pf"] or 9) >= 1.2 else "LOSS" if st["net"] < 0 else "FLAT"))
    res.sort(key=lambda r: -r["net"])
    return res


def cached(calls, now=None, ttl=1800):
    with _LK:
        if _C["res"] is not None and time.time() - _C["t"] < ttl:      # time-based only (runs under CALLS_LOCK in SG.check)
            return _C["res"]
    res = analyze(calls, now)
    with _LK:
        _C.update(t=time.time(), n=len(calls), res=res)
    return res


def gate(key, c, calls):
    """Extra paper gate: skip a NEW call that matches the strategy's validated loss filter."""
    if not key:
        return None
    try:
        R = cached(calls)
    except Exception:
        return None
    row = next((r for r in R if r["key"] == key), None)
    F = (row or {}).get("filter")
    if not F or not F.get("validated") or row["verdict"] == "PROFIT":
        return None
    if str(features(c).get(F["feature"])) == F["value"]:
        return f"🩺 Doctor filter: {F['feature']} = {F['value']} (இந்த மாதிரி calls கடந்த காலத்தில் நஷ்டம்)"
    return None


def persist_reasons(path=None):
    """Keep each day's scan / rejection reasons per strategy (the v259 telemetry resets on restart)."""
    f = Path(path) if path else LOG
    try:
        J = json.loads(f.read_text())
    except Exception:
        J = {}
    with SG._LOCK:
        for k, row in SG._events.items():
            d = row.get("day")
            if not d:
                continue
            day = J.setdefault(d, {})
            old = day.get(k) or {}
            rs = Counter(old.get("reasons") or {})
            for m, n in (row.get("reasons") or {}).items():
                rs[m] = max(rs[m], n)
            day[k] = dict(scans=max(old.get("scans", 0), row.get("scans", 0)), attempts=max(old.get("attempts", 0), row.get("attempts", 0)),
                          reasons=dict(rs.most_common(8)), last_scan=row.get("scan"), last_decision=row.get("decision"))
    keep = dict(sorted(J.items())[-14:])
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(keep, ensure_ascii=False))
    except Exception:
        pass
    return keep


def why_no_calls(calls, keys=("gu", "advance", "vwap"), days=7, path=None):
    """For the profitable strategies: last call date + top blocking reasons over the last N days."""
    f = Path(path) if path else LOG
    try:
        J = json.loads(f.read_text())
    except Exception:
        J = {}
    out = []
    last = {}
    for c in calls:
        k = key_of(c)
        if k in keys and not c.get("shadow"):
            last[k] = max(last.get(k, ""), str(c.get("date")))
    for k in keys:
        rs, scans, att = Counter(), 0, 0
        for d in sorted(J)[-days:]:
            r = (J[d] or {}).get(k) or {}
            scans += r.get("scans", 0)
            att += r.get("attempts", 0)
            rs.update(r.get("reasons") or {})
        out.append(dict(key=k, label=label(k), last_call=last.get(k), scans=scans, attempts=att, top=rs.most_common(5)))
    return out
