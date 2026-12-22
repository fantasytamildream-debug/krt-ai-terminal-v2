"""Offline v228 regression suite. No keys, orders, persisted records or external requests."""
import ast
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
import numpy as np
import pandas as pd
from krt import fastfeed as FF, pulse, fullscan as FS, commodity as CM, mannan as MN
from krt import learning, trident as TR, mcxwatch as MW, riser as RS, v4 as V

T = pd.Timestamp("2026-12-22 11:07:00")
M = pd.Timestamp("2026-12-22 17:07:00")


def candles(idx, sign=1):
    p = 200 + sign*np.arange(len(idx))*.05
    return pd.DataFrame(dict(open=p-.02*sign,high=p+1,low=p-1,close=p,volume=np.full(len(idx),100.)),index=idx)


def q(t,p,ex="NSE"):
    return dict(ltp=p,close=100,exchFeedTime=str(t),exchange=ex)


def frames(sign=1):
    fr = {"data_time":str(M)}
    for n,key in ((5,"5M"),(15,"15M"),(60,"1H")):
        fr[key] = candles(pd.date_range(end=M.floor(f"{n}min")-pd.Timedelta(minutes=n),periods=120,freq=f"{n}min"),sign)
    return fr


def load_func(name,env):
    tree = ast.parse(Path("server.py").read_text(encoding="utf8"))
    fn = next(x for x in tree.body if getattr(x,"name",None)==name)
    exec(compile(ast.Module(body=[fn],type_ignores=[]),"server.py","exec"),env)
    return env[name]


class Feed(unittest.TestCase):
    def test_rotate(self):
        p = pulse.Pulse()
        eq = {f"N{k}":str(k) for k in range(98)}
        p.install({"eq":eq},eq,T)
        got = set()
        for i in range(3):
            req = {"MCX":["1"],"NSE":["index"]}
            extra = p.fill(req,T)
            self.assertNotIn("1",extra)
            self.assertEqual(50,sum(map(len,req.values())))
            got.update(extra)
        self.assertEqual(97,len(got))
        self.assertFalse(p.fill({},T+pd.Timedelta(days=1)))

    def test_tape_and_alerts(self):
        p = pulse.Pulse()
        p.install({"eq":{"A":"1","B":"2","C":"3","D":"4","E":"5"}},list("ABCDE"),T)
        p.ingest({"1":q(T,100),"2":q(T,104),"3":q(T,96),"4":q(T,80,"MCX"),"5":q(T-pd.Timedelta(minutes=1),77)},T)
        rows,alerts = p.view(T)
        self.assertEqual(set(rows),set("ABC"))
        self.assertEqual({r["kind"] for r in alerts},{"CRASH","SURGE"})
        for i in (5,10):
            t = T+pd.Timedelta(seconds=i)
            p.ingest({"1":q(t,98.9),"2":q(t,104)},t)
        rows,alerts = p.view(t)
        self.assertEqual(len(alerts),3)
        self.assertEqual(rows["A"]["trend"],"CRASH")
        self.assertFalse(p.view(t+pd.Timedelta(seconds=36))[0])
        self.assertEqual(p.view(M),({},[]))

    def test_watch_not_entry(self):
        c = dict(mover=True,symbol="A",token="1",ltp=10,side="PE",date=str(T.date()),expiry="2026-12-24")
        view = lambda px:pulse.options({"1":c},lambda *args:px,{"tags":{"A":["CRASH"]}},T)
        self.assertTrue(view(10)[0]["preview"])
        self.assertFalse(view(9))
        c["side"]="CE"
        self.assertFalse(view(10))

    def test_frame_reuse_no_partial(self):
        df = candles(pd.date_range(T.normalize()+pd.Timedelta(hours=9,minutes=15),T,freq="5min"))
        t = T+pd.Timedelta(hours=3)
        df = candles(pd.date_range(df.index[0],t,freq="5min"))
        self.assertFalse(FF.remember("X",pd.concat([df,df.iloc[2:3]]),t))
        self.assertTrue(FF.remember("X",df,t))
        ag = Mock()
        self.assertEqual(FF.intraday(ag,"X","NSE","123",df.index[0],t).index[-1],df.index[-2])
        ag.candles.assert_not_called()
        self.assertIsNone(FF.frame("X",t+pd.Timedelta(minutes=5)))

    def test_daily_98(self):
        warm = FS.DailyQueue()
        ag = Mock()
        ag.paused.return_value=0
        ag.candles.side_effect=lambda *args:candles(pd.bdate_range(end="2026-12-21",periods=290))
        eq = {f"N{k}":str(k) for k in range(98)}
        day = T.normalize()
        with patch.object(FS,"_save_bars"), patch.object(FS,"C",dict(session=None)),patch.object(FS,"WARM",warm):
            FS.ensure_daily(ag,{"eq":eq},list(eq),day,lambda s:None,rapid=True)
            self.assertEqual(ag.candles.call_count,9)
            self.assertEqual(warm.state()["queued"],90)
            self.assertEqual(len(FS.C["levels"]),8)
            for _ in range(25):
                self.assertTrue(warm.one(ag))
            warm.last=time.monotonic()-80
            self.assertTrue(warm.due(day))
            FS.ensure_daily(ag,{"eq":eq},list(eq),day,lambda s:None,rapid=True)
            self.assertEqual(len(FS.C["levels"]),33)
            self.assertEqual(ag.candles.call_count,34)
            warm.reset(day+pd.Timedelta(days=1))
            self.assertEqual(warm.state()["queued"],0)

    def test_learn_holdout(self):
        rows=[dict(start=str(day),end=str(day),flags=dict(ce=i%2==0),pnl=100 if i%2==0 else -100)
              for day in pd.bdate_range(end=T,periods=20) for i in range(4)]
        self.assertFalse(learning.train_group(rows[:56]))
        model=learning.train_group(rows)
        self.assertEqual((model["n"],model["test"],model["picked"]),(56,24,12))
        for row in rows[-24:]:
            row["pnl"]*=-1
        self.assertFalse(learning.train_group(rows))


