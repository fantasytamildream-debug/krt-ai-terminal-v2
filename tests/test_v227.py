"""Offline, synthetic strategy review, UI feed and recovery checks. No market access."""
import ast
from datetime import datetime, timedelta
import json
from pathlib import Path
import sys
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch, Mock
from krt import adaptive as A, fastfeed as FF

START = datetime(2026,11,2)


def row(day, i, ce_wins=True, **changes):
    d=(START+timedelta(days=day)).date().isoformat()
    name="ABC"+str(i)
    win=(i<2)==ce_wins
    r=dict(date=d,time=f"10:{10+i:02d}",exit_time=d+" 10:50",status="T3 DONE" if win else "SL HIT",
           id=f"{d}|{i}",symbol=name,side="CE" if i<2 else "PE",token=str(500+i),
           source="Trial module",exch="NFO",entry=100,sl=84,lot=100,targets=[110,120,130],strike=800,
           exit=110 if win else 84, pnl_lot=1000 if win else -1600,charges=60)
    return {**r,**changes}


def batch(start,n,ce_wins=True):
    return [row(d,i,ce_wins) for d in range(start,start+n) for i in range(4)]


def cutoff(n):
    return START+timedelta(days=n,hours=9)


HIST=batch(0,12)
KEY=A.group(HIST[0])
TREE=ast.parse((Path(__file__).resolve().parents[1]/"server.py").read_text(encoding="utf8"))


def funcs(*names, **args):
    tree=ast.Module(body=[f for f in TREE.body if isinstance(f,ast.FunctionDef) and f.name in names],type_ignores=[])
    env=dict(time=time,FF=FF,**args)
    exec(compile(tree,"server.py","exec"),env)
    return SimpleNamespace(**env)


