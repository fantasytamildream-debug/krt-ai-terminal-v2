"""v255: FOOTDEX chart candle history goes to a temp folder during tests (never the real data/cache)."""
import tempfile

import pytest


@pytest.fixture(autouse=True)
def _fdx_chart_tmp(monkeypatch):
    try:
        from krt import footdex_pro as FP
    except Exception:
        yield
        return
    import pathlib
    d = pathlib.Path(tempfile.mkdtemp(prefix="fdxchart_"))
    monkeypatch.setattr(FP, "_DISK", d)
    monkeypatch.setenv("FDX_INST_FILE", str(d / "fdx_inst.json"))
    FP._CH.clear()
    FP._CH_GOOD.clear()
    yield
