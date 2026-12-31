"""v256 📡 SECTOR RADAR — the user's demo design, on live data.

Live inputs (no extra Angel candle calls during market hours):
  • every F&O stock's live quote from the rotating index-ticker batch (krt.pulse.LIVE): LTP, % change, day high/low, VWAP (avgPrice)
  • volume ratio vs normal for this time of day (full-scan book), 52-week high/low (full-scan cache)
  • previous day / week / month high-low from the cached daily history (data/cache/h5y, read once a day)
  • first 5 / 15 / 30-minute high-low = the day high/low captured from the first quote seen after 09:20 / 09:30 / 09:45 (≈)
  • option premiums (ATM ± 3 strikes) for a few symbols only, one batched quote call, cached 20 s

Every call moves stage by stage: 🟡 FORMING → 🟠 ALMOST READY → 🟢 CONFIRMED → 🔵 TARGET HIT / 🔴 SL HIT (paper, underlying levels;
option premium mapped with delta ≈ 0.5 — an estimate). Checks are rules, not a win probability.
"""
import json
import math
import statistics
import threading
import time
from collections import deque
from pathlib import Path

MCX = {"GOLD", "GOLDM", "SILVER", "SILVERM", "CRUDEOIL", "NATURALGAS", "COPPER", "ZINC", "ALUMINIUM", "LEAD", "NICKEL"}
IDX = {"NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY", "SENSEX", "BANKEX"}
# ≈ index weights (approximate, for the contribution box only — label says so)
W_NIFTY = {"HDFCBANK": 13.0, "ICICIBANK": 9.0, "RELIANCE": 8.5, "INFY": 5.0, "BHARTIARTL": 4.5, "LT": 4.0, "ITC": 3.5, "TCS": 3.0,
           "SBIN": 3.0, "AXISBANK": 3.0, "KOTAKBANK": 2.8, "M&M": 2.5, "HINDUNILVR": 2.0, "BAJFINANCE": 2.0, "SUNPHARMA": 1.7}
W_BANK = {"HDFCBANK": 28.0, "ICICIBANK": 25.0, "SBIN": 9.0, "KOTAKBANK": 8.0, "AXISBANK": 8.0, "INDUSINDBK": 3.5, "BANKBARODA": 3.0,
          "FEDERALBNK": 3.0, "AUBANK": 2.5, "IDFCFIRSTB": 2.5, "PNB": 2.5, "CANBK": 2.5}
CFG = dict(vol_x=1.5, retest_pct=0.25, near_pct=0.6, t_r=(1, 2, 3), sleeper_gap=0.6, compress_pct=4.0)


def _hm(now):
    t = time.gmtime(now + 19800)
    return t.tm_hour * 60 + t.tm_min, time.strftime("%Y-%m-%d", t), t.tm_wday


def _f(x):
    try:
        x = float(x)
        return x if math.isfinite(x) and x > 0 else None
    except Exception:
        return None


