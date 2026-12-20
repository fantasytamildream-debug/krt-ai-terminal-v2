import os
import sys
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from test_v209 import mk  # noqa: E402
from krt import fnoadv as FA  # noqa: E402


def naive(d, n, up, dn):
    c, h, l = d["close"].values, d["high"].values, d["low"].values
    out = []
    for i in range(len(c) - n):
        e = c[i]
        hh, ll = h[i + 1:i + 1 + n], l[i + 1:i + 1 + n]
        u = np.where(hh >= e * (1 + up / 100))[0]
        dd = np.where(ll <= e * (1 - dn / 100))[0]
        out.append((hh.max() / e - 1) * 100, ) if False else None
        out.append([(hh.max() / e - 1) * 100, (ll.min() / e - 1) * 100, (c[i + n] / e - 1) * 100,
                    1.0 if (u[0] if len(u) else 999) < (dd[0] if len(dd) else 999) else 0.0])
    return np.array(out)


def test_forward_vectorised_equals_loop():
    d = FA.frame(mk(4, 400))
    F = FA.forward(d, 20, 10, 7)
    ref = naive(d, 20, 10, 7)
    got = F[["mfe", "mae", "ret", "big"]].values[:len(ref)]
    assert np.allclose(got, ref, equal_nan=True)
    assert F["mfe"].iloc[-20:].isna().all()


def test_holding_mode_lists():
    D = {f"S{i}": mk(i, 900, 0.0015 if i % 2 else 0.0) for i in range(12)}
    R = FA.analyse(D, mk(77, 900), {}, cfg={"fwd": 60, "up": 30, "dn": 12, "move": 50, "pre": 20, "lib_step": 10})
    L = FA.lists_hold(R)
    assert set(L) == {k for k, _ in FA.SECTIONS_HOLD}
    s = next(iter(R["stocks"].values()))
    assert 1 <= s["rs_rating"] <= 99 and "hold_checks" in s and "turnover_cr" in s
