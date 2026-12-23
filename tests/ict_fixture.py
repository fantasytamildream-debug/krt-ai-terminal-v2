import pandas as pd, numpy as np
def build(full=True):
    rows=[]
    def day_bars(date, seq):
        t=pd.Timestamp(f"{date} 09:15")
        for (o,h,l,c) in seq:
            rows.append((t,o,h,l,c,1000)); t+=pd.Timedelta(minutes=5)
    # two previous days: range 98.5–101, gentle waves
    rng=np.random.default_rng(1)
    for d in ("2026-12-17","2026-12-18"):
        seq=[]; p=99.8
        for k in range(75):
            o=p; p=99.75+0.9*np.sin(k/6)+rng.normal(0,0.05); p=min(max(p,98.6),100.9)
            seq.append((o,max(o,p)+0.05,min(o,p)-0.05,p))
        day_bars(d,seq)
    # force PDL 98.5 and PDH 101.0 on 2026-12-18
    i=[k for k,r in enumerate(rows) if str(r[0]).startswith("2026-12-18")]
    r=rows[i[20]]; rows[i[20]]=(r[0],r[1],r[2],98.5,r[4],1000)
    r=rows[i[50]]; rows[i[50]]=(r[0],r[1],101.0,r[3],r[4],1000)
    # today
    S=[(99.9,100.0,99.7,99.8),(99.8,99.85,99.5,99.6),(99.6,99.7,99.45,99.5),      # OR (low 99.45)
       (99.5,99.55,99.2,99.3),(99.3,99.35,99.0,99.1),(99.1,99.15,98.9,98.95),(98.95,99.1,98.8,99.05),
       (99.05,99.3,99.0,99.25),(99.25,99.4,99.2,99.35),(99.35,99.45,99.3,99.4),        # bounce, swing high 99.45 area
       (99.4,99.42,99.2,99.25),(99.25,99.3,99.0,99.05),(99.05,99.1,98.85,98.9),(98.9,98.95,98.7,98.75),
       (98.75,98.8,98.3,98.7),                                                       # 14: SWEEP PDL 98.5 (low 98.3), close 98.7 reclaim
       (98.7,98.9,98.65,98.85),                                                      # 15
       (98.85,99.75,98.85,99.7),                                                     # 16: DISPLACEMENT + MSS (close > 99.45)
       (99.7,99.9,99.5,99.85),                                                       # 17: FVG = [high15 98.9 , low17 99.5]
       (99.85,99.9,99.6,99.65),(99.65,99.7,99.4,99.55),                              # 18,19: retest into FVG (low 99.4 ≤ 99.5) — 19 green? no
       (99.5,99.8,99.42,99.78),                                                      # 20: green close ≥ CE 99.2 → CONFIRMATION
       (99.78,100.1,99.7,100.05),(100.05,100.4,100.0,100.35),(100.35,100.6,100.3,100.55),(100.55,101.1,100.5,101.05)]   # → T (PDH 101)
    if not full: S=S[:18]
    day_bars("2026-12-21",S)
    d5=pd.DataFrame(rows,columns=["t","open","high","low","close","volume"]).set_index("t")
    dd=pd.DataFrame({"open":[99.8,99.8,99.9],"high":[100.9,101.0,101.1],"low":[98.6,98.5,98.3],"close":[99.7,99.8,101.0],"volume":[1,1,1]},
                    index=pd.to_datetime(["2026-12-17","2026-12-18","2026-12-21"]))
    return d5, dd
