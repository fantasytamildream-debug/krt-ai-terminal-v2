import os


def test_one_failed_rescan_does_not_blank_todays_scan():
    h = open(os.path.join(os.path.dirname(__file__), "..", "web", "index.html"), encoding="utf-8").read()
    i = h.index("function oldScan(s)")
    body = h[i:i + 300]
    assert "s.full_error" not in body and "f.restored" in body and "f.session!==today" in body
