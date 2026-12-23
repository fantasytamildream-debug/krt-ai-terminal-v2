"""Run from project root. Offline tests, no broker/network or order access."""
import ast, json, sys, time, unittest, tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, Mock
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from krt import rising241 as r, mcxwatch as mw, fastfeed as ff, pulse, v4, commodity as cm

t=pd.Timestamp("2026-12-23 11:10:11")
def unit(**env):
    names=("rising_live","top_calls","_tc_rate","_tc_dir","_observed","_top_safe","_top_safe0","scanner_runs","_fa_quote_fill","_intel_ltp")
    code=ast.parse(Path("server.py").read_text(encoding="utf8"))
    code.body=[n for n in code.body if isinstance(n,ast.FunctionDef) and n.name in names or
        isinstance(n,ast.Assign) and getattr(n.targets[0],"id",None) in ("APP_VERSION","TC_CFG","TCC")]
    d=dict(pd=pd, time=time,FF=ff,PULSE=pulse,FAST_Q={},TICK={},now_ist=lambda:t,
           market_open=lambda ts:ts.hour<15,angel_configured=lambda:True,FAQ={},ROOT=Path("."))
    d.update(env)
    exec(compile(code,"server.py","exec"),d)
    return SimpleNamespace(**d)

u=unit()
record={"win":80,"net":13000,"n":20}
def call(i=0,**kw):
    symbol=["NIFTY","BANKNIFTY","STOCKTEST","STOCKPE","GOLD","SILVER"][i]
    row=dict(date=str(t.date()),time="11:07",id=str(i),symbol=symbol,kind="TEST",
             source=r.GAMMA[i],status="OPEN",entry=100,ltp=800,targets=[120,140],sl=90,
             lot=50,contract=symbol+"TEST",side="PE" if i%2 else "CE",strike=200,
             expiry="2026-12-29",exch="NFO" if i<4 else "MCX",token=str(i%4+1))
    return dict(row,**kw)
def make(rows=None,**kw):
    if rows is None: rows=[call(i) for i in range(6)]
    cfg=dict(nse=True,mcx=True,duplicate=lambda x:False,observed=lambda ex,tk:102.,
             proven=dict(recent=dict.fromkeys(r.GAMMA,record)),live=[dict(c,state="STRONG",chg3m=6) for c in rows],
             ctx=dict(nifty=0,n15=0,n30=0,mcx={"GOLD":dict(drift=.5,n=2),"SILVER":dict(drift=-.5,n=2)},
                      pct={"STOCKTEST":1,"STOCKPE":-1}),direction="flat",rate=u._tc_rate,cfg=u.TC_CFG)
    cfg.update(kw)
    return r.board(rows,cfg.pop("early",[]),cfg.pop("now",t),**cfg)
def fixture():
    rows=[call(i) for i in range(6)]
    rows[3].update(shadow=True,shadow_code="Q_LOW_VOL")
    rows[2].update(source="Other")
    v=make(rows,live=[dict(c,state="STRONG",chg3m=3 if i==2 else 6) for i,c in enumerate(rows)])
    return dict(age=2,version="v241",active=True,mcx=dict(open=True,eod="23:45"),top=v,
                checked=True,info=dict(received=6,requested=6),flow=dict(best=[]),live=[])
def quote(ts,p,tk="77"):
    return dict(symbolToken=tk,ltp=p,exchange="MCX",exchFeedTime=str(ts),close=100)

