"""v242: a premium that moved after the snapshot must stay on screen with its latest fresh price."""
import sys, time, unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from tests.test_v241 import unit, make, t, ff

class MovingPremium(unittest.TestCase):
    def test_moved_price_kept(self):
        a=unit()
        with patch.object(ff,"clock",lambda:t):
            snap=make()
            a.TCC.update(day=str(t.date()),d=snap,t=time.time())
            for x in snap["rows"]:
                a.FAST_Q[x["exch"],x["token"]]=time.time(),108.5   # moved +6% after the snapshot
            rows=a._top_safe()["rows"]
            self.assertTrue(rows)
            self.assertTrue(all(x["ltp"]==108.5 for x in rows))
    def test_sl_broken_or_t1_hit_dropped(self):
        a=unit()
        with patch.object(ff,"clock",lambda:t):
            snap=make(); a.TCC.update(day=str(t.date()),d=snap,t=time.time())
            for x in snap["rows"]:
                a.FAST_Q[x["exch"],x["token"]]=time.time(),x["sl"]-1
            self.assertFalse(a._top_safe()["rows"])
            for x in snap["rows"]:
                a.FAST_Q[x["exch"],x["token"]]=time.time(),x["targets"][0]
            self.assertFalse(a._top_safe()["rows"])
    def test_stale_quote_dropped(self):
        a=unit()
        with patch.object(ff,"clock",lambda:t):
            snap=make(); a.TCC.update(day=str(t.date()),d=snap,t=time.time())
            for x in snap["rows"]:
                a.FAST_Q[x["exch"],x["token"]]=time.time()-60,103
            self.assertFalse(a._top_safe()["rows"])
    def test_no_exact_equal_filters_left(self):
        s=Path("server.py").read_text(encoding="utf8")
        self.assertNotIn('_observed(r["exch"],r["token"])==r["ltp"]',s)
        self.assertNotIn('==FF.price(r.get("ltp"))',s)
        self.assertNotIn('_observed(r.get("exch"), r.get("token")) != r.get("ltp")',s)

if __name__=="__main__": unittest.main()
