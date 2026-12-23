"""Offline KRT checks. No broker login, order, quote feed or external writes."""
import sys
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from krt import angel_api as api, fullscan as fs
from krt.data.angel_provider import AngelProvider


DAY = pd.Timestamp("2026-12-22")
END = DAY + pd.Timedelta(hours=11)
BLOCK = {"status": False, "message": "Too many requests", "errorcode": "AB1021"}
ROW = ["2026-12-22T10:55:00+05:30", 1, 3, 1, 2, 100]


def request(ag, tok="1", end=END):
    return ag.candles("NSE", tok, "FIVE_MINUTE", DAY, end)


def client():
    ag = api.Angel()
    ag.ensure = Mock()
    ag.api = Mock()
    ag.api.getCandleData.return_value = {"status": True, "data": [ROW]}
    ag.api.getMarketData.return_value = {"status": True, "data": {"fetched": [{"symbolToken": "1", "ltp": 7}]}}
    return ag


def daily():
    return pd.DataFrame({"open": 10., "high": 12., "low": 9., "close": 11., "volume": 100.},
                        index=pd.bdate_range(end=DAY - pd.Timedelta(days=1), periods=320))


class EndpointTests(unittest.TestCase):
    def test_42_concurrent_workers_one_block_and_live_quote(self):
        ag = client()
        def reject(p):
            time.sleep(.08)
            return BLOCK
        ag.api.getCandleData.side_effect = reject
        with ThreadPoolExecutor(max_workers=42) as pool:
            frames = list(pool.map(lambda i: request(ag, str(i)), range(42)))
        self.assertTrue(all(x.empty for x in frames))
        self.assertEqual(ag.api.getCandleData.call_count, 1)
        self.assertEqual(ag.hour_used(), 1)
        self.assertEqual(ag.blocks_by, {"candle": 1})
        with ag.interactive():
            self.assertTrue(request(ag, "43").empty)
        self.assertEqual(ag.api.getCandleData.call_count, 1)
        self.assertGreater(ag.paused(), 0)
        self.assertEqual(ag.quotes({"NSE": ["1", "1"]})["1"]["ltp"], 7)
        ag.api.getMarketData.assert_called_once_with("FULL", {"NSE": ["1"]})
        self.assertEqual(ag.quote_used(60), 1)

    def test_refresh_recovers_after_backoff_and_respects_retry_after(self):
        ag = client()
        ag.api.getCandleData.side_effect = [dict(BLOCK, retry_after=41), BLOCK, {"status": True, "data": [ROW]}]
        with patch.object(api.time, "monotonic", return_value=500) as clock:
            self.assertTrue(request(ag).empty)
            self.assertEqual(ag.paused(), 41)
            clock.return_value = 540
            self.assertTrue(request(ag).empty)
            self.assertEqual(ag.hour_used(), 1)
            clock.return_value = 541
            self.assertTrue(request(ag).empty)
            self.assertEqual(ag.paused(), 30)
            clock.return_value = 571
            self.assertFalse(request(ag).empty)
            self.assertEqual(ag.hour_used(), 3)
            self.assertEqual(ag.paused(), 0)

    def test_candle_and_quote_windows_are_atomic(self):
        ag = client()
        ag.CANDLE_PER_MIN = ag.QUOTE_PER_MIN = 3
        ag.GAPS = {"candle": 0, "quote": 0}
        with ThreadPoolExecutor(max_workers=20) as pool:
            def send(i):
                try:
                    ag._call(lambda: {"status": True}, kind="quote" if i % 2 else "candle", gap=0)
                except RuntimeError:
                    pass
            list(pool.map(send, range(40)))
        self.assertEqual((ag.hour_used(), ag.quote_used(60)), (3, 3))
        with ag.interactive():
            self.assertTrue(request(ag).empty)
            self.assertEqual(ag.quotes({"NSE": ["1"]}), {})

    def test_hour_reserve_and_expiry(self):
        ag = client()
        ag.CANDLE_PER_HOUR, ag.HOUR_RESERVE = 3, 1
        with patch.object(api.time, "monotonic", return_value=100.) as clock:
            for i in range(2):
                clock.return_value += 1
                self.assertFalse(request(ag, str(i)).empty)
            clock.return_value += 61
            self.assertTrue(request(ag, "3").empty)
            with ag.interactive():
                self.assertFalse(request(ag, "3").empty)
                self.assertTrue(request(ag, "4").empty)
            clock.return_value += 3601
            self.assertEqual(ag.hour_used(), 0)
            self.assertFalse(request(ag, "4").empty)

    def test_transport_retry_count_and_403_classification(self):
        ag = client()
        ag.api.getCandleData.side_effect = [TimeoutError("read timeout"), RuntimeError("HTTP 403 Forbidden")]
        self.assertTrue(request(ag).empty)
        self.assertEqual(ag.hour_used(), 2)
        self.assertEqual(ag.diagnostics()["candle"]["reason"], "403")
        self.assertEqual(ag.paused("quote"), 0)

    def test_rate_exception_quote_does_not_pause_candles(self):
        ag = client()
        ag.api.getMarketData.side_effect = ValueError("Couldn't parse JSON: exceeding access rate")
        self.assertEqual(ag.quotes({"NSE": [str(i) for i in range(100)]}), {})
        self.assertEqual(ag.api.getMarketData.call_count, 1)
        self.assertFalse(request(ag).empty)
        self.assertGreater(ag.paused("quote"), 0)

    def test_one_inflight_request_safe_copies_and_boundaries(self):
        ag = client()
        start = threading.Barrier(12)
        def reply(p):
            time.sleep(.08)
            return {"status": True, "data": [ROW]}
        ag.api.getCandleData.side_effect = reply
        def send(i):
            start.wait(timeout=5)
            return request(ag)
        with ThreadPoolExecutor(max_workers=12) as pool:
            frames = list(pool.map(send, range(12)))
        self.assertEqual(ag.api.getCandleData.call_count, 1)
        self.assertEqual(frames[0].index[0], pd.Timestamp("2026-12-22 10:55"))
        frames[0].iloc[0, 0] = 999
        self.assertEqual(request(ag).iloc[0, 0], 1)
        self.assertEqual(frames[1].iloc[0, 0], 1)
        self.assertGreater(ag.diagnostics()["merged"], 0)
        request(ag, end=END + pd.Timedelta(minutes=1))
        self.assertEqual(ag.hour_used(), 2)

    def test_shared_chartink_path_and_nested_priority(self):
        ag = client()
        with patch.object(api.Angel, "_instance", ag), patch.object(AngelProvider, "_load_master", return_value={"A": "1"}):
            provider = AngelProvider(Path(__file__).parent)
            self.assertIs(provider._angel, ag)
            with ag.deep_scan():
                with ag.interactive():
                    with ag.interactive():
                        self.assertTrue(ag._is_interactive())
                    self.assertEqual(ag._priority(), "user")
                self.assertEqual(ag._priority(), "deep")
            self.assertEqual(ag._priority(), "normal")
            provider.daily("A")
            self.assertEqual(ag.hour_used(), 1)


