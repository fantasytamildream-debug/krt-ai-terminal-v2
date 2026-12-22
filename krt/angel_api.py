"""Angel One session — login (நாளுக்கு ஒருமுறை), throttle, candles, quotes, OI buildup."""
import threading, time
import pandas as pd
from .data.angel_provider import angel_login
from .instruments import ist_today


LOGIN_LK = threading.Lock()      # முழு process-க்கும் ஒரே login


class Angel:
    def __init__(self):
        self.api, self.day, self._last = None, None, 0.0
        self._lk = threading.Lock()

    def ensure(self):
        """v88 fix: server restart-ல் 8–10 threads ஒரே நேரத்தில் login பண்ணி Angel "exceeding access rate" →
        deep scan முழுசா நின்னுச்சு. இப்போ: ஒரே thread மட்டும் login (மற்றவை காத்திருந்து அதே session) ·
        rate error-க்கு 5/10/20/40 sec backoff · தோல்வி = RuntimeError (scan crash ஆகாது, அந்த data மட்டும் skip)."""
        with self._lk:
            if self.api is not None and self.day == ist_today():
                return
        with LOGIN_LK:
            with self._lk:
                if self.api is not None and self.day == ist_today():
                    return
            err = None
            for i in range(4):
                wait = getattr(self, "_login_next", 0) - time.time()
                if wait > 0:
                    time.sleep(min(wait, 40))
                try:
                    api, _ = angel_login()
                    with self._lk:
                        self.api, self.day = api, ist_today()
                    self.logins = getattr(self, "logins", 0) + 1
                    return
                except Exception as e:
                    err = str(e)
                    self._login_next = time.time() + 5 * (2 ** i)
                    self.login_fails = getattr(self, "login_fails", 0) + 1
                    if not any(k in err.lower() for k in ("access rate", "rate limit", "too many", "parse the json")):
                        break
            raise RuntimeError(f"Angel login: {err}")

    def _wait(self, gap):
        with self._lk:
            d = time.time() - self._last
            if d < gap:
                time.sleep(gap - d)
            self._last = time.time()

    def priority(self):
        """with ag.priority(): ... — இந்த thread-ன் API calls முதலில் (மற்ற loops max 120 sec காத்திருக்கும்).
        👑 Goki / Elite 15-min scan deep scan-ஓட மோதி late ஆனதுக்கு fix."""
        ag = self

        class _P:
            def __enter__(self_):
                ag._prio = threading.get_ident()
                ag._prio_t = time.time()

            def __exit__(self_, *e):
                ag._prio = None
                return False
        return _P()

    _TL = threading.local()

    def interactive(self):
        """v162: with ag.interactive(): ... — a request the user is WAITING on (chart click, search). It never queues behind a
        background priority scan (Goki held everyone up to 120 s → '⏳ loading strike candles…' forever) and skips the
        per-minute candle queue wait (the call is still counted). Background loops are unaffected."""
        ag = self

        class _I:
            def __enter__(self_):
                ag._TL.on = True

            def __exit__(self_, *e):
                ag._TL.on = False
                return False
        return _I()

    def _is_interactive(self):
        return bool(getattr(self._TL, "on", False))

    def _yield(self):
        p = getattr(self, "_prio", None)
        if not p or p == threading.get_ident() or self._is_interactive():
            return
        end = time.time() + 120
        while getattr(self, "_prio", None) and time.time() < end and time.time() - getattr(self, "_prio_t", 0) < 180:
            time.sleep(0.2)

    CANDLE_PER_MIN = 100          # v88: 150 → 100 (Angel historical API limit-க்கு நல்ல இடைவெளி · எல்லா loops சேர்த்து)

    CANDLE_PER_HOUR = 4500        # v219: Angel getCandleData cap = 3/s · 180/min · 5000/HOUR — the hour cap was never guarded
    HOUR_RESERVE = 300            # last 300 of the hour are kept for requests the user is waiting on

    QUOTE_PER_MIN = 420           # v224: Angel market/v1/quote cap = 10/s · 500/min · 5000/hour (background keeps a margin)
    QUOTE_PER_HOUR = 4500

    def quote_used(self, sec):
        w = getattr(self, "_qwin", None) or []
        now = time.time()
        return sum(1 for x in list(w) if now - x <= sec)

    def _quote_slot(self):
        import collections
        with self._lk:
            q = self.__dict__.setdefault("_qwin", collections.deque())
            now = time.time()
            while q and now - q[0] > 3600:
                q.popleft()
            inter = self._is_interactive()
            m = sum(1 for x in q if now - x <= 60)
            wait = 0
            if not inter and m >= self.QUOTE_PER_MIN:
                wait = 5
            if not inter and len(q) >= self.QUOTE_PER_HOUR:
                wait = 30
        if wait:
            self.quote_waits = getattr(self, "quote_waits", 0) + 1
            time.sleep(wait)
        with self._lk:
            self._qwin.append(time.time())

    def hour_used(self):
        w = getattr(self, "_hwin", None) or []
        now = time.time()
        return sum(1 for x in list(w) if now - x <= 3600)

    def _candle_slot(self):
        """Sliding 60-sec window: நிமிடத்துக்கு CANDLE_PER_MIN-க்கு மேல் candle request போகாது (காத்திருக்கும்).
        v219: + sliding 1-hour window — background loops stop at CANDLE_PER_HOUR − reserve, so Angel never blocks the account."""
        import collections
        with self._lk:
            w = self.__dict__.setdefault("_cwin", collections.deque())
            h = self.__dict__.setdefault("_hwin", collections.deque())
            now = time.time()
            while w and now - w[0] > 60:
                w.popleft()
            while h and now - h[0] > 3600:
                h.popleft()
            inter = self._is_interactive()
            wait = (60 - (now - w[0]) + 0.05) if len(w) >= self.CANDLE_PER_MIN and not inter else 0
            cap = self.CANDLE_PER_HOUR if inter else self.CANDLE_PER_HOUR - self.HOUR_RESERVE
            hwait = (3600 - (now - h[0]) + 0.05) if len(h) >= cap else 0
        if hwait > 0:
            self.hour_waits = getattr(self, "hour_waits", 0) + 1
            time.sleep(min(hwait, 60 if not inter else 5))
        if wait > 0:
            self.rate_waits = getattr(self, "rate_waits", 0) + 1
            time.sleep(min(wait, 30))
        with self._lk:
            t_ = time.time()
            self._cwin.append(t_)
            self._hwin.append(t_)

    def _block(self, kind):
        n_ = getattr(self, "_hit_n", 0) + 1 if time.time() - getattr(self, "_hit_t", 0) < 120 else 1
        self._hit_n, self._hit_t = n_, time.time()
        self._cool = time.time() + min(60, 4 * (2 ** min(n_ - 1, 4)))   # v220: 4/8/16/32/60 s — repeated blocks back off longer
        self.rate_hits = getattr(self, "rate_hits", 0) + 1
        self.last_block = time.strftime("%H:%M:%S", time.gmtime(time.time() + 19800))     # v224: IST (was server UTC)
        self.last_block_kind = kind
        bb = self.__dict__.setdefault("blocks_by", {})
        bb[kind] = bb.get(kind, 0) + 1

    @staticmethod
    def _is_rate(txt):
        t = str(txt or "").lower()
        return "access rate" in t or "rate limit" in t or "too many" in t or "ab1021" in t

    def _call(self, fn, *a, gap=0.4, tries=4, kind="other"):
        self.ensure()
        self._yield()
        err = None
        for i in range(tries):
            cd = getattr(self, "_cool", 0) - time.time()
            if cd > 0:
                if self._is_interactive():
                    time.sleep(min(cd, 1.5))
                else:
                    while cd > 0:                      # v220: background waits the WHOLE cool-down (was 5 s → kept the block alive)
                        time.sleep(min(cd, 5))
                        cd = getattr(self, "_cool", 0) - time.time()
            self._wait(gap)
            try:
                res = fn(*a)
            except Exception as e:
                res, err = None, str(e)
                if self._is_rate(err):
                    self._block(kind)
                    continue
            if isinstance(res, dict) and res.get("status"):
                return res
            if isinstance(res, dict):
                err = res.get("message") or res.get("errorcode")
                if self._is_rate(err) or res.get("errorcode") == "AB1021":
                    self._block(kind)                  # v224: a rate-limit answer in the JSON is a block too (was retried after 0.8 s)
                    continue
                if res.get("errorcode") in ("AG8001", "AG8002", "AG8003"):  # token expired
                    self.api = None
                    self.ensure()
            time.sleep(0.8)
        raise RuntimeError(err or "Angel One response இல்லை")

    def candles(self, exch, token, interval, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
        p = {"exchange": exch, "symboltoken": token, "interval": interval,
             "fromdate": start.strftime("%Y-%m-%d %H:%M"), "todate": end.strftime("%Y-%m-%d %H:%M")}
        self._candle_slot()
        try:
            res = self._call(lambda: self.api.getCandleData(p), kind="candle")
        except RuntimeError:
            return pd.DataFrame()
        rows = res.get("data") or []
        if not rows:
            return pd.DataFrame()
        df = pd.DataFrame(rows, columns=["time", "open", "high", "low", "close", "volume"])
        t = pd.to_datetime(df["time"])
        if t.dt.tz is not None:
            t = t.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
        df["time"] = t
        return df.set_index("time").sort_index().astype(float)

    def quotes(self, exch_tokens: dict) -> dict:
        """{"NSE":[tok..],"NFO":[..]} → {token: quote}. 50 per call."""
        flat = [(e, t) for e, toks in exch_tokens.items() for t in toks]
        out = {}
        for i in range(0, len(flat), 50):
            batch = {}
            for e, t in flat[i:i + 50]:
                batch.setdefault(e, []).append(t)
            self._quote_slot()
            try:
                res = self._call(lambda: self.api.getMarketData("FULL", batch), gap=0.25, kind="quote")
            except RuntimeError:
                continue
            for q in (res.get("data") or {}).get("fetched") or []:
                out[str(q.get("symbolToken"))] = q
        return out

    def oi_buildup(self, kind: str) -> list:
        try:
            res = self._call(lambda: self.api.oIBuildup({"expirytype": "NEAR", "datatype": kind}), gap=1.1)
            return res.get("data") or []
        except RuntimeError:
            return []
