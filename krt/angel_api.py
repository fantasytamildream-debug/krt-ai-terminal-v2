"""Angel One session — login (நாளுக்கு ஒருமுறை), throttle, candles, quotes, OI buildup."""
import math
import re
import threading
import time
from collections import OrderedDict, deque
from concurrent.futures import Future, TimeoutError as FutureTimeout
from contextlib import contextmanager

import pandas as pd

from .data.angel_provider import angel_login
from .instruments import ist_today


class _Lane:
    """One broker endpoint. Count wire attempts, not callers. One request in flight
    until its response has been checked, including the first probe after a block."""
    # Rotate service, so a large background batch cannot starve a chart or deep scan.
    turns = ("user", "fast", "deep", "deep", "normal")

    def __init__(self):
        self.cv = threading.Condition()
        self.waiting = {k: deque() for k in self.turns}
        self.cursor = 0
        self.active = False
        self.minute, self.hour = deque(), deque()
        self.next_start = self.until = self.slow_until = 0.0
        self.streak = self.deferred = 0
        self.reason = ""

    def _trim(self, now):
        for q, period in ((self.minute, 60), (self.hour, 3600)):
            while q and q[0] + period <= now:
                q.popleft()

    def _delay(self, now, minute_cap, hour_cap):
        self._trim(now)
        until = self.until
        if len(self.minute) >= minute_cap:
            until = max(until, self.minute[-minute_cap] + 60.01)
        if len(self.hour) >= hour_cap:
            until = max(until, self.hour[-hour_cap] + 3600.01)
        return max(0.0, until - now)

    def _turn(self):
        for i in range(len(self.turns)):
            pos = (self.cursor + i) % len(self.turns)
            q = self.waiting[self.turns[pos]]
            if q:
                return pos, q[0]

    @contextmanager
    def slot(self, priority, gap, caps, wait_probe=False):
        ticket = object()
        queue = self.waiting[priority]
        deadline = time.monotonic() + (6 if priority == "user" else 40)
        with self.cv:
            queue.append(ticket)
            try:
                while True:
                    now = time.monotonic()
                    pause = self._delay(now, *caps)
                    # Never hold a worker for a whole quota window. A single short
                    # interactive quote retry can wait for the first cooldown.
                    if pause and not (wait_probe and pause <= 4.01 and self.until > now):
                        self.deferred += 1
                        raise RuntimeError("Angel endpoint paused")
                    remaining = deadline - now
                    if remaining <= 0:
                        self.deferred += 1
                        raise RuntimeError("Angel queue busy")
                    pos, first = self._turn()
                    if not self.active and first is ticket:
                        delay = max(pause, self.next_start - now)
                        if delay <= 0:
                            self.active = True
                            self.cursor = (pos + 1) % len(self.turns)
                            self.minute.append(now)
                            self.hour.append(now)
                            self.next_start = now + (gap * 2 if now < self.slow_until else gap)
                            break
                        remaining = min(remaining, delay)
                    self.cv.wait(remaining)
            finally:
                queue.remove(ticket)
                self.cv.notify_all()
        try:
            yield
        finally:
            with self.cv:
                self.active = False
                self.cv.notify_all()


LOGIN_LK = threading.Lock()      # முழு process-க்கும் ஒரே login