class DailyTests(unittest.TestCase):
    def setUp(self):
        cache = {"session": None, "levels": {}, "avgvol": {}, "swings": {}, "orb": {}, "orb_session": None,
                 "nifty_daily": None, "oi_base": {}, "oi_day": None}
        for p in (patch.object(fs, "C", cache), patch.object(fs, "_save_bars")):
            p.start()
            self.addCleanup(p.stop)
        self.names = [f"S{i}" for i in range(98)]
        self.inst = {"fno": self.names, "eq": {n: str(i) for i,n in enumerate(self.names)}}
        self.prog = Mock()

    def test_98_missing_then_98_cached(self):
        frame = daily()
        ag = SimpleNamespace(candles=Mock(side_effect=lambda *a: frame.copy()))
        a = fs.ensure_daily(ag, self.inst, self.names, DAY, self.prog)
        self.assertEqual(a["daily"], 98)
        self.assertEqual(ag.candles.call_count, 99)  # plus NIFTY
        self.assertEqual(fs._save_bars.call_count, 5)
        ag.candles.reset_mock()
        b = fs.ensure_daily(ag, self.inst, self.names, DAY, self.prog)
        self.assertEqual(b["cached"], 98)
        ag.candles.assert_not_called()

    def test_partial_resume_after_rejection_no_empty_nifty_or_orb_poison(self):
        ag = client()
        ag.api.getCandleData.return_value = BLOCK
        a = fs.ensure_daily(ag, self.inst, self.names, DAY, self.prog)
        self.assertEqual((a["daily"], ag.hour_used()), (0, 1))
        self.assertIsNone(fs.C["nifty_daily"])
        fs.ensure_orb(ag, self.inst, self.names, DAY, True, END, self.prog)
        self.assertEqual(fs.C["orb_try"], {})
        restored = {"session": str(DAY.date()), "levels": {"S0": {"PDH": 12}}, "bars": {"S0": {"c":[1]}}}
        fs.import_bars(restored)
        ag2 = SimpleNamespace(candles=Mock(side_effect=lambda *a: daily()))
        resumed = fs.ensure_daily(ag2, self.inst, self.names[:3], DAY, self.prog)
        self.assertEqual(resumed["cached"], 1)
        self.assertEqual([c.args[1] for c in ag2.candles.call_args_list], ["99926000", "1", "2"])
        self.assertTrue(fs._save_bars.called)

    def test_current_only_local_reuse_and_previous_session_reset(self):
        ag = client()
        ag._block("candle")
        frame = daily()
        sources = ({"S0": frame, "S1": frame.iloc[:-1], "S2": frame.iloc[-60:]},)
        a = fs.ensure_daily(ag, self.inst, self.names[:3], DAY, self.prog, sources)
        self.assertEqual((a["reused"], a["daily"]), (1, 1))
        self.assertEqual(fs.C["levels"]["S0"]["PDH"], 12.)
        b = fs.ensure_daily(ag, self.inst, self.names[:3], DAY + pd.Timedelta(days=1), self.prog, sources)
        self.assertEqual((b["cached"], b["daily"]), (0, 0))
        self.assertEqual(fs.C["levels"], {})

    def test_old_or_missing_quote_does_not_refresh_deep_scan(self):
        ag = client()
        ag.quotes = Mock(side_effect=[{}, {"99926000": {"ltp": 1, "exchFeedTime": "18-Dec-2026 11:00:00"}}])
        with patch.object(fs, "_now", return_value=END):
            for _ in range(2):
                with self.assertRaises(RuntimeError):
                    fs._snapshot(ag, {})



    def test_deep_scan_after_one_block_keeps_quotes_and_no_fabricated_setups(self):
        ag = client()
        ag.api.getCandleData.return_value = BLOCK
        def market(mode, batch):
            return {"status": True, "data": {"fetched": [
                {"symbolToken": tok, "ltp": 11, "percentChange": -0.42, "open": 11,
                 "exchFeedTime": "22-Dec-2026 11:00:00"} for ts in batch.values() for tok in ts]}}
        ag.api.getMarketData.side_effect = market
        # Exercise the real full-scan controller, with external modules isolated.
        mods = {
            "krt.calls": SimpleNamespace(update_calls=Mock(return_value={}), MARKET={}, add_simple=Mock(),
                                         rupee_plan=Mock(), add_breakouts=Mock()),
            "krt.v3": SimpleNamespace(gex_index=Mock()),
            "krt.patterns": SimpleNamespace(detect=Mock(return_value=[])),
            "krt.elite": SimpleNamespace(scan=Mock(return_value={"intraday": [], "holding": []})),
            "krt.gamma": SimpleNamespace(index_gamma=Mock(return_value=([], [])), stock_gamma=Mock(return_value=[])),
        }
        with patch.dict(sys.modules, mods), patch.object(fs, "_now", return_value=END), \
             patch.object(fs, "load_inst", return_value=self.inst), patch.object(fs, "load_settings", return_value={}), \
             patch.object(fs, "pick_options"), patch.object(fs, "index_oi", return_value=[]), \
             patch.object(ag, "oi_buildup", return_value=[]), ag.deep_scan():
            res = fs.run_full(ag, self.prog, daily_sources=({"S0": daily()},))
        self.assertEqual(ag.api.getCandleData.call_count, 1)
        self.assertEqual(ag.api.getMarketData.call_count, 3)
        self.assertEqual(res["coverage"]["scanned"], 1)
        self.assertEqual(res["coverage"]["total"], 98)
        self.assertGreater(res["coverage"]["candle_pause"], 0)
        self.assertFalse(res["orb_ready"])
        self.assertEqual(res["best"], [])
        self.assertFalse([x for x in res["errors"] if not x.startswith(("Partial daily","All rounder"))], res["errors"])

    def test_failed_first_orb_not_counted_and_retried(self):
        ag = client()
        fs.C.update(session=DAY, levels={"S0": {"PDH": 11.}}, bars={"S0": {"c": [1]}})
        ag.api.getCandleData.return_value = BLOCK
        self.assertFalse(fs.ensure_orb(ag, self.inst, ["S0"], DAY, True, END, self.prog))
        self.assertEqual(fs.C["orb_try"], {})
        fresh = client()
        fresh.api.getCandleData.return_value = {"status": True, "data": [
            ["2026-12-22T09:15:00+05:30", 1, 12, 1, 2, 800],
            ["2026-12-22T09:20:00+05:30", 1, 19, 1, 2, 900]]}
        self.assertTrue(fs.ensure_orb(fresh, self.inst, ["S0"], DAY, True, END, self.prog))
        self.assertEqual(fs.C["orb"]["S0"], (12., 1., 800.))


if __name__ == "__main__":
    unittest.main()
