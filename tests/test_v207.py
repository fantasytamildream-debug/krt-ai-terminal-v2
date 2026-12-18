def test_v207_rules():
    h = open("web/index.html").read()
    assert "function srcLoser(" in h and "removed strategy" in h
    assert 'hm>"14:15"' in h and "fe<=3?ok(" in h and "(r.lots3m||0)>=50" in h
    import server as S
    assert S.LSURGE["min_lots"] == 50
