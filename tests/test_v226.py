"""Offline v226 regression tests. No broker session, orders or real notifications."""
import ast
import json
import re
import sys
import tempfile
import threading
import time
import traceback
import unittest
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, Mock

import pandas as pd
from krt import fastfeed as FF, riser as RS, spider as SP, v4, fullscan as FS
from krt.angel_api import Angel

with patch.dict(sys.modules, {"krt.telegram": SimpleNamespace(send=lambda *a: None)}):
    from krt import gamma_unwind as GU

NOW = pd.Timestamp("2026-12-22 11:02:25")
DAY = str(NOW.date())
TREE = ast.parse((Path(__file__).resolve().parents[1] / "server.py").read_text(encoding="utf8"))


def unit(*funcs, **overrides):
    names = set("RJ_CFG GUARD BS_CFG BS_CFG_ALL FLOW_CFG MANNAN_KEYS SUG_CFG".split())
    code = ast.Module(body=[n for n in TREE.body if (isinstance(n, ast.FunctionDef) and n.name in funcs)
                      or (isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and n.targets[0].id in names)], type_ignores=[])
    env = dict(FF=FF, pd=pd, re=re, time=time, traceback=traceback, FAST_Q={}, FAST_TURN=0, FAST_INFO={},
               FAST_PEAK={}, FAST_HEALTH={}, RW0={}, WT_IDX=set(), SPD={}, SCK={}, SMCC={}, WT={"frames":{}},
               LOOP_ERR={}, now_ist=lambda:NOW, market_open=lambda t:True, angel_configured=lambda:False,
               BS={"seen":set(),"day":None}, BSA={"seen":set(),"day":None}, FR={"day":None}, APC={}, PJ={},
               _track_prem=lambda *a,**kw:False, _agent_doc=lambda:[], best_context=lambda r:{},
               _observed=lambda ex,tk:100., _sector_check=lambda *a:(True,"yes"))
    env.update(APP_VERSION="v241",goki_alerts=lambda t:[],_goki_safe=lambda t:[],_top_safe=lambda:{"rows":[]})
    env.update(overrides)
    exec(compile(code,"server.py","exec"),env)
    return SimpleNamespace(**env)


def call(**changes):
    c = dict(id="abc", kind="GU-CLASSIC", day=DAY, date=DAY, time="10:59", source="Gamma Unwind Classic",
             symbol="FNO", side="CE", strike=300, status="OPEN", lot=100, token="1", exch="NFO", expiry="2026-12-29",
             entry=100, ltp=100, sl=90, targets=[115,135,145])
    return {**c,**changes}


