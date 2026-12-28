"""v254: 🟠 HIGH-WIN strategy calls — edge on every Rising / Trident card, orange page alert, R:R + weak-strategy gates."""
import os
ROOT = os.path.join(os.path.dirname(__file__), "..")
HTML = open(os.path.join(ROOT, "web", "index.html"), encoding="utf-8").read()
SRV = open(os.path.join(ROOT, "server.py"), encoding="utf-8").read()
RS = open(os.path.join(ROOT, "krt", "rising241.py"), encoding="utf-8").read()


def _srv():
    import server
    return server


def test_edge_rule_needs_10_calls_60pct_and_profit():
    S = _srv()
    assert S.edge_of(87, 30, 126960)["hot"] is True
    assert S.edge_of(100, 1, 1992)["hot"] is False and S.edge_of(100, 1, 1992)["small"]      # 1/1 = 100 % is not proof
    assert S.edge_of(64, 25, -100)["hot"] is False                                            # winning % but losing money
    assert S.edge_of(59, 40, 5000)["hot"] is False


def test_hot_calls_and_ticks_payload():
    S = _srv()
    assert isinstance(S.hot_calls(), list)
    assert '"hot": _hot' in SRV and "def trident_perf" in SRV


def test_rising_quality_gates_and_edge():
    assert 'reasons.append(f"R:R 1:{rr:.1f}' in RS and "q = min(q, 6.4)" in RS
    assert 'reasons.append(f"strategy {w_}% win ({n_} calls)' in RS
    assert "edge=dict(name=tr.get(\"record\")" in RS and "hot=bool(not event and n_>=10" in RS


def test_orange_alert_ui():
    for k in ("function hotTag(E,src)", "body.pg-hot::before", "#pgBanner.on.hot", "🟠 HIGH-WIN CALL", "pg-hot", ".hotwin",
              "(b.hot?1:0)-(a.hot?1:0)", "🟠 HIGH-WIN · ", "sample குறைவு"):
        assert k in HTML, k