class Angel:
    def __init__(self):
        self._recent_q = {}
        self.api, self.day = None, None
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

    _TL = threading.local()
    _instance = None
    _instance_lock = threading.Lock()

    @classmethod
    def shared(cls):
        # Both the Chartink provider and every server worker use this instance.
        with cls._instance_lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    @contextmanager
    def _scope(self, key):
        old = getattr(self._TL, key, False)
        setattr(self._TL, key, True)
        try:
            yield
        finally:
            setattr(self._TL, key, old)

    def priority(self):
        return self._scope("fast")

    def interactive(self):
        return self._scope("on")

    def deep_scan(self):
        return self._scope("deep")

    def _is_interactive(self):
        return bool(getattr(self._TL, "on", False))

    def _priority(self):
        if self._is_interactive():
            return "user"
        if getattr(self._TL, "fast", False):
            return "fast"
        return "deep" if getattr(self._TL, "deep", False) else "normal"

    CANDLE_PER_MIN = 100
    CANDLE_PER_HOUR = 4500
    HOUR_RESERVE = 300
    QUOTE_PER_MIN = 420
    QUOTE_PER_HOUR = 4500
    GAPS = {"candle": 0.61, "quote": 0.25, "other": 1.1}

    def _lane(self, kind):
        with self._lk:
            lanes = self.__dict__.setdefault("_lanes", {})
            if kind not in lanes:
                lanes[kind] = _Lane()
            return lanes[kind]

    def _caps(self, kind, priority="normal"):
        if kind == "candle":
            reserve = 0 if priority == "user" else self.HOUR_RESERVE
            return self.CANDLE_PER_MIN, max(1, self.CANDLE_PER_HOUR - reserve)
        if kind == "quote":
            return self.QUOTE_PER_MIN, self.QUOTE_PER_HOUR
        return 60, 3500

    def paused(self, kind="candle"):
        lane = self._lane(kind)
        with lane.cv:
            return math.ceil(lane._delay(time.monotonic(), *self._caps(kind, self._priority())))

    @property
    def _cool(self):
        # Compatibility with chart diagnostics. Never gate quotes with this value.
        return time.time() + self.paused("candle")

    def _used(self, kind, seconds):
        lane = self._lane(kind)
        with lane.cv:
            now = time.monotonic()
            lane._trim(now)
            if seconds == 60:
                return len(lane.minute)
            if seconds == 3600:
                return len(lane.hour)
            return sum(x > now - seconds for x in lane.hour)

    def hour_used(self):
        return self._used("candle", 3600)

    def quote_used(self, sec):
        return self._used("quote", sec)

    def _slot(self, kind, gap=0, wait_probe=False):
        priority = self._priority()
        if kind == "quote" and self.QUOTE_PER_HOUR == 4500 and self.quote_used(60) >= 70:
            # After a startup burst, pace the shared lane to the hourly budget.
            gap = max(gap, 0.84)
        return self._lane(kind).slot(priority, max(gap, self.GAPS.get(kind, 0.4)),
                                      self._caps(kind, priority), wait_probe)

    # Keep these helpers for older diagnostics. Real SDK calls use _call below.
    def _quote_slot(self):
        with self._slot("quote"):
            pass

    def _candle_slot(self):
        with self._slot("candle"):
            pass

    def diagnostics(self):
        out = {}
        for kind in ("candle", "quote", "other"):
            lane = self._lane(kind)
            with lane.cv:
                now = time.monotonic()
                delay = lane._delay(now, *self._caps(kind))
                out[kind] = dict(minute=len(lane.minute), hour=len(lane.hour),
                                 pause=math.ceil(delay), deferred=lane.deferred,
                                 reason=lane.reason if lane.until > now else ("budget" if delay else ""),
                                 queued=sum(len(q) for q in lane.waiting.values()))
        with self._lk:
            out["cache_hits"] = getattr(self, "cache_hits", 0)
            out["merged"] = getattr(self, "merged", 0)
        return out

    def _block(self, kind, retry_after=0, reason="rate"):
        lane = self._lane(kind)
        with lane.cv:
            now = time.monotonic()
            lane.streak = min(6, lane.streak + 1) if now < lane.slow_until else 1
            base = 15 if kind == "candle" else 4
            delay = min(120, base * (2 ** (lane.streak - 1)))
            lane.until = max(lane.until, now + max(delay, retry_after))
            lane.slow_until = lane.until + 60
            lane.reason = reason
            lane.cv.notify_all()
        with self._lk:
            self.rate_hits = getattr(self, "rate_hits", 0) + 1
            self.last_block = time.strftime("%H:%M:%S", time.gmtime(time.time() + 19800))
            self.last_block_kind = kind
            bb = self.__dict__.setdefault("blocks_by", {})
            bb[kind] = bb.get(kind, 0) + 1

    @staticmethod
    def _is_rate(txt):
        t = str(txt or "").lower()
        return any(k in t for k in ("access rate", "rate limit", "too many requests", "ab1021")) or bool(
            re.search(r"\b429\b", t))

    @staticmethod
    def _retry_after(value):
        # Some SDK exceptions expose HTTP headers, others only return a message.
        try:
            seconds = float(value)
            return seconds if math.isfinite(seconds) and seconds > 0 else 0
        except (TypeError, ValueError):
            return 0

    def _call(self, fn, *a, gap=0.4, tries=2, kind="other"):
        err = None
        wait_probe = False
        for i in range(tries):
            self.ensure()
            with self._slot(kind, gap, wait_probe):
                session = getattr(self, "api", None)
                code, retry, status = "", 0, None
                try:
                    res = fn(*a)
                except Exception as exc:
                    res, err = None, str(exc)
                    response = getattr(exc, "response", None)
                    status = getattr(response, "status_code", None)
                    retry = self._retry_after((getattr(response, "headers", None) or {}).get("Retry-After"))
                if isinstance(res, (bytes, str)):
                    err = str(res)
                if isinstance(res, dict):
                    if res.get("status") is True or str(res.get("status")).lower() in ("true", "1"):
                        lane = self._lane(kind)
                        with lane.cv:
                            lane.streak = 0
                        return res
                    code = str(res.get("errorcode") or "").upper()
                    err = res.get("message") or code
                    retry = self._retry_after(res.get("retry_after") or res.get("retryAfter"))
                limited = status == 429 or self._is_rate(code) or self._is_rate(err)
                denied = status == 403 or code == "403" or bool(re.search(r"\b403\b", str(err)))
                if limited or denied:
                    self._block(kind, retry, "rate" if limited else "403")
                    if limited and i == 0 and kind == "quote" and self._is_interactive() and tries > 1:
                        wait_probe = True
                        continue
                    raise RuntimeError("Angel endpoint paused")
                if code in ("AG8001", "AG8002", "AG8003"):
                    with self._lk:
                        if getattr(self, "api", None) is session:
                            self.api = None
                    continue
            if i + 1 < tries:
                time.sleep(0.8)
        raise RuntimeError(err or "Angel One response இல்லை")

    def candles(self, exch, token, interval, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
        p = {"exchange": exch, "symboltoken": token, "interval": interval,
             "fromdate": start.strftime("%Y-%m-%d %H:%M"), "todate": end.strftime("%Y-%m-%d %H:%M")}
        key = (exch, str(token), interval, p["fromdate"], p["todate"])
        with self._lk:
            cache = self.__dict__.setdefault("_cache", OrderedDict())
            pending = self.__dict__.setdefault("_pending", {})
            hit = cache.pop(key, None)
            if hit and hit[0] > time.monotonic():
                cache[key] = hit
                self.cache_hits = getattr(self, "cache_hits", 0) + 1
                return hit[1].copy()
            f = pending.get(key)
            owner = f is None
            if owner:
                f = pending[key] = Future()
            else:
                self.merged = getattr(self, "merged", 0) + 1
        if not owner:
            try:
                return f.result(timeout=6 if self._is_interactive() else 45).copy()
            except FutureTimeout:
                return pd.DataFrame()
        try:
            df = self._fetch_frame(p)
            if not df.empty and len(df) <= 1500:
                # Exact bounds only. Never extend a live candle across a new minute.
                ttl = 180 if end.date() < ist_today() else 5
                with self._lk:
                    cache[key] = (time.monotonic() + ttl, df.copy())
                    while len(cache) > 256:
                        cache.popitem(last=False)
            f.set_result(df.copy())
            return df
        except BaseException as exc:
            f.set_exception(exc)
            raise
        finally:
            with self._lk:
                pending.pop(key, None)

    def _fetch_frame(self, p):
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
        flat = list(dict.fromkeys((e, t) for e, toks in exch_tokens.items() for t in toks))
        out = {}
        now = time.monotonic()
        cache = self.__dict__.setdefault("_recent_q", {})
        need = []
        for e, t in flat:
            key = (e, str(t))
            hit = cache.get(key)
            if hit and now - hit[0] < 1.5:
                out[str(t)] = dict(hit[1])
            else:
                need.append((e, t))
        flat = need
        for i in range(0, len(flat), 50):
            batch = {}
            for e, t in flat[i:i + 50]:
                batch.setdefault(e, []).append(t)
            try:
                res = self._call(lambda: self.api.getMarketData("FULL", batch), gap=0.25, kind="quote")
            except RuntimeError:
                if self.paused("quote"):
                    break
                continue
            for q in (res.get("data") or {}).get("fetched") or []:
                token = str(q.get("symbolToken"))
                out[token] = q
                ex = q.get("exchange") or (next(iter(batch)) if len(batch) == 1 else None)
                if ex and q.get("ltp") is not None:
                    if len(cache) >= 3000:
                        cache.clear()
                    cache[ex, token] = time.monotonic(), dict(q)
        return out

    def oi_buildup(self, kind: str) -> list:
        try:
            res = self._call(lambda: self.api.oIBuildup({"expirytype": "NEAR", "datatype": kind}), gap=1.1)
            return res.get("data") or []
        except RuntimeError:
            return []
