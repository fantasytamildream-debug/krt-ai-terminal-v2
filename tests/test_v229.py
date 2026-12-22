"""Regression coverage for the two original analysis tabs. Zero external requests."""
import ast
import contextlib
import json
import os
import re
import sys
import threading
import time
import traceback
import unittest
from collections import OrderedDict
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch, Mock
import numpy as np
import pandas as pd

if __name__ == "__main__":
    sys.path.insert(0,str(Path.cwd()))
from krt import fastfeed as FF, pulse as PULSE

def candles(idx):
    a=np.arange(len(idx),dtype="float64")
    p=120+.03*a+np.sin(a/4)+2*np.cos(a/12)
    return pd.DataFrame(dict(open=p-.2,low=p-.7,high=p+.6,close=p,volume=10000+60*(a%20)),index=idx)

def harness(root):
    # Load the production handler and its analysis functions, with no real app startup.
    tree=ast.parse(Path("server.py").read_text(encoding="utf8"))
    keep=set("""_py _nan_safe _json _fa_available _fa_window _fa_row fa_request fa_build fa_view fa_stock fa_lookup
            _hd_session_day intel_get intel_live intel_telegram intel_shot _intel_ltp _mkt_hours""".split())
    tree.body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in keep
               or isinstance(n,ast.ClassDef) and n.name=="H"]
    now=pd.Timestamp("2026-12-22 11:10")
    daily=candles(pd.bdate_range(end="2026-12-21",periods=620))
    idx=[day+pd.Timedelta(hours=9,minutes=15+5*i) for day in pd.bdate_range(end=now.normalize(),periods=9)
         for i in range(75) if day+pd.Timedelta(hours=9,minutes=20+5*i)<=now]
    fives=candles(pd.DatetimeIndex(idx))
    inst=dict(fno=["DEMO"],eq={"DEMO":"42"},mcx_fut={"GOLD":["7"]})
    agent=Mock()
    agent.paused.return_value=0
    agent.quotes.return_value={}
    agent.candles.return_value=daily
    env=dict(globals(),BaseHTTPRequestHandler=object,ROOT=root,ANGEL=agent,STATE={},TICK={},get_angel=lambda:agent,
             FA_FILE=root/"fa.pkl",FA_WAKE=threading.Event(),_bg_heavy_ok=lambda:True,SEC_EXTRA={},
             FA=dict(R=None,busy=False,done=0,total=0,built=None,day=None,lists=None,err=None,lock=threading.Lock()),
             now_ist=lambda:now,real_hms=lambda:"11:10:00",_interactive=contextlib.nullcontext,
             HD=dict(daily={"DEMO":daily},nifty=daily),hist_daily=lambda s:(daily,"fixture"),_fa_hist=lambda *a:(daily,False),
             load_inst=lambda *_:inst,_wt_frame=Mock(return_value=fives),angel_configured=lambda:True,
             market_open=lambda t:True,INTEL=dict(cache={},shot_n=0,shot_day=None),INDEX4=[],WT_IDX=["NIFTY"],
             WT_MCX=["GOLD","ZINC"],pat_option_plan=lambda *a,**k:None)
    exec(compile(tree,"server.py","exec"),env)
    h=env["H"]()
    h._send=lambda code,body:(code,json.loads(body))
    h._auth_ok=lambda:True
    h._deny=lambda:(401,{})
    def request(url,payload=None):
        h.path=url
        h._body=lambda:payload
        return h._do_GET() if payload is None else h._do_POST()
    return env,h,request

class Tabs(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(tmp.cleanup)
        self.e,self.h,self.req=harness(Path(tmp.name))
        for p in [patch.object(FF,"_FRAMES",OrderedDict()),patch.dict(sys.modules,{"krt.money":SimpleNamespace(SECTOR={}),
                  "krt.store":SimpleNamespace(Store=Mock())})]:
            p.start()
            self.addCleanup(p.stop)

    def test_market_search(self):
        env=self.e
        self.assertFalse(self.req("/api/fnoadv?build=1")[1]["busy"])
        self.assertFalse(env["FA_WAKE"].is_set())
        self.assertIn("15:45",self.req("/api/fnoadv")[1]["wait"])
        out=self.req("/api/fnoadv?sym=demo")[1]
        self.assertTrue(out["ok"],out.get("msg"))
        self.assertTrue(out["single"])
        self.assertEqual(out["stock"]["symbol"],"DEMO")
        self.assertFalse(env["FA"]["R"])
        self.assertFalse(self.req("/api/fnoadv?sym=BAD")[1]["ok"])

    def test_after_close(self):
        e=self.e
        e["now_ist"]=lambda:pd.Timestamp("2026-12-22 15:44")
        self.assertFalse(e["fa_request"]())
        e["now_ist"]=lambda:pd.Timestamp("2026-12-22 15:45")
        self.assertTrue(self.req("/api/fnoadv?build=1")[1]["busy"])
        self.assertTrue(e["FA_WAKE"].is_set())
        e["FA_WAKE"].clear()
        e["fa_build"]()
        data=self.req("/api/fnoadv")[1]
        self.assertFalse(data.get("err"),data.get("err"))
        self.assertIn("DEMO",data["all"])
        self.assertIn("best",data["lists"])
        self.assertEqual(len(self.req("/api/fnoadv?sym=DEMO")[1]["bars"]),500)
        self.assertTrue(e["FA_FILE"].exists())
        e["_fa_hist"]=lambda *a:(None,False)
        e["fa_build"]()
        self.assertEqual(self.req("/api/fnoadv")[1]["all"],["DEMO"])

    def test_analysis_and_refresh(self):
        self.assertIn("DEMO",self.req("/api/intel?list=1")[1]["fno"])
        self.assertIn("ZINC",self.req("/api/intel?list=1")[1]["mcx"])
        for sym in ["DEMO","NIFTY","GOLD"]:
            first=self.req("/api/intel?sym="+sym)[1]
            self.assertTrue(first.get("ok"),first.get("msg"))
            self.assertEqual(first["header"]["symbol"],sym)
            self.assertIn("bull",first)
            self.assertIn("bear",first)
            self.assertIn("calls",first)
            self.assertFalse(any("TAKE NOW" in x["verdict"] for x in first["calls"]))
            nxt=self.req("/api/intel?sym="+sym)[1]
            self.assertTrue(nxt["telegram"])
        self.assertEqual(self.e["_wt_frame"].call_count,3)
        self.assertFalse(self.req("/api/intel?sym=BAD")[1]["ok"])

    def test_auth_and_missing_key(self):
        with patch.dict(os.environ,{"ANTHROPIC_API_KEY":""}):
            self.assertIn("ANTHROPIC_API_KEY",self.req("/api/intel/shot",{"b64":""})[1]["msg"])
        self.h._auth_ok=lambda:False
        for url in ("/api/fnoadv","/api/intel?list=1"):
            self.assertEqual(self.req(url)[0],401)
        self.assertEqual(self.req("/api/intel/shot",{})[0],401)

    def test_menu(self):
        html=Path("web/index.html").read_text(encoding="utf8")
        nav=html.split('<nav class="tabs"')[1].split("</nav>")[0]
        ids=re.findall('data-p="([^"]+)"',nav)
        self.assertEqual(ids[:7],["cl","pt","tri","cc","fa","ki","agent"])
        for code in ids:
            self.assertEqual(html.count('id="p-'+code+'"'),1,code)
        self.assertNotIn('href="#risingTop"',nav)
        self.assertIn('let RNF="GOOD"',html)
        self.assertIn("premium climbing list",html)

if __name__=="__main__":
    unittest.main()