class Adaptive(unittest.TestCase):
    def setUp(self):
        self.ss=A.SNAPSHOT,A.FEED
        A.SNAPSHOT,A.FEED={},{}
    def tearDown(self):
        A.SNAPSHOT,A.FEED=self.ss

    def test_heldout_and_future_are_distinct(self):
        r=A.review(HIST,{},cutoff(12))
        g=r["groups"][KEY]
        self.assertEqual((g["mode"],g["rule"]),("TRIAL","ce"))
        self.assertEqual(g["progress"]["base"]["n"],0)
        self.assertEqual(A.preference(HIST[0],r),0)
        self.assertEqual(g["holdout"]["pick"]["n"],10)
        self.assertEqual(r["plans"][KEY]["train_n"],28)
        same=A.review(list(reversed(HIST)),{},cutoff(12))
        self.assertEqual(same["plans"],r["plans"])

    def test_new_data_required_and_persistence(self):
        plan=json.loads(json.dumps(A.review(HIST,{},cutoff(12))["plans"]))
        check=A.review(HIST+batch(12,3),plan,cutoff(15))
        self.assertEqual(check["groups"][KEY]["mode"],"TRIAL")
        active=A.review(HIST+batch(12,4),plan,cutoff(16))
        self.assertEqual(active["groups"][KEY]["mode"],"ACTIVE")
        self.assertEqual(A.preference(row(16,0),active),1)
        self.assertEqual(A.preference(row(16,2),active),-1)
        self.assertEqual(A.preference(row(16,0,symbol="NIFTY"),active),0)
        self.assertEqual(plan[KEY]["mode"],"TRIAL")
        self.assertEqual(A.review(HIST+batch(12,4),active["plans"],cutoff(16))["plans"],active["plans"])

    def test_rollback_and_no_immediate_reuse(self):
        plan=A.review(HIST,{},cutoff(12))["plans"]
        active=A.review(HIST+batch(12,4),plan,cutoff(16))
        current=HIST+batch(12,4)+batch(16,3,False)
        result=A.review(current,active["plans"],cutoff(19))
        self.assertEqual(result["groups"][KEY]["mode"],"ROLLBACK")
        self.assertEqual(A.preference(row(19,0),result),0)
        self.assertEqual(A.review(current,result["plans"],cutoff(20))["plans"],result["plans"])

    def test_no_selection_on_validation_reversal(self):
        stats=A.review(batch(0,7)+batch(7,5,False),{},cutoff(12))
        self.assertEqual(stats["groups"][KEY]["mode"],"REVIEW")
        self.assertFalse(stats["plans"])

    def test_no_optimization_with_small_samples(self):
        self.assertEqual(A.review(HIST[:6],{},cutoff(12))["groups"][KEY]["mode"],"LEARNING")
        self.assertFalse(A.review(HIST[:34],{},cutoff(12))["plans"])

    def test_fee_accounting(self):
        self.assertEqual(A.net({"net_lot":200,"charges":50,"pnl_lot":250}),(200,False))
        self.assertEqual(A.net({"pnl_net":150,"charges":50}),(150,False))
        self.assertEqual(A.net({"pnl_lot":40}),(-20,True))
        self.assertEqual(A.net({"pnl_lot":100},lambda c:70),(30,False))
        self.assertEqual(A.net({"pnl_lot":float("nan")}), (None,False))
        self.assertEqual(A.review([row(1,0,pnl_lot=50)],{},cutoff(2))["groups"][KEY]["stats"]["wins"],0)

    def test_no_open_or_future_leakage(self):
        c=row(2,0)
        wrong=[row(2,1,status="OPEN"),row(2,2,status="VOID"),row(2,3,status="CANCELLED"),
               row(2,4,exit_time="2026-11-05 11:00"),row(2,5,exit_time=None),row(2,6,hold_days=1),
               row(2,7,exit_time="09:35"),row(2,8,exit_time="12:10"),row(2,9,shadow_code="Q_DUP_ANY"),
               row(2,10,status="T1 HIT"),row(2,11,exit=None),row(2,12,kind="PICK")]
        r=A.review([c,dict(c,id="alias"),c]+wrong,{},c["date"]+" 12:00")
        self.assertEqual(r["sample"],1)

    def test_risk_and_drawdown(self):
        s=A.stats([dict(start=str(i),pnl=p) for i,p in enumerate((100,-70,-60,80))])
        self.assertEqual((s["wins"],s["net"],s["dd"],s["win"]),(2,50,130,50))
        self.assertLess(s["lower"],50)
        a=[dict(pnl=p,start=str(i)) for i,p in enumerate([1000]*9+[-100])]
        b=[dict(pnl=p,start=str(i)) for i,p in enumerate([10]*8)]
        self.assertFalse(A.better({"base":A.stats(a),"pick":A.stats(b)},8))

    def test_trident_rising_and_shadow(self):
        a=row(1,0,market="NIFTY",engine="INDEX",lead="Price momentum",exit_time=None,closed_at="10:52",pnl=1000)
        b=row(1,1,src_rise="Movers",closed="10:52",exit_time=None,pnl_net=1000)
        c=row(1,2,shadow=True,shadow_code="Q_MODULE_PAUSED")
        r=A.review([a,b,c],{},cutoff(2))
        self.assertEqual(r["sample"],3)
        self.assertIn("Trident",A.group(a))
        self.assertEqual(A.source(b),"Rising Jackpot")
        self.assertEqual(r["groups"][KEY]["shadow"],1)

    def test_paper_signals_continue_without_grade_or_entry_override(self):
        new=[row(4,i,status="OPEN",shadow=True,shadow_code="Q_MODULE_PAUSED") for i in range(5)]
        new.append(row(4,7,status="OPEN",desk={"verdict":"SKIP"}))
        new.append(row(4,8,status="OPEN",lot=9999))
        day=new[0]["date"]
        obs=lambda e,t:100
        u=funcs("_paper_stream",_observed=obs,market_open=lambda t:True)
        u._paper_stream(new,cutoff(4)+timedelta(hours=2),"2 stop losses")
        panel=A.panel(day,True,obs)
        self.assertEqual(len(panel["paper"]),7)
        self.assertEqual(panel["guard"],"2 stop losses")
        self.assertEqual({x["reason"] for x in panel["paper"]},{"Risk > ₹2,500","Desk SKIP","Monitor"})
        self.assertEqual(A.panel(day,False,obs)["paper"],[])
        self.assertEqual(A.panel(day,True,lambda e,t:None)["paper"],[])
        self.assertEqual(A.panel("2026-12-31",True,obs)["paper"],[])
        self.assertEqual(A.paper_rows(new,day,obs,{},False),[])
        self.assertFalse(any(x.get("tier") for x in panel["paper"]))
        json.dumps(panel,allow_nan=False)

    def test_server_can_start_and_restore_trials(self):
        data={"calls":{c["id"]:c for c in HIST}}
        store=SimpleNamespace(data=data,load=lambda:data,load_failed=False,dirty=False)
        stub={"krt.calls":SimpleNamespace(STORE=store,CALLS_LOCK=threading.Lock()),"krt.ai":SimpleNamespace(charges=lambda c:60)}
        u=funcs("adaptive_review")
        with patch.dict(sys.modules,stub),patch.object(FF,"clock",return_value=cutoff(12)):
            u.adaptive_review()
            self.assertTrue(store.dirty)
            self.assertEqual(data["adaptive_v227"][KEY]["mode"],"TRIAL")
            store.dirty=False
            u.adaptive_review()
            self.assertFalse(store.dirty)
            self.assertEqual(A.current()["header"]["counts"]["TRIAL"],1)
            A.SNAPSHOT["published"]-=300
            self.assertFalse(A.current())
            store.load_failed=True
            with self.assertRaises(RuntimeError):
                u.adaptive_review()
            self.assertFalse(store.dirty)

    def test_tier_integrity(self):
        u=funcs("flow_grade", _agent_doc=lambda:[], WT_IDX=set(), FLOW_CFG=dict(best_min=7,good_min=5,nse_last="14:00",max_day=20),
                BSA=dict(seen={"a","b","c"}), BS=dict(seen=set()), FR=dict(day="DAY",list=[dict(symbol="N",side="CE",status="OPEN")]),
                _track_prem=lambda *a,**kw:False)
        base=dict(symbol="N",side="CE",checks=[["x",True]]*7,rr2=2.2,ctx={"market_ok":True,"sector":{"ok":True},"crowd":{"ok":True}})
        rows=[dict(base,key="a",pref=-1),dict(base,key="b",pref=1),dict(base,key="c",pref=1,ctx={})]
        got=u.flow_grade({"best":rows},{},"DAY","11:00")["best"]
        self.assertEqual([(g["key"],g["tier"]) for g in got],[("b","BEST"),("a","BEST"),("c","GOOD")])

    def test_gross_small_win_net_loss(self):
        u=funcs("spider_record",SPIDER_V198="2026-10-30",now_ist=lambda:cutoff(0))
        x=row(0,0,pnl_lot=30,charges=60)
        d={"spider_silver":[dict(x,src="calls")]}
        r=u.spider_record(d,[x],[])["all"]
        self.assertEqual(r["wins"],1)
        self.assertEqual(r["after_cost"]["wins"],0)
        self.assertEqual(r["after_cost"]["net"],-30)

    def test_gamma_watch_expiry_and_recovery(self):
        now=FF.clock().normalize()+timedelta(hours=11)
        u=funcs("_gu_paper",GU={"data":{"day":str(now.date()),"signals":[dict(time="10:55",tier="STRONG WATCHLIST"),
                dict(time="10:20",tier="WATCHLIST"),dict(time="10:55",tier="PRO ENTRY")]}})
        out=u._gu_paper(now)
        self.assertEqual(len(out),1)
        self.assertTrue(out[0]["observe"])
        self.assertFalse(u._gu_paper(now+timedelta(days=1)))


if __name__=="__main__":
    unittest.main()