class Commodity(unittest.TestCase):
    def test_no_incomplete_bar_or_duplicate(self):
        idx=pd.date_range("2026-12-22 17:00",M,freq="1min")
        df=candles(idx)
        self.assertEqual(len(MW.complete(pd.concat([df,df.iloc[1:2]]),5,M)),1)
        self.assertTrue(MW.complete(df.drop(idx[2]),5,M).empty)
        self.assertTrue(MW.complete(df,15,M).empty)

    def test_five_and_ten(self):
        ag=Mock()
        hist=pd.concat([candles(pd.date_range(day+pd.Timedelta(hours=9),periods=179,freq="5min"))
                        for day in pd.bdate_range(end="2026-12-21",periods=4)])
        ag.candles.side_effect=lambda ex,tk,it,a,b:hist if it=="FIVE_MINUTE" else candles(pd.date_range(a,b,freq="1min"))
        with patch.object(CM,"CACHE",{}),patch.object(CM,"FR",{}),patch.object(CM,"pick_option",return_value=None):
            for name in CM.CFG["watch"]:
                fut=("123",name,"2027-01-27")
                fr=CM.frames(ag,name,fut,M)
                self.assertIs(fr,CM.frames(ag,name,fut,M))
                for k,s in (("5M","17:00"),("15M","16:45"),("1H","16:00")):
                    self.assertEqual(fr[k].index[-1].strftime("%H:%M"),s)
                row=CM._scan_one(ag,{"mcx_fut":{name:fut}},name,M,dict(V.DEFAULT,silver_windows=CM.CFG["silver_windows"]))
                self.assertEqual(len(row["checks"]),5)
                self.assertFalse([v for v in row["checks"].values() if v.startswith("ERROR")],row["checks"])
                x=MN.build(fr["5M"],fr["15M"],fr["1H"],None,{})
                signals=MN.evaluate("CMD",x,name)
                self.assertEqual(len(signals),10)
                self.assertFalse([v["err"] for v in signals.values() if v and v.get("err")],signals)
                self.assertEqual(TR.comm_eval(name,fr)["engine"],"COMMODITY")
            self.assertEqual(ag.candles.call_count,12)
            CM.frames(ag,name,fut,M+pd.Timedelta(minutes=1))
            self.assertEqual(ag.candles.call_count,13)
            self.assertGreaterEqual(ag.candles.call_args.args[3],M-pd.Timedelta(minutes=3))

    def test_trend(self):
        for sign,side in ((1,"CE"),(-1,"PE")):
            fr=frames(sign)
            test=MW.trend_test(fr,side)
            self.assertTrue(test["ok"],test)
            self.assertEqual(len(test["checks"]),6)
            fr["5M"].iloc[-1,4]=30
            self.assertIn("Volume",MW.trend_test(fr,side)["why"])
            fr["1H"]=fr["1H"].iloc[:-1]
            self.assertFalse(MW.trend_test(fr,side)["ok"])
            self.assertEqual(TR.comm_eval("GOLD",fr)["status"],"WATCHLIST")
        self.assertFalse(MW.trend_test(frames(),None)["ok"])

    def test_separate_study(self):
        old=dict(engine="COMMODITY",lead=TR.NAMES["trend"],closed_at=str(M),pnl=-100,status="SL HIT")
        hist=[dict(old,id=str(i)) for i in range(23)]
        a=dict(old,id="pass",trend_pass=True,status="T3 DONE",pnl=150)
        b=dict(old,id="review",trend_pass=False,shadow=True)
        result=MW.compare(hist+[a,b,a,dict(a,id="pending",status="OPEN")])
        self.assertEqual(result,dict(all=dict(n=2,wins=1,gross=50),filtered=dict(n=1,wins=1,gross=150)))
        self.assertNotIn("trend_pass",hist[0])

    def test_atm_six_and_priority(self):
        with patch.object(MW,"FUTURES",{}):
            names={str(i):s for i,s in enumerate(CM.CFG["watch"])}
            MW.update(names,{k:q(M,100,"MCX") for k in names},M,CM.CFG["watch"])
            inst={"mcx_opt":{s:[[s+side,s,"2027-01-01",10000,side,1,"MCX"] for side in ("CE","PE")] for s in names.values()}}
            rows=MW.contracts(inst,CM,M)
            self.assertEqual(len(rows),12)
            self.assertTrue(all(c["strike"]==100 and c["observe"] is False for c in rows.values()))   # v233: MCX ATM rows can alert in Rising
            batch=FF.batch({**{str(i):{"mover":True} for i in range(90)},**rows},2)
            self.assertEqual(len(set(batch)),50)
            self.assertTrue(set(rows)<=set(batch))
            self.assertFalse(MW.contracts(inst,CM,M+pd.Timedelta(seconds=31)))

    def test_after_nse_close(self):
        ag=Mock()
        ag.quotes.return_value={"1":q(M,17,"MCX"),"2":q(T,10,"MCX"),"3":q(M,18,"NFO")}
        env=dict(OQC={},FF=FF,PULSE=pulse,time=time,angel_configured=lambda:True,
                 now_ist=lambda:M,market_open=lambda t:False,get_angel=lambda:ag)
        quotes=load_func("opt_quotes",env)
        with patch.object(FF,"clock",return_value=M):
            out=quotes([("MCX","1"),("MCX","2"),("NFO","3")])
        ag.quotes.assert_called_once_with({"MCX":["1","2"]})
        self.assertEqual(set(out),{"1"})

    def test_review_does_not_consume_new_call_or_notify(self):
        import sys, traceback
        from types import SimpleNamespace
        import threading
        # Only exercise two MCX iterations with fake quotes, store and notification sink.
        class Done(BaseException):
            pass
        mock_time=Mock()
        mock_time.sleep.side_effect=[None,None,Done()]
        mock_time.time.side_effect=[101,101,201,201]
        db=SimpleNamespace(data={"trident":[]},dirty=False)
        sender=Mock()
        env=dict(FF=FF,ANGEL=Mock(),time=mock_time,angel_configured=lambda:True,
                 now_ist=lambda:M,market_open=lambda t:False,STATE={},real_hms=lambda:"17:07:00",
                 TRC={"bt_day":str(M.date())},pd=pd,load_inst=lambda *a:{},ROOT=Path("."),
                 _tri_log=lambda store,t:store.data["trident"],loop_mark=Mock(),traceback=traceback,
                 opt_quotes=lambda *a,**kw:{"1":{"ltp":10}})
        row=dict(market="GOLD",engine="COMMODITY",side="CE",lead="trend",status="ACTIVE",
                 bar="17:00",score=82,spot=200,inv=198)
        opt=dict(exch="MCX",token="1",ask=10,bid=9.9,mult=10,strike=200,expiry="2027-01-26")
        run=load_func("trident_loop",env)
        fake_calls=SimpleNamespace(STORE=db,CALLS_LOCK=threading.RLock())
        with patch.dict(sys.modules,{"krt.calls":fake_calls,"krt.behaviour":Mock(),"krt.notify":SimpleNamespace(both=sender)}), \
                patch.object(CM,"FR",{"GOLD":(M,frames())}), \
                patch.object(FF,"clock",return_value=M),patch.dict(CM.CFG,watch=["GOLD"]), \
                patch.object(TR,"STATE",{}),patch.object(MW,"STUDY",{}),patch.object(TR,"comm_eval",side_effect=[dict(row),dict(row)]), \
                patch.object(MW,"trend_test",side_effect=[dict(ok=False,why=["Volume"]),dict(ok=True)]), \
                patch.object(CM,"pick_option",return_value=opt):
            with self.assertRaises(Done):
                run()
            self.assertFalse(TR.STATE.get("err"),TR.STATE.get("err"))
            self.assertEqual(len(db.data["mcx_review_v228"]),1)
            self.assertTrue(db.data["mcx_review_v228"][0]["shadow"])
            self.assertEqual(len(db.data["trident"]),1)
            self.assertTrue(db.data["trident"][0]["trend_pass"])
            sender.assert_called_once()

    def test_price_guards(self):
        ag=Mock()
        inst={"mcx_opt":{"GOLD":[["1","GOLD","2027-01-01",100,"CE",10,"MCX"]]}}
        def pick(ts,bid,ask):
            ag.quotes.return_value={"1":dict(q(ts,10,"MCX"),depth=dict(buy=[dict(price=bid)],sell=[dict(price=ask)]))}
            return CM.pick_option(ag,inst,"GOLD","CE",100,M)
        with patch.object(CM,"clock",return_value=M):
            self.assertTrue(pick(M,9.9,10))
            self.assertFalse(pick(T,9.9,10))
            self.assertFalse(pick(M,9,10))
            self.assertFalse(pick(M,11,10))
        self.assertEqual(CM.CFG["risk_cap"],2500)

    def test_mcx_independent_of_nifty(self):
        a=dict(side="PE",exch="MCX",state="STRONG",symbol="GOLD",preview=True)
        b=dict(a)
        RS.ai_rank([a],dict(mkt="UP",pct={"GOLD":2}))
        RS.ai_rank([b],dict(mkt="DOWN"))
        self.assertFalse(a["ai_against"])
        self.assertEqual(a["ai"],b["ai"])
        self.assertFalse(a["jackpot"])

    def test_panel_evening(self):
        watched={"1":dict(token="1",ltp=9,exch="MCX",symbol="ZINC",side="CE",date=str(M.date()),expiry="2027-01-01")}
        rows=[dict(name="ZINC",data_time=str(M),checks={"MCXMOM":"READY"})]
        mn=[dict(symbol="ZINC",frame=str(M),checks={"CARRY":"SCANNED"})]
        with patch.dict(CM.STATE,rows=rows),patch.dict(MN.STATE["CMD"],rows=mn):
            panel=MW.panel(CM,{},M,watched,lambda *a:9)
            self.assertTrue(panel["open"])
            self.assertEqual(panel["charts"][0]["mannan"],mn[0]["checks"])
            self.assertTrue(panel["watch"][0]["preview"])
            self.assertFalse(MW.panel(CM,{},M,watched,lambda *a:None)["watch"])

if __name__=="__main__":
    unittest.main()