class TestRising(unittest.TestCase):
    def setUp(self):
        RS.STATE["day"]=None
        RS.restore({},DAY)
        p=patch.object(FF,"clock",return_value=NOW)
        p.start()
        self.addCleanup(p.stop)

    def test_fast_burst_preview_then_rise(self):
        for i,p in enumerate((100,104,105)):
            RS.scan([call(ltp=p),call(id="bad",ltp="bad")],NOW+pd.Timedelta(seconds=i*5))
            if i==1:
                self.assertTrue(RS.STATE["live"][0]["preview"])
                self.assertEqual(RS.STATE["alerts"],[])
        self.assertEqual(RS.STATE["live"][0]["targets"],[115,135,145])
        self.assertTrue(RS.STATE["live"][0]["burst"])
        self.assertEqual(len(RS.STATE["alerts"]),1)
        self.assertFalse(RS.report(DAY,NOW+pd.Timedelta(seconds=60))["live"])
        RS.restore({},"2026-12-23")
        self.assertFalse(RS.H)

    def test_short_miss_and_old_price(self):
        RS.scan([call()],NOW)
        RS.scan([],NOW+pd.Timedelta(seconds=5))
        RS.scan([call(ltp=104)],NOW+pd.Timedelta(seconds=10))
        self.assertTrue(RS.STATE["live"])
        RS.scan([call(ltp=110)],NOW+pd.Timedelta(seconds=95))
        self.assertFalse(RS.STATE["live"])

    def test_rotating_both_sides(self):
        rows=[dict(symbol=str(i),ltp=101,pct=2 if i%2 else -4) for i in range(20)]
        mv=dict(up=rows[1::2],dn=rows[::2],crash=rows[::2],tags={})
        opts={r["symbol"]:[[r["symbol"],"stock","2026-12-29",100,sd,100,"NFO"] for sd in ("CE","PE")] for r in rows}
        items=FF.atm(mv,opts,DAY)
        self.assertEqual(sum(x["side"]=="PE" for x in items.values()),10)
        self.assertEqual(sum(x["side"]=="CE" for x in items.values()),10)
        items.update({str(i):{} for i in range(20,155)})
        batches=[FF.batch(items,i) for i in range(6)]
        self.assertTrue(all(len(b)==50 and len(set(b))==50 for b in batches))
        self.assertEqual(set().union(*batches),set(items))

    def test_rapid_fall_and_expiry(self):
        h={}
        row=dict(symbol="A",ltp=100,pct=1)
        self.assertFalse(FF.crashes(h,[row],NOW))
        self.assertTrue(FF.crashes(h,[dict(row,ltp=98.8)],NOW+pd.Timedelta(seconds=30)))
        self.assertFalse(FF.crashes(h,[dict(row,ltp=98.8)],NOW+pd.Timedelta(seconds=181)))
        self.assertTrue(FF.crashes({},[dict(row,pct=-3)],NOW))

    def test_movers_do_not_need_completed_deep_scan(self):
        with patch.object(FS,"C",{}):
            quotes={"1":dict(ltp=25,percentChange=-5,exchFeedTime="22-Dec-2026 11:02:24"),
                    "2":dict(ltp=35,percentChange=3,exchFeedTime="21-Dec-2026 11:02:24")}
            FS._rising_spot({"eq":{"A":"1","B":"2"}},["A","B"],quotes)
            u=unit("movers_now",MOVC={"d":None})
            self.assertEqual(u.movers_now()["crash"][0]["symbol"],"A")
            self.assertEqual(u.movers_now()["n"],1)

    def test_one_batch_and_stale_filter(self):
        ag=Mock()
        ag.priority.return_value=nullcontext()
        ag.paused.side_effect=lambda kind:60 if kind=="candle" else 0
        ag.quotes.return_value={str(i):dict(ltp=5,exchange="NFO",exchFeedTime="22-Dec-2026 11:02:20" if i else "22-Dec-2026 10:00:00") for i in range(80)}
        u=unit("_watch_prices","_observed",get_angel=lambda:ag,angel_configured=lambda:True)
        got=u._watch_prices({str(i):call(token=str(i)) for i in range(80)},NOW)
        self.assertEqual(len(got),49)
        self.assertEqual(ag.quotes.call_count,1)
        self.assertIsNone(u._observed("NFO","0"))
        self.assertEqual(u._observed("NFO","1"),5)
        self.assertEqual(u.FAST_INFO["candle"],60)

    def test_candle_stale_partial_and_pause(self):
        ix=pd.date_range(end="2026-12-22 11:00",freq="5min",periods=121)
        df=pd.DataFrame({"close":range(121),"high":range(121),"low":range(121),"volume":100},index=ix)
        self.assertEqual(FF.closed(df,NOW).index[-1],ix[-2])
        self.assertIsNone(FF.closed(df.iloc[:-2],NOW))
        u=unit("spider_chart")
        u.WT["frames"]["A"]=(0,df.iloc[:-2])
        self.assertEqual(u.spider_chart("A","CE")["verdict"],"NO DATA")
        u.SMCC["B"]=(0,df)
        self.assertEqual(u.spider_chart("B","CE")["n"],7)
        ck=SP.chart_check(df.iloc[-40:].drop(columns="volume"),"CE")
        self.assertFalse(any(t[1] for t in ck["checks"] if t[0] in ("Volume","15-min trend")))

    def test_gamma_names_time_slice(self):
        self.assertEqual(len(SP.WL_RULES),16)
        self.assertEqual(SP.wl_rule(call(source="module",source_label="GU Classic ⭐ quiet base"))["label"],"Gamma Unwind Classic")
        self.assertEqual(unit("_mn_key")._mn_key("GU Classic LITE"),"gamma unwind classic")
        self.assertIsNone(SP.wl_rule(call(source="Top Movers",source_label="GU Classic")))
        self.assertIsNotNone(SP.wl_rule(call(source="Top Movers",time="13:01")))

    def test_loss_rule_stays_visible(self):
        hist=[call(id=str(i),status="SL HIT",pnl_lot=-250) for i in range(8)]
        elite=SP.elite_sources(hist,[],DAY)
        self.assertEqual(SP.silver_calls([call()],[],elite,DAY,"11:02")[0]["state"],"MONITOR")
        self.assertNotIn(SP.silver_calls([call(ltp=None)],[],{},DAY,"11:02")[0]["state"],("OK","ENTRY"))

    def test_closing_silver_releases_guard(self):
        d={"spider_silver":[dict(id="abc",src="calls",date=DAY,time="10:59")]}
        u=unit("spider_guard")
        self.assertTrue(u.spider_guard(d,DAY,"11:02"))
        self.assertTrue(FF.sync_silver(d,[call(status="SL HIT")],[],DAY))
        self.assertFalse(u.spider_guard(d,DAY,"11:02"))
        d["spider_sugg"]=[call(id="other",status="SL HIT")]
        self.assertTrue(u.spider_guard(d,DAY,"11:02"))

    def test_separate_strikes_and_ratings(self):
        good=dict(ok=7,checks=[["x",True,"ok"]]*7,verdict="CONFIRMED")
        u=unit("spider_best","flow_grade",spider_chart=lambda *a:good,
               best_context=lambda r:dict(market_ok=True,sector={"ok":True},crowd={"ok":True}),
               _agent_doc=lambda:[{"name":"unknown","decision":"PAPER"}])
        rows=[call(),call(id="b",strike=305,token="2"),call(id="d",strike=310,token="3",desk={"verdict":"SKIP"})]
        f=u.spider_best({},rows,[],{},DAY,"11:02",True,state=u.BSA,cfg=u.BS_CFG_ALL,kind="flow")
        self.assertEqual(len(f["best"]),2)
        f["best"][0]["ctx"]={}
        u.FR.update(day=DAY,list=[call()])
        f=u.flow_grade(f,{},DAY,"11:02")
        self.assertEqual([r["tier"] for r in f["best"]],["BEST","GOOD"])
        self.assertEqual(len(u.SPD["ext"]),2)

    def test_jackpot_wait_retry_one_open(self):
        rj=dict(day=DAY,list=[],why={},t=time.time())
        rows=[call(id=str(i),symbol=str(i),watch=True,ai=80,jackpot=True,sl=80) for i in (1,2)]
        RS.STATE.update(stamp=NOW,live=rows)
        ck=Mock(return_value={"ok":6,"verdict":"WAIT","checks":[["Volume",True,"volume 2.0×"]]})
        u=unit("rise_jackpot","spider_guard",RJ=rj,spider_chart=ck)
        d={}
        with patch.dict(sys.modules,{"krt.calls":SimpleNamespace(STORE=SimpleNamespace(load=lambda:d),CALLS_LOCK=threading.Lock()),
                                     "krt.notify":SimpleNamespace(both=Mock())}):
            self.assertEqual(len(u.rise_jackpot(d,DAY,"11:02",True)["why"]),2)
            ck.return_value["verdict"]="CONFIRMED"
            out=u.rise_jackpot(d,DAY,"11:02",True)
            self.assertEqual(len(out["list"]),1)
            self.assertLessEqual(out["list"][0]["risk"],2500)
            self.assertTrue(u.spider_guard(d,DAY,"11:02"))

    def test_gu_retry_and_freshness(self):
        with patch.dict(GU.ST,dict(day=DAY,sel={"09:20":"09:23"},contracts=[],sel_try=12)):
            self.assertTrue(GU.needs_selection(NOW,100))
            GU.ST.update(contracts=[call()],coverage=100,retry_sel=False)
            self.assertFalse(GU.needs_selection(NOW,100))
            self.assertTrue(GU.needs_selection(NOW,150))
        self.assertTrue(GU._fresh({"exchFeedTime":"2026-12-22T11:02:22+05:30"},NOW))
        self.assertFalse(GU._fresh({"exchFeedTime":"21-Dec-2026 11:02:22"},NOW))

    def test_gu_unavailable_trend_retries(self):
        ag=Mock()
        ag.candles.side_effect=[pd.DataFrame({"close":[1,2]}),pd.DataFrame({"close":range(21)})]
        with patch.dict(GU.ST,{"_nd20":(None,None)}):
            self.assertIsNone(GU.nifty_d20(ag,NOW))
            self.assertEqual(GU.nifty_d20(ag,NOW),"UP")

    def test_v4_restore_future_changes_preserved(self):
        with tempfile.TemporaryDirectory(dir=".") as td,patch.object(v4,"SET_FILE",Path(td)/"v4.json"):
            v4.SET_FILE.write_text(json.dumps(dict(indices={"NIFTY":False},strategies={"CQSMC":False},auto_trading=True)))
            s=v4.settings()
            self.assertTrue(all(s["indices"].values()) and all(s["strategies"].values()))
            self.assertFalse(s["auto_trading"])
            v4.save_settings({"strategies":{"CQSMC":False}})
            self.assertFalse(v4.settings()["strategies"]["CQSMC"])

    def test_quote_cache_reuse_and_isolation(self):
        ag=Angel()
        ag._call=Mock(return_value={"data":{"fetched":[{"symbolToken":"1","ltp":5}]}})
        self.assertEqual(ag.quotes({"NSE":["1"]})["1"]["ltp"],5)
        ag.quotes({"NSE":["1"]})
        ag.quotes({"NFO":["1"]})
        self.assertEqual(ag._call.call_count,2)

    def test_cached_endpoint_with_candle_block_and_stale_recovery(self):
        u=unit("rising_live","_observed",TICK={"t":"11:02:24"},movers_now=lambda:dict(n=218,up=[],dn=[],crash=[]))
        u.FAST_INFO.update(at=time.time(),received=1,candle=55)
        u.SPD.update(day=DAY,started=time.time(),d={"flowset":{"best":[call()]}})
        u.FAST_Q["NFO","1"]=(time.time(),100)
        RS.STATE.update(stamp=NOW,live=[call()])
        with patch.dict(sys.modules,{"krt.crash":SimpleNamespace(STATE=dict(level="ALERT",side="DOWN"))}):
            data=u.rising_live()
            self.assertEqual(data["radar"]["side"],"DOWN")
            self.assertEqual(data["info"]["candle"],55)
            self.assertEqual(len(data["live"]),1)
            json.dumps(data,allow_nan=False)
            u.FAST_INFO.update(at=time.time()-50)
            self.assertFalse(u.rising_live()["flow"]["best"])
            self.assertFalse(u.rising_live()["live"])
            u.FAST_INFO.update(at=time.time())
            self.assertTrue(u.rising_live()["live"])

    def test_suggestion_requires_two_checks_and_empty_guard(self):
        x=call(seg="OPT",taken=False,score={"score":85},reasons=[])
        sg=dict(day=None,list=[],qt=time.time())
        u=unit("spider_suggest","spider_guard",SUG=sg,_spider_paused=lambda fam:None,
               spider_chart=lambda *a:dict(ok=6,verdict="CONFIRMED",text="ok"))
        d=dict(calls={x["id"]:x})
        src=dict(cands=[x])
        alerts=Mock()
        with patch.dict(sys.modules,{"krt.calls":SimpleNamespace(STORE=SimpleNamespace(load=lambda:d),CALLS_LOCK=threading.Lock()),
                                     "krt.notify":SimpleNamespace(both=alerts)}),patch.object(SP,"sug_plan",return_value=({"ok":True,"risk":1100,"rr2":2},x["targets"],False)):
            self.assertFalse(u.spider_suggest(NOW,src,d)["today"])
            sg["pend"]["abc"]["t"]-=305
            d["spider_rise"]=[call()]
            self.assertFalse(u.spider_suggest(NOW,src,d)["today"])
            d["spider_rise"]=[]
            self.assertEqual(len(u.spider_suggest(NOW,src,d)["today"]),1)
            self.assertEqual(alerts.call_count,1)

    def test_gu_skip_old_bars_before_oi(self):
        ag=Mock()
        ag.candles.return_value=pd.DataFrame({"close":range(11)},index=pd.date_range(end=NOW.floor("5min")-pd.Timedelta(minutes=15),periods=11,freq="5min"))
        self.assertEqual(GU.evaluate(ag,call(),NOW,{}, {},{})["tier"],"—")
        ag._call.assert_not_called()

    def test_full_mover_to_live_watch(self):
        ag=Mock()
        ag.priority.return_value=nullcontext()
        ag.paused.side_effect=lambda kind:60 if kind=="candle" else 0
        u=unit("_watch_prices","_observed","_riser_watch",get_angel=lambda:ag,angel_configured=lambda:True,
               STATE={},LSURGE={},_mover_strikes=lambda t:{"1":call(mover=True,sl=None,targets=[])})
        mods={"krt.worldtop":SimpleNamespace(STATE={}),"krt.bigvol":SimpleNamespace(FEED={},EARLY={}),
              "krt.trident":SimpleNamespace(STATE={}),"krt.commodity":SimpleNamespace(mcx_open=lambda t:False)}
        u.RW0["day"]=None
        with patch.dict(sys.modules,mods):
            for n,ltp in enumerate((100,104,105)):
                ts=NOW+pd.Timedelta(seconds=n*5)
                ag.quotes.return_value={"1":dict(ltp=ltp,tradeVolume=10000+n*500,exchFeedTime="22-Dec-2026 11:02:22")}
                rows=u._riser_watch(ts)
                RS.scan([],ts,extra=rows)
        self.assertTrue(RS.STATE["live"][0]["watch"])
        self.assertEqual(RS.STATE["live"][0]["lots3m"],10)
        self.assertEqual(ag.quotes.call_count,3)


if __name__=="__main__":
    unittest.main()
