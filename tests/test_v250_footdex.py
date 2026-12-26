"""v250: footprint எளிய view (simple Tamil verdict per candle)."""
import os, re, unittest
JS = open(os.path.join(os.path.dirname(__file__), "..", "web", "footdex.js"), encoding="utf-8").read()

class T(unittest.TestCase):
    def test_simple_view_present(self):
        for k in ("function fpStory", "function fpSimple", "Buyers ஜெயிச்சாங்க", "Sellers ஜெயிச்சாங்க", "எளிய view", "எண்கள் view"):
            self.assertIn(k, JS)
    def test_default_simple_and_toggle_saved(self):
        self.assertIn("fpv:ls.get('fpv','simple')", JS)
        self.assertIn("ls.set('fpv',ST.fpv)", JS)
    def test_meter_css(self):
        self.assertIn("#p-footdex .meter{display:flex", JS)
    def test_honest_label(self):
        self.assertIn("ESTIMATED footprint · paper only", JS)
        self.assertNotRegex(JS, r"100%\s*win|guaranteed")

class T2(unittest.TestCase):
    def test_candle_drawn_in_simple_view(self):
        self.assertIn("function fpCandleSVG", JS); self.assertIn("function fpStrip", JS)
        self.assertIn("+fpStrip(all)", JS); self.assertIn("fpCandleSVG(col,", JS)

if __name__ == "__main__":
    unittest.main()
