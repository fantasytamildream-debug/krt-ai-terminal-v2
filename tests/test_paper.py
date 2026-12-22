"""Offline paper tests. No Telegram, broker session, files or external services."""
import ast
import sys
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch
import pandas as pd
from krt import paper as P
with patch.dict(sys.modules,{"krt.telegram":SimpleNamespace(send=Mock())}):
    from krt import calls as C


class Paper(TestCase):
    def setUp(self):
        self.now = pd.Timestamp("2026-12-22 12:22:00")
        self.row = dict(symbol="NIFTY",token="532",side="PE",strike=25400,exch="NFO",
                        contract="NIFTY29DEC2625400PE",lot=65,lots=2,ltp=500,
                        expiry="2026-12-29",request_id="unit-123")
        self.q = dict(symbolToken="532",ltp=51,exchFeedTime="22-Dec-2026 12:21:59",
                      exchange="NFO",tradingSymbol=self.row["contract"])
        self.ag = SimpleNamespace(interactive=nullcontext,paused=Mock(return_value=False),
                                  quotes=Mock(side_effect=lambda req:{"532":self.q}))
        self.db = dict(calls={},published={})
        self.store = SimpleNamespace(data=self.db,load=lambda:self.db,save=Mock(),dirty=False,
                                     load_failed=False,remote=False,error=None)
        for p in [patch.object(C,"STORE",self.store),patch.object(C,"tg",Mock()),
                  patch.object(C,"load_settings",lambda:{}),patch.object(P,"clock",lambda:self.now)]:
            p.start()
            self.addCleanup(p.stop)

    def submit(self, action="pick", data=None):
        return P.submit(C, action, self.row if data is None else data, lambda:self.ag,
                        lambda:{"opts":{"NIFTY":[["532",self.row["contract"],"2026-12-29",25400,"PE",65,"NFO"]]}})

    def test_get_book_without_scan(self):
        entry=self.submit()
        self.assertTrue(entry["ok"],entry)
        self.assertEqual(entry["call"]["entry"],51)
        self.assertEqual(entry["call"]["lots"],2)
        self.assertLessEqual(entry["call"]["risk"],2500)
        for i in range(400):
            self.db["calls"][str(i)]=dict(id=i,kind="OTHER")
        r=P.book(C)
        self.assertEqual(len(r["rows"]),1)
        self.assertEqual(r["rows"][0]["quote_age"],1)
        self.assertNotIn("request_id",r["rows"][0])
        self.store.load_failed=True
        self.assertTrue(P.book(C)["partial"])
        self.ag.quotes.assert_called_once()

    def test_partial_option_resolved_before_quote(self):
        row=dict(symbol="NIFTY",token=532,strike=25400,side="PE",lot=None)
        self.assertTrue(self.submit(data=row)["ok"])
        self.ag.quotes.assert_called_once_with({"NFO":["532"]})
        self.assertFalse(self.submit(data=dict(row,exch="BFO"))["ok"])
        self.assertFalse(self.submit(data=dict(row,side="CE"))["ok"])

    def test_quote_validation(self):
        for change in [dict(exchange="MCX"),dict(symbolToken="1"),dict(ltp=float("nan")),
                       dict(exchFeedTime=""),dict(tradingSymbol="OTHER"),dict(exchFeedTime="22-Dec-2026 12:20:00"),
                       dict(exchFeedTime="2026-12-21 12:22:00"),dict(exchFeedTime="2026-12-22 12:23:01")]:
            self.assertIsNone(P.quote(self.row,dict(self.q,**change),self.now),change)
        self.assertIsNotNone(P.quote(self.row,dict(self.q,exchFeedTime="2026-12-22T06:52:00Z"),self.now))
        self.ag.paused.return_value=True
        self.assertFalse(self.submit()["ok"])
        self.ag.quotes.assert_not_called()
        self.assertFalse(self.db["calls"])

    def test_ltp_and_stale_quote(self):
        cid=self.submit()["id"]
        c=self.db["calls"][cid]
        self.q.update(ltp=55,exchFeedTime="2026-12-22 12:22:00")
        self.assertEqual(C.fast_track(self.ag,self.now),1)
        self.assertEqual(c["pnl_lot"],260)
        self.q.update(ltp=1,exchFeedTime="2026-12-22 12:21:55")
        self.assertEqual(C.fast_track(self.ag,self.now),0)
        self.assertFalse(self.submit("exit",{"id":cid})["ok"])
        self.assertEqual(c["ltp"],55)
        self.assertEqual(c["status"],"OPEN")

    def test_retry_reentry_and_rescan(self):
        entry=self.submit()
        cid=entry["id"]
        self.assertEqual(self.submit()["id"],cid)
        self.ag.quotes.assert_called_once()
        newer=dict(self.row,request_id="unit-124")
        self.assertFalse(self.submit(data=newer)["ok"])
        self.q["ltp"]=54
        out=self.submit("exit",{"id":cid})
        self.assertEqual(out["call"]["pnl_lot"],195)
        self.assertEqual(self.submit()["id"],cid)
        self.assertEqual(self.submit()["call"]["status"],"MANUAL EXIT")
        new=self.submit(data=newer)
        self.assertTrue(new["ok"],new)
        self.assertNotEqual(new["id"],cid)
        C.update_calls(self.ag,self.now,self.now,False,[],[],[],[],[],add=False)
        self.assertEqual(len(P.book(C)["rows"]),2)
        self.assertEqual(self.db["calls"][cid]["exit"],54)

    def test_cancel_and_reenter(self):
        x=self.submit()
        y=self.submit("cancel",{"id":x["id"]})
        self.assertTrue(y["ok"])
        self.assertEqual(y["call"]["status"],"CANCELLED")
        self.assertFalse(self.submit("exit",{"id":x["id"]})["ok"])
        self.assertFalse(self.submit("cancel",{"id":x["id"]})["ok"])
        self.assertTrue(self.submit(data=dict(self.row,request_id="unit-125"))["ok"])
        self.assertEqual(len(self.db["calls"]),2)

    def test_stop_loss(self):
        cid=self.submit()["id"]
        self.q["ltp"]=30
        C.fast_track(self.ag,self.now)
        self.assertEqual(self.db["calls"][cid]["status"],"SL HIT")
        self.assertEqual(self.db["calls"][cid]["pnl_lot"],-1365)
        self.assertEqual(self.store.save.call_count,2)
        C.tg.assert_not_called()

    def test_time_exit(self):
        cid=self.submit()["id"]
        self.now=pd.Timestamp("2026-12-22 15:20:01")
        self.q.update(ltp=52,exchFeedTime=str(self.now))
        C.fast_track(self.ag,self.now)
        self.assertEqual(self.db["calls"][cid]["status"],"EOD EXIT")
        self.assertFalse(self.submit(data=dict(self.row,request_id="unit-126"))["ok"])

    def test_http_routes(self):
        tree=ast.parse(Path("server.py").read_text(encoding="utf8"))
        names=("_do_GET","_do_POST")
        for fn in (f for f in ast.walk(tree) if isinstance(f,ast.FunctionDef) and f.name in names):
            route="/api/paper-book" if fn.name=="_do_GET" else "/api/pick"
            block=next(x for x in fn.body if isinstance(x,ast.If) and route in ast.unparse(x.test))
            auth=next(x for x in fn.body if isinstance(x,ast.If) and "_auth_ok" in ast.unparse(x.test))
            self.assertLess(auth.lineno,block.lineno)
            fn.body=[block]
            ns=dict(_json=lambda j:j, _snap_put=lambda call:None, get_angel=lambda:self.ag,d=self.row)
            exec(compile(ast.Module(body=[fn],type_ignores=[]),"server.py","exec"),ns)
            obj=SimpleNamespace(path=route,_send=lambda code,data:(code,data))
            code,result=ns[fn.name](obj)
            self.assertEqual(code,200)
            self.assertTrue(result["ok"],result)
