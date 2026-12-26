"""v249 footprint synced with Angel candles: forming candle has a footprint, columns keyed by the same candle time."""
import subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent)); sys.path.insert(0, str(Path(__file__).resolve().parent))
import pandas as pd
import test_v246_footdex as V
from krt import footdex as F, footdex_pro as FP


def test_forming_candle_in_footprint_and_completed_rules_unchanged():
    e, now = V.run(80.5)
    tape = e.tapes["NIFTY"]
    with e.lock:
        fp = FP.footprint(e, tape, "5", 10)
    last = fp["candles"][-1]
    assert last["t"] == tape.current.start // 300 * 300 and last["complete"] is False
    assert all(b.start // 300 * 300 + 300 <= tape.current.start for b in FP.five(tape, 20))


def test_footprint_times_match_angel_candle_times():
    e, now = V.run(80)
    tape = e.tapes["NIFTY"]
    rows = [(pd.Timestamp(F.clock(t).replace(tzinfo=None)), b.o, b.h, b.l, b.c, b.total) for t, b, full in FP._bars(tape, 300, 60)]
    df = pd.DataFrame([r[1:] for r in rows], index=[r[0] for r in rows], columns=["open", "high", "low", "close", "volume"])
    e.candles = lambda *a: df
    FP._CH.clear()
    ch = FP.angel_chart(e, "NIFTY", "5", now)
    with e.lock:
        fp = FP.footprint(e, tape, "5", 40)
    angel_t = {c[0] - 19800 for c in ch["candles"]}
    assert {c["t"] for c in fp["candles"]} <= angel_t


def test_js_sync_wiring():
    p = Path(F.__file__).resolve().parent.parent / "web" / "footdex.js"
    js = p.read_text(encoding="utf8")
    for w in ("function fpCols", "syncChartTo", "setCrosshairPosition", "Angel volume", "Footprint vol", "fd-fpc"):
        assert w in js, w
    assert subprocess.run(["node", "--check", str(p)]).returncode == 0
