"""Bounded local logistic model. Scores for paper research only, with chronological validation."""
from math import exp
from . import adaptive as AD


def vector(flags):
    c = float(flags.get("ce",False))
    t = float(flags.get("am",False))
    v = float(flags.get("vol",False))
    s = float(flags.get("spread",False))
    return (1.,c,t,v,s,c*t,t*v,s*v)


def predict(w,x):
    return 1/(1+exp(-max(-20,min(20,sum(a*b for a,b in zip(w,x))))))


def train_group(rows):
    days = sorted({r["start"][:10] for r in rows})
    if len(days)<14 or len(rows)<60:
        return {}
    cut = days[int(.7*len(days))]
    train = [r for r in rows if r["end"][:10]<cut]
    test = [r for r in rows if r["start"][:10]>=cut]
    if len(train)<40 or len(test)<16 or len({r["pnl"]>0 for r in train})<2:
        return {}
    w = [0.]*8
    examples = [(vector(r["flags"]),float(r["pnl"]>0)) for r in train]
    for epoch in range(12):
        rate=.15/(1+epoch*.25)
        for x,y in examples:
            d = y-predict(w,x)
            for i in range(len(w)):
                w[i] += rate*(d*x[i]-(.02*w[i] if i else 0.))
    baseline = (1+sum(y for x,y in examples))/(2+len(examples))
    scores = [predict(w,vector(r["flags"])) for r in test]
    brier = sum((p-(r["pnl"]>0))**2 for p,r in zip(scores,test))/len(test)
    const = sum((baseline-(r["pnl"]>0))**2 for r in test)/len(test)
    selected = [r for p,r in zip(scores,test) if p>=baseline+.04]
    metrics = AD.stats(selected)
    overall = AD.stats(test)
    if (brier>=const or metrics["n"]<8 or metrics["days"]<3 or metrics["n"]>=overall["n"]
        or metrics["net"]<=max(0,overall["net"]) or metrics["win"]<=overall["win"]
        or metrics["dd"]>overall["dd"]):
        return {}
    return dict(w=w,base=baseline,n=len(train),test=len(test),picked=len(selected),split=cut)


def build(calls, now, fees):
    # Exclude all of today, even when retrained after a restart.
    groups = AD.history(calls,str(now.date())+" 00:00",fees)[0]
    return {k:m for k,rows in groups.items() if (m:=train_group(rows))}


def classify(c, report):
    model = (report.get("models") or {}).get(AD.group(c))
    if not model:
        return None
    p = predict(model["w"],vector(AD.features(c)))
    d = p-model["base"]
    return "Above baseline" if d>=.04 else "Below baseline" if d<=-.04 else "Near baseline"