class Radar:
    def __init__(self):
        self.lock = threading.Lock()
        self.day = None
        self._reset(None)
        self.levels, self.lv_day, self.lv_busy = {}, None, False

    def _reset(self, day):
        self.day = day
        self.orng = {5: {}, 15: {}, 30: {}}         # minutes → {sym: (high, low)}
        self.sec_hist = {}                           # sector → deque[(t, avg %)]
        self.breaks = {}                             # (sym, key) → dict(t, dir, level, retest_t)
        self.calls = {}                              # (sym, side) → staged call
        self.events = deque(maxlen=80)
        self.prem = {}                               # token → dict(first=(t, ltp, oi), hist=deque[(t, ltp)])
        self.cross = []                              # domino: (t, sym, sector, key)
        self._pk = None                              # v265 strike picks cache (t, out)

    # ------------------------------------------------------------------ daily levels (cache only, once a day, background)
    def load_levels(self, loader, syms, day):
        if self.lv_day == day or self.lv_busy:
            return
        self.lv_busy = True

        def run():
            out = {}
            try:
                for s in syms:
                    try:
                        lv = loader(s)
                        if lv:
                            out[s] = lv
                    except Exception:
                        pass
            finally:
                self.levels, self.lv_day, self.lv_busy = out, day, False
        threading.Thread(target=run, name="radar-levels", daemon=True).start()

    # ------------------------------------------------------------------ per poll
    def update(self, rows, now, sec_of):
        hm, day, wd = _hm(now)
        with self.lock:
            if day != self.day:
                self._reset(day)
            if wd >= 5 or not 555 <= hm < 930:
                return
            for mins, start in ((5, 560), (15, 570), (30, 585)):      # 09:20 / 09:30 / 09:45 first quote after the window
                if start <= hm < start + 5:
                    O = self.orng[mins]
                    for s, r in rows.items():
                        if s not in O and _f(r.get("high")) and _f(r.get("low")):
                            O[s] = (r["high"], r["low"])
            mk = int(now // 60)
            by = {}
            for s, r in rows.items():
                sc = sec_of.get(s)
                if sc and r.get("pct") is not None:
                    by.setdefault(sc, []).append(float(r["pct"]))
            for sc, v in by.items():
                h = self.sec_hist.setdefault(sc, deque(maxlen=400))
                if not h or h[-1][0] != mk:
                    h.append((mk, round(statistics.mean(v), 3)))
            # level breaks + retests
            for s, r in rows.items():
                px = _f(r.get("ltp"))
                if not px:
                    continue
                for k, lvl, dirn in self._lv_list(s, r):
                    key = (s, k)
                    b = self.breaks.get(key)
                    beyond = (px - lvl) * (1 if dirn == "UP" else -1)
                    if b is None and beyond > 0:
                        self.breaks[key] = dict(t=now, dir=dirn, level=lvl, sym=s, key=k, px=px, retest_t=None, failed=False)
                        self.events.appendleft(dict(t=now, kind="BREAK", sym=s, key=k, dir=dirn, level=lvl, px=px))
                        self.cross.append((now, s, sec_of.get(s), k))
                    elif b is not None and not b["retest_t"] and not b["failed"] and now - b["t"] >= 120:
                        near = abs(px - lvl) / lvl * 100 <= CFG["retest_pct"]
                        if beyond < -lvl * CFG["retest_pct"] / 100:
                            b["failed"] = True
                        elif near and beyond >= 0:
                            b["retest_t"] = now
                            self.events.appendleft(dict(t=now, kind="RETEST", sym=s, key=k, dir=dirn, level=lvl, px=px))

    def _lv_list(self, s, r):
        L = self.levels.get(s) or {}
        out = []
        for k, d in (("PDH", "UP"), ("PDL", "DN"), ("PWH", "UP"), ("PWL", "DN"), ("PMH", "UP"), ("PML", "DN"), ("H52", "UP"), ("L52", "DN")):
            if _f(L.get(k)):
                out.append((k, L[k], d))
        for mins in (5, 15, 30):
            o = self.orng[mins].get(s)
            if o:
                out += [(f"OR{mins}H", o[0], "UP"), (f"OR{mins}L", o[1], "DN")]
        return out

    # ------------------------------------------------------------------ the page
    def build(self, rows, now, sec_of, nifty=None, bank=None, hl52=None, strike_fn=None, quotes_fn=None, exclude_top=False):
        hm, day, wd = _hm(now)
        with self.lock:
            live = wd < 5 and 555 <= hm < 930
            sec = self._sectors(rows, sec_of, exclude_top)
            setups = self._setups(rows, sec, sec_of, nifty, now)
            self._stage(setups, rows, now)
            calls = sorted(self.calls.values(), key=lambda c: ({"CONFIRMED": 0, "ALMOST READY": 1, "FORMING": 2, "TARGET HIT": 3, "SL HIT": 4}[c["stage"]], -c["n_ok"]))
            best = [c for c in calls if c["stage"] == "CONFIRMED"][:4]
            for c in best + [c for c in calls if c["stage"] == "ALMOST READY"][:4]:
                self._option(c, strike_fn, quotes_fn, now)
            for x in setups[:14]:                        # strike for the scanner table (cached lookup, no quote call)
                if strike_fn and "strike" not in x:
                    try:
                        o = strike_fn(x["sym"], x["side"], x["ltp"])
                        x["strike"] = o.get("strike") if o else None
                    except Exception:
                        x["strike"] = None
            top = sec[0] if sec else None
            heat = self._strike_heat([c["sym"] for c in best][:2] or ([top["leader"]["sym"]] if top and top.get("leader") else []), rows, strike_fn, quotes_fn, now)
            alerts = self._alerts()
            try:
                picks = self._picks(rows, sec, strike_fn, quotes_fn, now)
            except Exception as e:
                picks = {"err": f"{type(e).__name__}: {str(e)[:80]}", "rows": []}
            if heat and not heat.get("battle"):
                ce, pe = (next((g for g in heat["grid"] if g["strike"] == heat["atm"]), {}) or {}).get("CE") or {}, \
                         (next((g for g in heat["grid"] if g["strike"] == heat["atm"]), {}) or {}).get("PE") or {}
                if ce.get("pday") is not None or pe.get("pday") is not None:            # v265: no 5-min history yet → change since first seen
                    a_, b_ = ce.get("pday") or 0, pe.get("pday") or 0
                    heat["battle"] = dict(ce=a_, pe=b_, win="CE" if a_ > b_ + 1 else "PE" if b_ > a_ + 1 else "EVEN", basis="since first seen")
            out = dict(ok=True, t=now, live=live, day=day, sectors=sec, setups=setups[:40], best=best, picks=picks,
                       almost=[c for c in calls if c["stage"] == "ALMOST READY"][:10], forming=[c for c in calls if c["stage"] == "FORMING"][:10],
                       done=[c for c in calls if c["stage"] in ("TARGET HIT", "SL HIT")][:20], alerts=alerts,
                       retest=[dict(b) for b in self.breaks.values() if b["retest_t"] and not b["failed"]][-12:],
                       sleepers=self._sleepers(rows, sec, sec_of), distance=self._distance(rows, sec, sec_of), domino=self._domino(sec),
                       strength=self._strength(rows), money=self._money(rows), contrib=self._contrib(rows), reversal=self._reversal(sec, rows),
                       heat=heat, battle=heat.get("battle") if heat else None, n=len(rows), lv_loaded=len(self.levels),
                       orng={m: len(v) for m, v in self.orng.items()},
                       note="Rules only — checks agree, not a win %. Premiums for targets ≈ delta 0.5 estimate. Paper only.")
            return out

    def _sectors(self, rows, sec_of, exclude_top):
        by = {}
        for s, r in rows.items():
            sc = sec_of.get(s)
            if sc and r.get("pct") is not None:
                by.setdefault(sc, []).append((s, float(r["pct"]), r))
        out = []
        for sc, v in by.items():
            if len(v) < 2:
                continue
            v.sort(key=lambda x: -x[1])
            avg = statistics.mean(x[1] for x in v)
            big = max(v, key=lambda x: abs(x[1]))
            rest = [x[1] for x in v if x[0] != big[0]]
            ex = statistics.mean(rest) if rest else avg
            av = sum(1 for x in v if _f(x[2].get("vwap")) and _f(x[2].get("ltp")) and x[2]["ltp"] >= x[2]["vwap"])
            up = sum(1 for x in v if x[1] > 0)
            spark = [p for _, p in list(self.sec_hist.get(sc, []))[-60:]]
            m10 = (spark[-1] - spark[-11]) if len(spark) >= 11 else None
            shown = ex if exclude_top else avg
            out.append(dict(sector=sc, pct=round(shown, 2), pct_all=round(avg, 2), pct_ex=round(ex, 2), n=len(v), up=up, vwap_up=av,
                            leader=dict(sym=v[0][0], pct=round(v[0][1], 2)), laggard=dict(sym=v[-1][0], pct=round(v[-1][1], 2)),
                            biggest=dict(sym=big[0], pct=round(big[1], 2)), spark=spark[-40:], m10=None if m10 is None else round(m10, 2),
                            broad=up >= .7 * len(v) or up <= .3 * len(v), warn=abs(avg - ex) >= .3,
                            members=[dict(sym=x[0], pct=round(x[1], 2)) for x in v]))
        out.sort(key=lambda x: -x["pct"])
        return out

    def _checks(self, s, r, side, sec_row, nifty):
        d = 1 if side == "CE" else -1
        px, vw = _f(r.get("ltp")), _f(r.get("vwap"))
        L = self.levels.get(s) or {}
        o5 = self.orng[5].get(s)
        wk = L.get("PWH" if d > 0 else "PWL")
        C = [("Weekly", bool(wk and px and (px - wk) * d > 0), ("PWH " if d > 0 else "PWL ") + (f"{wk:g}" if wk else "–")),
             ("First 5m", bool(o5 and px and (px - (o5[0] if d > 0 else o5[1])) * d > 0), ("5m high " if d > 0 else "5m low ") + (f"{(o5[0] if d > 0 else o5[1]):g}" if o5 else "–")),
             ("VWAP", bool(vw and px and (px - vw) * d > 0), f"VWAP {vw:g}" if vw else "VWAP –"),
             ("Volume", (r.get("vr") or 0) >= CFG["vol_x"], f"volume {r.get('vr') or '–'}×"),
             ("Sector", bool(sec_row and sec_row["pct"] * d > 0), (sec_row["sector"] + f" {sec_row['pct']:+.2f}%") if sec_row else "sector –"),
             ("Market", nifty is not None and nifty * d > -0.05, f"NIFTY {nifty:+.2f}%" if nifty is not None else "NIFTY –")]
        return C

    def _setups(self, rows, sec, sec_of, nifty, now):
        S = {x["sector"]: x for x in sec}
        out = []
        for s, r in rows.items():
            if s in IDX or s in MCX or r.get("pct") is None or not _f(r.get("ltp")):
                continue
            side = "CE" if float(r["pct"]) >= 0 else "PE"
            C = self._checks(s, r, side, S.get(sec_of.get(s)), nifty)
            ok = sum(1 for c in C if c[1])
            out.append(dict(sym=s, side=side, ltp=r["ltp"], pct=round(float(r["pct"]), 2), sector=sec_of.get(s), checks=[dict(k=k, ok=o, ta=t) for k, o, t in C],
                            n_ok=ok, n=len(C), pending=[k for k, o, t in C if not o],
                            status="ALL PASS" if ok == len(C) else "ALMOST" if ok == len(C) - 1 else "WAIT"))
        out.sort(key=lambda x: (-x["n_ok"], -abs(x["pct"])))
        return out

    def _stage(self, setups, rows, now):
        for x in setups:
            key = (x["sym"], x["side"])
            c = self.calls.get(key)
            stage = "CONFIRMED" if x["n_ok"] == x["n"] else "ALMOST READY" if x["n_ok"] == x["n"] - 1 else "FORMING" if x["n_ok"] >= x["n"] - 2 else None
            if c and c["stage"] in ("TARGET HIT", "SL HIT"):
                continue
            if c and c["stage"] == "CONFIRMED":
                px = rows.get(x["sym"], {}).get("ltp")
                d = 1 if x["side"] == "CE" else -1
                if px:
                    c["ltp"] = px
                    if (px - c["sl"]) * d <= 0:
                        c.update(stage="SL HIT", ended=now, result="SL")
                        self.events.appendleft(dict(t=now, kind="SL HIT", sym=x["sym"], side=x["side"], px=px))
                        continue
                    hit = sum(1 for t in c["targets"] if (px - t) * d >= 0)
                    if hit > c.get("hit", 0):
                        c["hit"] = hit
                        if hit >= 1:
                            c["sl"] = c["entry"]                         # T1 → SL to cost (trail)
                        if hit == 3:
                            c.update(stage="TARGET HIT", ended=now, result="T3")
                            self.events.appendleft(dict(t=now, kind="TARGET HIT", sym=x["sym"], side=x["side"], px=px))
                            continue
                c.update(checks=x["checks"], n_ok=x["n_ok"], pending=x["pending"])
                continue
            if stage is None:
                if c and c["stage"] != "CONFIRMED":
                    self.calls.pop(key, None)
                continue
            if c is None:
                c = dict(sym=x["sym"], side=x["side"], sector=x["sector"], since=now, stage=stage, hist=[(now, stage)])
                self.calls[key] = c
                if stage == "CONFIRMED":
                    self._arm(c, x, now)
                    self.events.appendleft(dict(t=now, kind="CONFIRMED", sym=x["sym"], side=x["side"], px=x["ltp"]))
            if c["stage"] != stage:
                c["hist"].append((now, stage))
                if stage == "CONFIRMED":
                    self._arm(c, x, now)
                    self.events.appendleft(dict(t=now, kind="CONFIRMED", sym=x["sym"], side=x["side"], px=x["ltp"]))
                c["stage"] = stage
            c.update(checks=x["checks"], n_ok=x["n_ok"], n=x["n"], pending=x["pending"], ltp=x["ltp"], pct=x["pct"])

    def _arm(self, c, x, now):
        d = 1 if x["side"] == "CE" else -1
        px = x["ltp"]
        L = self.levels.get(x["sym"]) or {}
        o5 = self.orng[5].get(x["sym"])
        cand = [v for v in ((L.get("PWH") if d > 0 else L.get("PWL")), ((o5[0] if d > 0 else o5[1]) if o5 else None)) if _f(v) and (px - v) * d > 0]
        lvl = max(cand) if d > 0 and cand else min(cand) if cand else px * (1 - d * .004)
        R = min(max(abs(px - lvl), px * .0025), px * .01)          # SL: just beyond the broken level, never more than 1 %
        c.update(entry=round(px, 2), level=round(lvl, 2), sl=round(px - d * R, 2), R=round(R, 2), confirmed=now,
                 targets=[round(px + d * k * R, 2) for k in CFG["t_r"]], hit=0)

    def _option(self, c, strike_fn, quotes_fn, now):
        if not strike_fn or c.get("opt_t") and now - c["opt_t"] < 30:
            return
        try:
            o = strike_fn(c["sym"], c["side"], c.get("entry") or c.get("ltp"))
        except Exception:
            o = None
        if not o:
            return
        q = {}
        try:
            q = (quotes_fn([(o.get("exch") or "NFO", o["token"])]) or {}).get(str(o["token"])) or {} if quotes_fn else {}
        except Exception:
            q = {}
        prem = _f(q.get("ask")) or _f(q.get("ltp"))
        o = dict(o, premium=prem, opt_t=now)
        if c.get("R") and prem:
            dl = .5
            o["p_sl"] = round(max(.05, prem - dl * c["R"]), 2)
            o["p_t"] = [round(prem + dl * k * c["R"], 2) for k in CFG["t_r"]]
        if prem and c.get("stage") == "CONFIRMED" and not c.get("p_entry"):
            c["p_entry"] = prem
        c["opt"], c["opt_t"] = o, now

    def _strike_heat(self, syms, rows, strike_fn, quotes_fn, now):
        if not syms or not strike_fn or not quotes_fn:
            return None
        s = syms[0]
        px = _f((rows.get(s) or {}).get("ltp"))
        if not px:
            return None
        try:
            from krt.instruments import contracts, load
            inst = load(Path(__file__).resolve().parents[1] / "data" / "cache")
            _, rs = contracts(inst, s, 1)
        except Exception:
            return None
        if not rs:
            return None
        exp = min(r[2] for r in rs)
        rs = [r for r in rs if r[2] == exp]
        ks = sorted({float(r[3]) for r in rs}, key=lambda k: abs(k - px))[:7]
        ks.sort()
        want = [r for r in rs if float(r[3]) in ks]
        try:
            Q = quotes_fn([((r[6] if len(r) > 6 else "NFO"), str(r[0])) for r in want]) or {}
        except Exception:
            Q = {}
        grid = {}
        for r in want:
            q = Q.get(str(r[0])) or {}
            ltp = _f(q.get("ltp"))
            if not ltp:
                continue
            P = self.prem.setdefault(str(r[0]), dict(first=(now, ltp, q.get("oi")), hist=deque(maxlen=120)))
            if not P["hist"] or now - P["hist"][-1][0] >= 15:
                P["hist"].append((now, ltp))
            old = [p for t, p in P["hist"] if now - t >= 300]
            p5 = (ltp / old[-1] - 1) * 100 if old else None
            pf = (ltp / P["first"][1] - 1) * 100
            oi0 = P["first"][2]
            win = [p for t, p in P["hist"] if now - t <= 900]
            comp = (max(win) / min(win) - 1) * 100 if len(win) >= 8 and min(win) else None
            grid.setdefault(float(r[3]), {})[r[4]] = dict(ltp=ltp, p5=None if p5 is None else round(p5, 1), pday=round(pf, 1), vol=q.get("vol"),
                                                          oi=q.get("oi"), doi=(q.get("oi") - oi0) if q.get("oi") is not None and oi0 is not None else None,
                                                          comp=None if comp is None else round(comp, 1))
        if not grid:
            return None
        atm = min(grid, key=lambda k: abs(k - px))
        ce, pe = grid.get(atm, {}).get("CE") or {}, grid.get(atm, {}).get("PE") or {}
        battle = None
        if ce.get("p5") is not None or pe.get("p5") is not None:
            a, b = ce.get("p5") or 0, pe.get("p5") or 0
            battle = dict(ce=a, pe=b, win="CE" if a > b + 1 else "PE" if b > a + 1 else "EVEN")
        rw = rows.get(s) or {}
        div = None
        sp5 = None
        H = self.prem.setdefault("SPOT|" + s, dict(first=(now, px, None), hist=deque(maxlen=120)))
        if not H["hist"] or now - H["hist"][-1][0] >= 15:
            H["hist"].append((now, px))
        so = [p for t, p in H["hist"] if now - t >= 300]
        if so:
            sp5 = (px / so[-1] - 1) * 100
            if sp5 >= .4 and ce.get("p5") is not None and ce["p5"] < 1:
                div = f"{s} +{sp5:.2f}% (5 min) ஆனால் ATM CE {ce['p5']:+.1f}% மட்டும் — premium follow பண்ணலை (IV இறங்குது?)"
            elif sp5 <= -.4 and pe.get("p5") is not None and pe["p5"] < 1:
                div = f"{s} {sp5:.2f}% (5 min) ஆனால் ATM PE {pe['p5']:+.1f}% மட்டும் — premium follow பண்ணலை"
        comp = [dict(strike=k, side=sd, rng=v["comp"]) for k, sides in grid.items() for sd, v in sides.items() if v.get("comp") is not None and v["comp"] <= CFG["compress_pct"]]
        return dict(sym=s, spot=px, expiry=exp, atm=atm, grid=[dict(strike=k, CE=grid[k].get("CE"), PE=grid[k].get("PE")) for k in sorted(grid)],
                    battle=battle, divergence=div, spot5=None if sp5 is None else round(sp5, 2), compression=comp)

    def _picks(self, rows, sec, strike_fn, quotes_fn, now):
        """v265 🎯 Strike picks: strongest sector's top stocks above VWAP → CE, weakest sector's bottom stocks below VWAP → PE,
        every breakout whose retest HELD (still beyond the level) → same side. ATM strike + live premium + premium SL / T1–T3 (≈ delta 0.5)
        + CE vs PE premium speed of the same strike. One batched quote call, cached 20 s. Rules, not a win %."""
        if self._pk and now - self._pk[0] < 20:
            return self._pk[1]
        cand, seen = [], set()

        def add(sym, side, why, lvl, kind):
            r = rows.get(sym) or {}
            px = _f(r.get("ltp"))
            if not px or (sym, side) in seen or sym in IDX or sym in MCX:
                return
            seen.add((sym, side))
            d = 1 if side == "CE" else -1
            lv = lvl if _f(lvl) and (px - lvl) * d > 0 else px * (1 - d * .004)
            R = min(max(abs(px - lv), px * .0025), px * .01)
            cand.append(dict(sym=sym, side=side, kind=kind, why=why, ltp=px, pct=round(float(r.get("pct") or 0), 2), level=round(lv, 2),
                             sl=round(px - d * R, 2), R=round(R, 2), targets=[round(px + d * k * R, 2) for k in CFG["t_r"]],
                             vr=r.get("vr"), above_vwap=bool(_f(r.get("vwap")) and px >= r["vwap"])))
        up = [x for x in sec if x["pct"] >= .3]
        dn = [x for x in sec if x["pct"] <= -.3]
        if up:
            S = up[0]
            for m in sorted(S["members"], key=lambda m: -m["pct"]):
                r = rows.get(m["sym"]) or {}
                if m["pct"] > 0 and _f(r.get("vwap")) and _f(r.get("ltp")) and r["ltp"] >= r["vwap"] and len([c for c in cand if c["kind"] == "SECTOR" and c["side"] == "CE"]) < 3:
                    add(m["sym"], "CE", f"{S['sector']} {S['pct']:+.2f}% — sector ஏறுது · {m['sym']} {m['pct']:+.2f}% · VWAP மேல்", r.get("vwap"), "SECTOR")
        if dn:
            S = dn[-1]
            for m in sorted(S["members"], key=lambda m: m["pct"]):
                r = rows.get(m["sym"]) or {}
                if m["pct"] < 0 and _f(r.get("vwap")) and _f(r.get("ltp")) and r["ltp"] <= r["vwap"] and len([c for c in cand if c["kind"] == "SECTOR" and c["side"] == "PE"]) < 3:
                    add(m["sym"], "PE", f"{S['sector']} {S['pct']:+.2f}% — sector இறங்குது · {m['sym']} {m['pct']:+.2f}% · VWAP கீழ்", r.get("vwap"), "SECTOR")
        rt = sorted([b for b in self.breaks.values() if b["retest_t"] and not b["failed"]], key=lambda b: -b["retest_t"])
        for b in rt[:12]:
            px = _f((rows.get(b["sym"]) or {}).get("ltp"))
            d = 1 if b["dir"] == "UP" else -1
            if px and (px - b["level"]) * d > 0 and len([c for c in cand if c["kind"] == "RETEST"]) < 6:
                add(b["sym"], "CE" if d > 0 else "PE", f"{b['key']} {b['level']:g} {'மேலே' if d > 0 else 'கீழே'} உடைந்து retest hold — இன்னும் அதே பக்கம்",
                    b["level"], "RETEST")
        if not strike_fn:
            out = {"rows": cand, "t": now}
            self._pk = (now, out)
            return out
        toks = []
        for c in cand:
            try:
                o = strike_fn(c["sym"], c["side"], c["ltp"])
                oo = strike_fn(c["sym"], "PE" if c["side"] == "CE" else "CE", c["ltp"])
            except Exception:
                o = oo = None
            c["opt"], c["_opp"] = o, oo
            for x in (o, oo):
                if x and x.get("token"):
                    toks.append((x.get("exch") or "NFO", str(x["token"])))
        Q = {}
        if quotes_fn and toks:
            try:
                Q = quotes_fn(toks) or {}
            except Exception:
                Q = {}

        def speed(tok, ltp):
            P = self.prem.setdefault(tok, dict(first=(now, ltp, None), hist=deque(maxlen=120)))
            if not P["hist"] or now - P["hist"][-1][0] >= 15:
                P["hist"].append((now, ltp))
            old = [p for t, p in P["hist"] if now - t >= 300]
            return round((ltp / old[-1] - 1) * 100, 1) if old else round((ltp / P["first"][1] - 1) * 100, 1), bool(old)
        for c in cand:
            o, oo = c.get("opt"), c.pop("_opp", None)
            q = Q.get(str((o or {}).get("token"))) or {}
            prem = _f(q.get("ask")) or _f(q.get("ltp"))
            if o and prem:
                lot = _f(o.get("lot"))
                c["opt"] = dict(o, premium=prem, p_sl=round(max(.05, prem - .5 * c["R"]), 2), p_t=[round(prem + .5 * k * c["R"], 2) for k in CFG["t_r"]],
                                cost=round(prem * lot) if lot else None, risk=round(.5 * c["R"] * lot) if lot else None)
                sp, five = speed(str(o["token"]), _f(q.get("ltp")) or prem)
                q2 = Q.get(str((oo or {}).get("token"))) or {}
                l2 = _f(q2.get("ltp"))
                sp2 = speed(str(oo["token"]), l2)[0] if oo and l2 else None
                c["battle"] = dict(mine=sp, other=sp2, basis="5 min" if five else "first seen",
                                   win=(c["side"] if sp2 is None or sp > sp2 + 1 else ("PE" if c["side"] == "CE" else "CE") if sp2 > sp + 1 else "EVEN"))
            elif o:
                c["opt"] = dict(o, premium=None)
        try:                                             # v266 user budget: 1 lot ≤ ₹18k (else ≤ ₹20k) → try 1–2 strikes OTM (one extra batched quote)
            from krt.fullscan import BUDGET as BG
            over = [c for c in cand if (c.get("opt") or {}).get("cost") and c["opt"]["cost"] > BG[0]]
            alt = []
            for c in over:
                d = 1 if c["side"] == "CE" else -1
                for k in (1, 2, 3):
                    o2 = strike_fn(c["sym"], c["side"], c["ltp"] * (1 + d * .012 * k))
                    if o2 and o2.get("token") and o2.get("strike") != c["opt"].get("strike"):
                        alt.append((c, o2))
            Q2 = quotes_fn([(o2.get("exch") or "NFO", str(o2["token"])) for _, o2 in alt]) or {} if alt and quotes_fn else {}
            for c in over:
                best = None
                for cc, o2 in alt:
                    if cc is not c:
                        continue
                    q2 = Q2.get(str(o2["token"])) or {}
                    p2 = _f(q2.get("ask")) or _f(q2.get("ltp"))
                    lot = _f(o2.get("lot"))
                    if p2 and lot and p2 * lot <= BG[1] and (best is None or abs(o2["strike"] - c["ltp"]) < abs(best[0]["strike"] - c["ltp"])
                                                             or (best[1] * lot > BG[0] and p2 * lot <= BG[0])):
                        best = (o2, p2)
                if best:
                    o2, p2 = best
                    lot = _f(o2.get("lot"))
                    old = c["opt"]["cost"]
                    c["opt"] = dict(o2, premium=p2, p_sl=round(max(.05, p2 - .35 * c["R"]), 2), p_t=[round(p2 + .35 * k * c["R"], 2) for k in CFG["t_r"]],
                                    cost=round(p2 * lot), risk=round(.35 * c["R"] * lot),
                                    budget_note=f"ATM 1 lot ₹{old:,} → OTM {o2['strike']:g} ₹{round(p2 * lot):,} (budget-க்குள் · OTM delta ≈ 0.35)")
                else:
                    c["opt"]["budget_note"] = f"⚠ 1 lot ₹{c['opt']['cost']:,} — ₹{BG[1]:,}-க்குள் strike கிடைக்கல"
        except Exception:
            pass
        cand.sort(key=lambda c: ({"RETEST": 0, "SECTOR": 1}[c["kind"]], -abs(c["pct"])))
        out = {"rows": cand, "t": now, "n_quotes": len(toks)}
        self._pk = (now, out)
        return out

    def _sleepers(self, rows, sec, sec_of):
        out = []
        for x in sec[:2] + sec[-2:]:
            d = 1 if x["pct"] >= 0 else -1
            for m in x["members"]:
                gap = m["pct"] - x["pct"]
                r = rows.get(m["sym"]) or {}
                if gap * d <= -CFG["sleeper_gap"] and _f(r.get("vwap")) and (r["ltp"] - r["vwap"]) * d >= 0:
                    out.append(dict(sym=m["sym"], sector=x["sector"], pct=m["pct"], gap=round(gap, 2), side="CE" if d > 0 else "PE"))
        out.sort(key=lambda z: -abs(z["gap"]))
        return out[:8]

    def _distance(self, rows, sec, sec_of):
        out = []
        if not sec:
            return out
        for x in (sec[0], sec[-1]):
            d = 1 if x["pct"] >= 0 else -1
            for m in x["members"]:
                r = rows.get(m["sym"]) or {}
                px = _f(r.get("ltp"))
                if not px:
                    continue
                L = self.levels.get(m["sym"]) or {}
                o5 = self.orng[5].get(m["sym"])
                lv = [v for v in (L.get("PDH" if d > 0 else "PDL"), L.get("PWH" if d > 0 else "PWL"), (o5[0] if d > 0 else o5[1]) if o5 else None,
                                  r.get("high") if d > 0 else r.get("low")) if _f(v) and (v - px) * d > 0]
                if lv:
                    nx = min(lv) if d > 0 else max(lv)
                    out.append(dict(sym=m["sym"], sector=x["sector"], level=nx, dist=round(abs(nx - px) / px * 100, 2), side="CE" if d > 0 else "PE"))
        out.sort(key=lambda z: z["dist"])
        return out[:8]

    def _domino(self, sec):
        if not sec:
            return []
        out = []
        for x in (sec[0], sec[-1]):
            seq = sorted([(t, s) for t, s, sc, k in self.cross if sc == x["sector"]], key=lambda z: z[0])
            seen, chain = set(), []
            for t, s in seq:
                if s not in seen:
                    seen.add(s)
                    chain.append(dict(sym=s, t=t))
            waiting = [m["sym"] for m in x["members"] if m["sym"] not in seen][:2]
            out.append(dict(sector=x["sector"], chain=chain[:5], waiting=waiting))
        return out

    def _strength(self, rows):
        v = [r for r in rows.values() if r.get("pct") is not None]
        if not v:
            return None
        up = sum(1 for r in v if float(r["pct"]) > .1)
        dn = sum(1 for r in v if float(r["pct"]) < -.1)
        av = sum(1 for r in v if _f(r.get("vwap")) and _f(r.get("ltp")) and r["ltp"] >= r["vwap"])
        n = len(v)
        bull = round(100 * up / n)
        bear = round(100 * dn / n)
        side = 100 - bull - bear
        mood = "BULLISH" if bull >= 60 else "BEARISH" if bear >= 60 else "SIDEWAYS"
        return dict(bull=bull, bear=bear, side=side, above_vwap=round(100 * av / n), n=n, mood=mood)

    def _money(self, rows):
        out = []
        for s, r in rows.items():
            vr, px = r.get("vr"), _f(r.get("ltp"))
            if vr and px and vr >= 2:
                out.append(dict(sym=s, vr=vr, pct=round(float(r.get("pct") or 0), 2)))
        out.sort(key=lambda z: -z["vr"])
        return out[:14]

    def _contrib(self, rows):
        out = {}
        for idx, W in (("NIFTY", W_NIFTY), ("BANKNIFTY", W_BANK)):
            L = [dict(sym=s, w=w, pct=round(float(rows[s]["pct"]), 2), pts=round(w * float(rows[s]["pct"]) / 100, 3))
                 for s, w in W.items() if s in rows and rows[s].get("pct") is not None]
            L.sort(key=lambda z: -abs(z["pts"]))
            out[idx] = L[:8]
        return out

    def _reversal(self, sec, rows):
        out = []
        for x in sec:
            if x["m10"] is None:
                continue
            if x["pct"] >= .3 and x["m10"] <= -.25:
                out.append(dict(sector=x["sector"], ta=f"{x['sector']} இன்று {x['pct']:+.2f}% ஆனால் 10 நிமிஷத்தில் {x['m10']:+.2f}% — மேலே இருந்து திரும்புது (CE கவனம்)", side="PE"))
            elif x["pct"] <= -.3 and x["m10"] >= .25:
                out.append(dict(sector=x["sector"], ta=f"{x['sector']} இன்று {x['pct']:+.2f}% ஆனால் 10 நிமிஷத்தில் {x['m10']:+.2f}% — கீழே இருந்து திரும்புது (PE கவனம்)", side="CE"))
        return out[:6]

    def _alerts(self):
        G = {}
        for b in self.breaks.values():
            G.setdefault(b["key"], []).append(dict(t=b["t"], sym=b["sym"], dir=b["dir"], level=b["level"], retest=bool(b["retest_t"]), failed=b["failed"]))
        for k in G:
            G[k].sort(key=lambda z: -z["t"])
            G[k] = G[k][:8]
        return dict(groups=G, events=list(self.events)[:30])


RADAR = Radar()


def daily_levels(df, today=None):
    """PDH/PDL, previous week & month high/low (relative to TODAY), 52-week, 20-day average volume — closed daily candles."""
    if df is None or len(df) < 25:
        return None
    import pandas as pd
    d = df.copy()
    d.index = pd.to_datetime(d.index).tz_localize(None) if getattr(pd.to_datetime(d.index), "tz", None) else pd.to_datetime(d.index)
    td = pd.Timestamp(today) if today is not None else pd.Timestamp(time.strftime("%Y-%m-%d", time.gmtime(time.time() + 19800)))
    d = d[d.index.normalize() < td.normalize()]
    if len(d) < 25:
        return None
    last = d.iloc[-1]
    out = dict(PDH=float(last["high"]), PDL=float(last["low"]), adv=float(d["volume"].tail(20).mean()) if "volume" in d else None)
    wk = tuple(td.isocalendar()[:2])
    w = d[[tuple(i.isocalendar()[:2]) < wk for i in d.index]]
    if len(w):
        lw = tuple(w.index[-1].isocalendar()[:2])
        w = w[[tuple(i.isocalendar()[:2]) == lw for i in w.index]]
        out.update(PWH=float(w["high"].max()), PWL=float(w["low"].min()))
    m = d[[(i.year, i.month) < (td.year, td.month) for i in d.index]]
    if len(m):
        lm = (m.index[-1].year, m.index[-1].month)
        m = m[[(i.year, i.month) == lm for i in m.index]]
        out.update(PMH=float(m["high"].max()), PML=float(m["low"].min()))
    y = d.tail(250)
    out.update(H52=float(y["high"].max()), L52=float(y["low"].min()))
    return out