class Board(unittest.TestCase):
    def test_both_sides_all_markets(self):
        rows=make()["rows"]
        self.assertEqual(len(rows),6)
        self.assertEqual({(c["side"],c["segment"]) for c in rows},{(s,m) for s in ["CE","PE"] for m in ["INDEX","STOCK","MCX"]})
        self.assertEqual({c["src"] for c in rows},set(r.GAMMA))
        self.assertTrue(all(c["ltp"]==102 for c in rows))
        self.assertEqual(rows,sorted(rows,key=lambda c:-c["q"]))
    def test_session(self):
        self.assertEqual(len(make(mcx=False)["rows"]),4)
        self.assertEqual(len(make(nse=False)["rows"]),2)
        self.assertFalse(make(nse=False,mcx=False)["rows"])
        now=pd.Timestamp("2026-12-23 20:30")
        self.assertEqual(len(make([call(i,time="20:20") for i in range(6)],nse=False,now=now)["rows"]),2)
    def test_invalid(self):
        for f in [dict(side="FUT"),dict(expiry="2026-12-19"),dict(age=54,time="09:30"),
                  dict(status="T1 HIT"),dict(hits=["T1"]),dict(time="11:12"),dict(token=None),
                  dict(status="SL HIT"),dict(lot=None),dict(strike=None),dict(targets=[101]),dict(sl=105)]:
            self.assertFalse(make([call(**f)])["rows"],f)
        for x in [None,0,90,107,131,float("nan"),float("inf")]:
            self.assertFalse(make(observed=lambda *a:x)["rows"])
    def test_risk(self):
        for x in [dict(lot=300),dict(shadow=True),dict(grade="C"),dict(targets=[]),dict(desk={"verdict":"SKIP"})]:
            c=make([call(**x)])["rows"][0]
            self.assertTrue(c["watch"]);self.assertLess(c["q"],8)
    def test_merged(self):
        a=call(source="Weak",sources=["Weak",r.GAMMA[0]])
        self.assertTrue(make([a])["rows"][0]["hw"])
        for rr in ([call(shadow=True),call()],[call(),call(shadow=True)]):
            result=make(rr)["rows"];self.assertEqual(len(result),1);self.assertFalse(result[0]["watch"])
    def test_proven(self):
        for win,net,n,hw in [(70,-20590,30,False),(80,27000,5,True),(100,900,1,False),(60,0,15,False)]:
            p={"recent":{r.GAMMA[0]:dict(n=n,win=win,net=net)}}
            a=make([call()],proven=p)["rows"][0]
            self.assertEqual(a['hw'],hw)
            if net<0:self.assertTrue(a['watch'])
    def test_event(self):
        z=dict(time="11:00",symbol="STOCKPE",side="SELL",date=str(t.date()),move=-.7,mult=4,opt=call(3))
        self.assertTrue(make([],early=[z])["rows"][0]["watch"])
        z["opt"]["side"]="CE";self.assertFalse(make([],early=[z])["rows"])
    def test_snapshot(self):
        a=unit()
        with patch.object(ff,"clock",lambda:t):
            a.TCC.update(day=str(t.date()),d=make(),t=time.time())
            self.assertFalse(a._top_safe()["rows"])
            a.FAST_Q["MCX","1"]=time.time(),102
            self.assertEqual(len(a._top_safe()["rows"]),1)
            a.TCC["t"]-=23;self.assertTrue(a._top_safe()["pending"])
    def test_mcx_tape(self):
        for sign,kind in [(-1,"CRASH"),(1,"SURGE")]:
            mw._TAPE.clear();mw.FUTURES.clear()
            start=pd.Timestamp("2026-12-23 20:11:02")
            for i in range(3):
                ts=start+pd.Timedelta(seconds=10*i)
                mw.update({"77":"GOLD"},{"77":quote(ts,100+i*sign*1.1)},ts,["GOLD"])
                if i==1:id0=mw.tape(ts)[1][0]["id"]
            self.assertEqual(mw.tape(ts)[1][0]["kind"],kind)
            self.assertEqual(mw.tape(ts)[1][0]["id"],id0)
            self.assertEqual(mw.tape(ts+pd.Timedelta(seconds=55)),({},[]))
            mw.update({"78":"GOLD"},{"78":quote(ts,100,"78")},ts,["GOLD"])
            self.assertFalse(mw.tape(ts)[1])
    def test_rotation(self):
        pool={i:dict(priority=i<40,mcx_watch=40<=i<64,mover=64<=i<90) for i in range(150)}
        batches=[ff.batch(pool,i) for i in range(15)]
        self.assertEqual(set().union(*batches),set(pool))
        self.assertTrue(all(len(b)==50 for b in batches))
    def test_migration(self):
        with tempfile.TemporaryDirectory(dir=".") as d, patch.object(v4,"SET_FILE",Path(d)/"a"):
            v4.SET_FILE.write_text(json.dumps({"monitor_v226":True,"strategies":dict.fromkeys(v4.STRATS,False),"auto_trading":True}))
            self.assertTrue(all(v4.settings()["strategies"].values()))
            self.assertFalse(v4.settings()["auto_trading"])
            v4.save_settings({"strategies":{"GAMMA":False}})
            self.assertFalse(v4.settings()["strategies"]["GAMMA"])
    def test_quotes(self):
        from krt import instruments
        ag=Mock();ag.paused.return_value=False
        a=unit(get_angel=lambda:ag)
        with patch.object(ff,"clock",lambda:t),patch.object(instruments,"load",lambda *a:dict(eq={"TEST":"1"})):
            for stamp,ok in [("2026-12-22 15:29:59",False),("",False),(str(t),True)]:
                ag.quotes.return_value={"1":dict(ltp=11,exchange="NSE",exchFeedTime=stamp)}
                self.assertEqual(bool(a._fa_quote_fill(["TEST"])),ok)
            a.TICK.update(items={"NIFTY":dict(ltp=120,stamp="2026-12-22 15:29:59")})
            self.assertIsNone(a._intel_ltp("NIFTY","INDEX",{})[0])
    def test_health(self):
        with patch.dict(sys.modules,{"krt.telegram":SimpleNamespace(send=lambda *a:None)}):
            from krt import calls as cl
            d={"calls":{"a":call(sources=[r.GAMMA[0],r.GAMMA[1]])}}
            with patch.object(cl,"PROVEN",{"t":0,"set":set()}),patch.object(cl,"strategy_tiers",lambda *a:{r.GAMMA[0]:dict(tier="RETIRED")}):
                C={x["source"]:x for x in cl.module_health(d,t)}
                self.assertEqual(C[r.GAMMA[0]]["today"],1)
                self.assertIn("merged",C[r.GAMMA[1]]["status"])
                self.assertNotIn("removed",C[r.GAMMA[0]]["status"])
    def test_candidates_after_failure(self):
        result=make([call(targets=[{"px":3}]),call(4)])
        self.assertEqual(len(result['rows']),1)
        self.assertEqual(result['rows'][0]['symbol'],"GOLD")
    def test_producer_to_http(self):
        import krt
        from krt import riser, spider
        with patch.dict(sys.modules,{"krt.telegram":SimpleNamespace(send=lambda *a:None)}):
            from krt import calls
        env=unit(SPD={},FAST_INFO=dict(at=time.time(),received=6),FAST_HEALTH={},RW0={},LOOP_ERR={},
                 movers_now=lambda:dict(events=[]),_goki_safe=lambda t:[],load_settings=lambda:{},
                 rise_ctx=lambda syms:dict(nifty=0,n15=0,n30=0,nfx={},pct={"STOCKTEST":1,"STOCKPE":-1}),
                 opt_quotes=Mock(side_effect=AssertionError("No extra quote request")))
        rows=[call(i) for i in range(6)]
        for c in rows:
            env.FAST_Q[r.identity(c)]=(time.time(),102.)
        live=[dict(c,ltp=102.,state="STRONG",chg3m=6) for c in rows]
        with patch.object(ff,"clock",lambda:t),patch.object(krt,"bigvol",SimpleNamespace(EARLY={}),create=True),\
             patch.object(krt,"crash",SimpleNamespace(STATE={}),create=True),\
             patch.object(calls,"PROVEN",dict(recent=dict.fromkeys(r.GAMMA,record))),\
             patch.dict(riser.STATE,dict(live=live,day=str(t.date()),stamp=t)),\
             patch.object(mw,"tape",lambda now:({"GOLD":{"pct":.6},"SILVER":{"pct":-.6}},[])),\
             patch.object(calls.STORE,"load",side_effect=AssertionError("read lock on HTTP")):
            env.top_calls(rows,t)
            snap=env.rising_live()
            self.assertEqual(snap["version"],"v243")
            self.assertEqual(len(snap["top"]["rows"]),6)
            env.FAST_Q.clear()
            self.assertFalse(env.rising_live()["top"]["rows"])
    def test_daily_watch_kept(self):
        from krt import spider
        src=spider.WL_RULES[0]
        with patch.object(spider,"wl_rule",lambda *args:src):
            record=spider.elite_sources([call(status="SL HIT",pnl_lot=-100) for _ in range(9)],[],str(t.date()))
        self.assertTrue(record[src["label"]]["review"])
        self.assertFalse(record[src["label"]]["off"])
    def test_configuration(self):
        s=unit(angel_configured=lambda:False,STATE={},GU={})
        self.assertEqual(set(s.scanner_runs(t)),set(r.GAMMA))
        self.assertTrue(all("pending" in msg for msg in s.scanner_runs(t).values()))

if __name__=="__main__":
    if len(sys.argv)==2 and sys.argv[1].endswith(".json"):
        Path(sys.argv[1]).write_text(json.dumps(fixture()),encoding="utf8")
    else: unittest.main()
