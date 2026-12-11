"""🕯 v196 CANDLESTICK ENGINE — 60 named patterns (25 bullish · 25 bearish · 10 neutral) on CLOSED candles only.

Definitions (body = |close − open| · range = high − low · upper / lower = wicks · avg = mean body of the 10 candles before):
  doji          body ≤ 10 % of range              long body   body ≥ 1.3 × avg and ≥ 60 % of range
  small body    body ≤ 0.5 × avg                  trend       close before the pattern vs its 10-candle SMA + 5-candle slope
Reversal patterns NEED the trend they reverse (a hammer in an up-trend is a Hanging Man, not a Hammer).
Stars (1–5) = textbook reliability (Bulkowski / Nison ranking, rounded) — +1 when the trigger candle has ≥ 1.3 × average volume.
"confirmed" = the NEXT candle closed in the pattern's direction beyond the pattern candle (a pattern on the last candle = "WAIT confirm").
A candle pattern is a TRIGGER, not a trade: the confluence engine (krt/confluence.py) decides the trade by location (level / zone / sweep).
"""
import numpy as np

BULL = ["Hammer", "Inverted Hammer", "Bullish Engulfing", "Bullish Harami", "Bullish Harami Cross", "Morning Star", "Morning Doji Star",
        "Piercing Line", "Three White Soldiers", "Tweezer Bottom", "Dragonfly Doji", "Bullish Marubozu", "Bullish Belt Hold", "Bullish Kicker",
        "Three Inside Up", "Three Outside Up", "Bullish Abandoned Baby", "Bullish Pin Bar", "Rising Three Methods", "Bullish Counterattack",
        "Bullish Breakaway", "Ladder Bottom", "Matching Low", "Three Stars in the South", "Bullish Hikkake"]
BEAR = ["Shooting Star", "Hanging Man", "Bearish Engulfing", "Bearish Harami", "Bearish Harami Cross", "Evening Star", "Evening Doji Star",
        "Dark Cloud Cover", "Three Black Crows", "Tweezer Top", "Gravestone Doji", "Bearish Marubozu", "Bearish Belt Hold", "Bearish Kicker",
        "Three Inside Down", "Three Outside Down", "Bearish Abandoned Baby", "Bearish Pin Bar", "Falling Three Methods", "Bearish Counterattack",
        "Bearish Breakaway", "Advance Block", "Deliberation Pattern", "Identical Three Crows", "Bearish Hikkake"]
NEUTRAL = ["Doji", "Long-Legged Doji", "Rickshaw Man", "Spinning Top", "High Wave Candle", "Inside Bar", "Outside Bar", "Short Body Candle",
           "Four Price Doji", "Tri-Star Pattern"]
STARS = {"Morning Star": 5, "Evening Star": 5, "Three White Soldiers": 5, "Three Black Crows": 5, "Bullish Abandoned Baby": 5,
         "Bearish Abandoned Baby": 5, "Three Outside Up": 4, "Three Outside Down": 4, "Bullish Engulfing": 4, "Bearish Engulfing": 4,
         "Morning Doji Star": 4, "Evening Doji Star": 4, "Bullish Kicker": 5, "Bearish Kicker": 5, "Three Inside Up": 4, "Three Inside Down": 4,
         "Rising Three Methods": 4, "Falling Three Methods": 4, "Piercing Line": 3, "Dark Cloud Cover": 3, "Hammer": 3, "Shooting Star": 3,
         "Bullish Pin Bar": 3, "Bearish Pin Bar": 3, "Tweezer Bottom": 3, "Tweezer Top": 3, "Bullish Marubozu": 3, "Bearish Marubozu": 3,
         "Bullish Breakaway": 3, "Bearish Breakaway": 3, "Ladder Bottom": 3, "Identical Three Crows": 4, "Bullish Hikkake": 3, "Bearish Hikkake": 3,
         "Hanging Man": 2, "Inverted Hammer": 2, "Bullish Harami": 2, "Bearish Harami": 2, "Bullish Harami Cross": 2, "Bearish Harami Cross": 2,
         "Dragonfly Doji": 2, "Gravestone Doji": 2, "Bullish Belt Hold": 2, "Bearish Belt Hold": 2, "Bullish Counterattack": 2,
         "Bearish Counterattack": 2, "Matching Low": 2, "Three Stars in the South": 2, "Advance Block": 2, "Deliberation Pattern": 2,
         "Tri-Star Pattern": 3}
SHORT = {"Hammer": "HM", "Inverted Hammer": "IH", "Bullish Engulfing": "BE", "Bullish Harami": "BH", "Bullish Harami Cross": "BH+",
         "Morning Star": "MS", "Morning Doji Star": "MDS", "Piercing Line": "PL", "Three White Soldiers": "3WS", "Tweezer Bottom": "TB",
         "Dragonfly Doji": "DD", "Bullish Marubozu": "BM", "Bullish Belt Hold": "BBH", "Bullish Kicker": "BK", "Three Inside Up": "3IU",
         "Three Outside Up": "3OU", "Bullish Abandoned Baby": "BAB", "Bullish Pin Bar": "PIN", "Rising Three Methods": "R3M",
         "Bullish Counterattack": "BCA", "Bullish Breakaway": "BBA", "Ladder Bottom": "LB", "Matching Low": "ML", "Three Stars in the South": "3SS",
         "Bullish Hikkake": "HIK", "Shooting Star": "SS", "Hanging Man": "HGM", "Bearish Engulfing": "BE", "Bearish Harami": "BH",
         "Bearish Harami Cross": "BH+", "Evening Star": "ES", "Evening Doji Star": "EDS", "Dark Cloud Cover": "DCC", "Three Black Crows": "3BC",
         "Tweezer Top": "TT", "Gravestone Doji": "GD", "Bearish Marubozu": "BM", "Bearish Belt Hold": "BBH", "Bearish Kicker": "BK",
         "Three Inside Down": "3ID", "Three Outside Down": "3OD", "Bearish Abandoned Baby": "BAB", "Bearish Pin Bar": "PIN",
         "Falling Three Methods": "F3M", "Bearish Counterattack": "BCA", "Bearish Breakaway": "BBA", "Advance Block": "AB",
         "Deliberation Pattern": "DLB", "Identical Three Crows": "I3C", "Bearish Hikkake": "HIK", "Doji": "D", "Long-Legged Doji": "LLD",
         "Rickshaw Man": "RM", "Spinning Top": "ST", "High Wave Candle": "HW", "Inside Bar": "IB", "Outside Bar": "OB", "Short Body Candle": "SB",
         "Four Price Doji": "4PD", "Tri-Star Pattern": "TRI"}
TA = {"Hammer": "கீழ நீண்ட வால் — கீழ விற்பனையை buyers திருப்பி அடிச்சாங்க", "Shooting Star": "மேல நீண்ட வால் — மேல வாங்கினதை sellers அடிச்சாங்க",
      "Bullish Engulfing": "பச்சை candle முந்தைய சிவப்பை முழுசா விழுங்குச்சு", "Bearish Engulfing": "சிவப்பு candle முந்தைய பச்சையை முழுசா விழுங்குச்சு",
      "Morning Star": "இறக்கம் → சின்ன candle (தயக்கம்) → பெரிய பச்சை", "Evening Star": "ஏற்றம் → சின்ன candle (தயக்கம்) → பெரிய சிவப்பு",
      "Three White Soldiers": "மூணு பெரிய பச்சை, ஒவ்வொன்றும் மேல close", "Three Black Crows": "மூணு பெரிய சிவப்பு, ஒவ்வொன்றும் கீழ close",
      "Doji": "open ≈ close — buyers / sellers சமம், முடிவு இல்லை", "Inside Bar": "முந்தைய candle-க்குள்ள — break-க்கு காத்திருக்கு"}


def _arr(df):
    O, H, L, C = (df[k].values.astype(float) for k in ("open", "high", "low", "close"))
    V = df["volume"].values.astype(float) if "volume" in df.columns else np.zeros(len(C))
    return O, H, L, C, V


def features(df):
    O, H, L, C, V = _arr(df)
    n = len(C)
    B = np.abs(C - O)
    R = np.maximum(H - L, 1e-9)
    U = H - np.maximum(O, C)
    Lw = np.minimum(O, C) - L
    avg = np.array([B[max(0, i - 10):i].mean() if i > 0 else B[0] for i in range(n)]) + 1e-9
    va = np.array([V[max(0, i - 20):i].mean() if i > 0 else 0 for i in range(n)])
    tr = np.maximum(H[1:] - L[1:], np.maximum(np.abs(H[1:] - C[:-1]), np.abs(L[1:] - C[:-1])))
    atr = np.concatenate([[R[0]], np.array([tr[max(0, i - 14):i].mean() if i > 0 else tr[0] for i in range(len(tr))])])
    return {"O": O, "H": H, "L": L, "C": C, "V": V, "B": B, "R": R, "U": U, "Lw": Lw, "avg": avg, "va": va, "atr": atr, "n": n}


def trend(F, i):
    """trend of the candles BEFORE index i: +1 up · −1 down · 0 flat (close vs 10-SMA and the 5-candle change)."""
    C = F["C"]
    j = i - 1
    if j < 10:
        return 0
    sma = C[j - 9:j + 1].mean()
    ch = C[j] - C[j - 5]
    a = F["atr"][j] or 1e-9
    if C[j] < sma and ch < -0.5 * a:
        return -1
    if C[j] > sma and ch > 0.5 * a:
        return 1
    return 0


def at(F, i):
    """every candlestick pattern that COMPLETES on candle i → list of names."""
    O, H, L, C, B, R, U, Lw, avg = (F[k] for k in ("O", "H", "L", "C", "B", "R", "U", "Lw", "avg"))
    if i < 12:
        return []
    out = []
    g = lambda k: C[k] > O[k]          # green
    r = lambda k: C[k] < O[k]          # red
    doji = lambda k: B[k] <= 0.1 * R[k]
    long_ = lambda k: B[k] >= 1.3 * avg[k] and B[k] >= 0.6 * R[k]
    small = lambda k: B[k] <= 0.5 * avg[k]
    mid = lambda k: (O[k] + C[k]) / 2
    top = lambda k: max(O[k], C[k])
    bot = lambda k: min(O[k], C[k])
    eq = lambda a, b: abs(a - b) <= 0.1 * F["atr"][i]
    t1, t2, t3, t5 = trend(F, i), trend(F, i - 1), trend(F, i - 2), trend(F, i - 4)
    a, b, c = i - 2, i - 1, i
    # ---- single candle ----
    hammer_shape = Lw[c] >= 2 * max(B[c], 1e-9) and U[c] <= 0.3 * max(B[c], R[c] * 0.1) and B[c] >= 0.05 * R[c] and not doji(c)
    inv_shape = U[c] >= 2 * max(B[c], 1e-9) and Lw[c] <= 0.3 * max(B[c], R[c] * 0.1) and B[c] >= 0.05 * R[c] and not doji(c)
    if hammer_shape and t1 < 0:
        out.append("Hammer")
    if hammer_shape and t1 > 0:
        out.append("Hanging Man")
    if inv_shape and t1 < 0:
        out.append("Inverted Hammer")
    if inv_shape and t1 > 0:
        out.append("Shooting Star")
    if R[c] <= 1e-6 * max(C[c], 1):
        out.append("Four Price Doji")
    elif doji(c):
        if Lw[c] >= 0.65 * R[c] and U[c] <= 0.1 * R[c]:
            out.append("Dragonfly Doji")
        elif U[c] >= 0.65 * R[c] and Lw[c] <= 0.1 * R[c]:
            out.append("Gravestone Doji")
        elif U[c] >= 0.3 * R[c] and Lw[c] >= 0.3 * R[c] and R[c] >= 1.2 * F["atr"][c]:
            out.append("Rickshaw Man" if abs(mid(c) - (H[c] + L[c]) / 2) <= 0.1 * R[c] else "Long-Legged Doji")
        else:
            out.append("Doji")
    if long_(c) and B[c] >= 0.9 * R[c]:
        out.append("Bullish Marubozu" if g(c) else "Bearish Marubozu")
    if g(c) and long_(c) and Lw[c] <= 0.05 * R[c] and t1 < 0:
        out.append("Bullish Belt Hold")
    if r(c) and long_(c) and U[c] <= 0.05 * R[c] and t1 > 0:
        out.append("Bearish Belt Hold")
    if Lw[c] >= 0.6 * R[c] and B[c] <= 0.3 * R[c] and L[c] < L[b] and R[c] >= 0.8 * F["atr"][c]:
        out.append("Bullish Pin Bar")
    if U[c] >= 0.6 * R[c] and B[c] <= 0.3 * R[c] and H[c] > H[b] and R[c] >= 0.8 * F["atr"][c]:
        out.append("Bearish Pin Bar")
    if not doji(c) and 0.1 * R[c] < B[c] <= 0.3 * R[c] and U[c] > B[c] and Lw[c] > B[c]:
        out.append("High Wave Candle" if U[c] >= 2 * B[c] and Lw[c] >= 2 * B[c] and R[c] >= F["atr"][c] else "Spinning Top")
    elif not doji(c) and small(c):
        out.append("Short Body Candle")
    # ---- two candles ----
    if H[c] < H[b] and L[c] > L[b]:
        out.append("Inside Bar")
    if H[c] > H[b] and L[c] < L[b]:
        out.append("Outside Bar")
    if r(b) and g(c) and top(c) >= top(b) and bot(c) <= bot(b) and B[c] > B[b] and t2 < 0:
        out.append("Bullish Engulfing")
    if g(b) and r(c) and top(c) >= top(b) and bot(c) <= bot(b) and B[c] > B[b] and t2 > 0:
        out.append("Bearish Engulfing")
    if long_(b) and top(c) < top(b) and bot(c) > bot(b):
        if r(b) and t2 < 0:
            out.append("Bullish Harami Cross" if doji(c) else ("Bullish Harami" if g(c) else None))
        if g(b) and t2 > 0:
            out.append("Bearish Harami Cross" if doji(c) else ("Bearish Harami" if r(c) else None))
    if r(b) and long_(b) and g(c) and O[c] <= C[b] and mid(b) < C[c] < O[b] and t2 < 0:
        out.append("Piercing Line")
    if g(b) and long_(b) and r(c) and O[c] >= C[b] and O[b] < C[c] < mid(b) and t2 > 0:
        out.append("Dark Cloud Cover")
    if t2 < 0 and eq(L[b], L[c]) and r(b) and g(c):
        out.append("Tweezer Bottom")
    if t2 > 0 and eq(H[b], H[c]) and g(b) and r(c):
        out.append("Tweezer Top")
    if r(b) and g(c) and O[c] > O[b] and long_(c) and Lw[c] <= 0.15 * R[c]:
        out.append("Bullish Kicker")
    if g(b) and r(c) and O[c] < O[b] and long_(c) and U[c] <= 0.15 * R[c]:
        out.append("Bearish Kicker")
    if t2 < 0 and r(b) and long_(b) and g(c) and long_(c) and eq(C[b], C[c]):
        out.append("Bullish Counterattack")
    if t2 > 0 and g(b) and long_(b) and r(c) and long_(c) and eq(C[b], C[c]):
        out.append("Bearish Counterattack")
    if t2 < 0 and r(b) and r(c) and eq(C[b], C[c]) and long_(b):
        out.append("Matching Low")
    # ---- three candles ----
    if t3 < 0 and r(a) and long_(a) and top(b) <= C[a] + 0.1 * F["atr"][i] and (small(b) or doji(b)) and g(c) and C[c] > mid(a):
        out.append("Morning Doji Star" if doji(b) else "Morning Star")
        if doji(b) and H[b] < L[a] and H[b] < L[c]:
            out.append("Bullish Abandoned Baby")
    if t3 > 0 and g(a) and long_(a) and bot(b) >= C[a] - 0.1 * F["atr"][i] and (small(b) or doji(b)) and r(c) and C[c] < mid(a):
        out.append("Evening Doji Star" if doji(b) else "Evening Star")
        if doji(b) and L[b] > H[a] and L[b] > H[c]:
            out.append("Bearish Abandoned Baby")
    if all(g(k) and B[k] >= 0.8 * avg[k] and U[k] <= 0.3 * B[k] for k in (a, b, c)) and C[a] < C[b] < C[c] and bot(a) < O[b] <= C[a] and bot(b) < O[c] <= C[b]:
        out.append("Three White Soldiers")
        if B[c] < B[b] < B[a] and U[c] > U[b] and t3 > 0:
            out[-1] = "Advance Block"
    if all(r(k) and B[k] >= 0.8 * avg[k] and Lw[k] <= 0.3 * B[k] for k in (a, b, c)) and C[a] > C[b] > C[c] and top(a) > O[b] >= C[a] and top(b) > O[c] >= C[b]:
        out.append("Identical Three Crows" if eq(O[b], C[a]) and eq(O[c], C[b]) else "Three Black Crows")
    if g(a) and g(b) and long_(a) and long_(b) and C[b] > C[a] and small(c) and O[c] >= C[b] - 0.1 * F["atr"][i] and t3 > 0:
        out.append("Deliberation Pattern")
    if r(a) and long_(a) and g(b) and top(b) < top(a) and bot(b) > bot(a) and g(c) and C[c] > O[a] and t3 < 0:
        out.append("Three Inside Up")
    if g(a) and long_(a) and r(b) and top(b) < top(a) and bot(b) > bot(a) and r(c) and C[c] < O[a] and t3 > 0:
        out.append("Three Inside Down")
    if r(a) and g(b) and top(b) >= top(a) and bot(b) <= bot(a) and g(c) and C[c] > C[b] and t3 < 0:
        out.append("Three Outside Up")
    if g(a) and r(b) and top(b) >= top(a) and bot(b) <= bot(a) and r(c) and C[c] < C[b] and t3 > 0:
        out.append("Three Outside Down")
    if doji(a) and doji(b) and doji(c) and (bot(b) > top(a) and bot(b) > top(c) or top(b) < bot(a) and top(b) < bot(c)):
        out.append("Tri-Star Pattern")
    if t3 < 0 and r(a) and long_(a) and Lw[a] >= 0.4 * R[a] and r(b) and L[b] > L[a] and B[b] < B[a] and r(c) and U[c] <= 0.1 * R[c] and Lw[c] <= 0.1 * R[c] \
            and H[c] <= H[b] and L[c] >= L[b]:
        out.append("Three Stars in the South")
    # ---- hikkake: inside bar k, false break on k+1, close back beyond the inside bar within 3 candles ----
    for k in (c - 4, c - 3, c - 2):
        if k < 2 or not (H[k] < H[k - 1] and L[k] > L[k - 1]):
            continue
        if H[k + 1] < H[k] and L[k + 1] < L[k] and C[c] > H[k] and all(C[j] <= H[k] for j in range(k + 1, c)):
            out.append("Bullish Hikkake")
        if L[k + 1] > L[k] and H[k + 1] > H[k] and C[c] < L[k] and all(C[j] >= L[k] for j in range(k + 1, c)):
            out.append("Bearish Hikkake")
    # ---- five candles ----
    if i >= 16:
        p = i - 4
        mids = range(p + 1, c)
        if g(p) and long_(p) and all(H[k] <= H[p] and L[k] >= L[p] and B[k] < B[p] for k in mids) and sum(r(k) for k in mids) >= 2 \
                and g(c) and long_(c) and C[c] > C[p]:
            out.append("Rising Three Methods")
        if r(p) and long_(p) and all(H[k] <= H[p] and L[k] >= L[p] and B[k] < B[p] for k in mids) and sum(g(k) for k in mids) >= 2 \
                and r(c) and long_(c) and C[c] < C[p]:
            out.append("Falling Three Methods")
        if t5 < 0 and r(p) and long_(p) and r(p + 1) and top(p + 1) < bot(p) and C[p + 2] <= C[p + 1] * 1.002 and C[p + 3] <= C[p + 2] * 1.002 \
                and g(c) and long_(c) and top(p + 1) < C[c] < bot(p):
            out.append("Bullish Breakaway")
        if t5 > 0 and g(p) and long_(p) and g(p + 1) and bot(p + 1) > top(p) and C[p + 2] >= C[p + 1] * 0.998 and C[p + 3] >= C[p + 2] * 0.998 \
                and r(c) and long_(c) and top(p) < C[c] < bot(p + 1):
            out.append("Bearish Breakaway")
        if t5 < 0 and all(r(k) for k in range(p, p + 3)) and C[p] > C[p + 1] > C[p + 2] and r(p + 3) and U[p + 3] >= B[p + 3] \
                and g(c) and O[c] > top(p + 3) and C[c] > H[p + 3]:
            out.append("Ladder Bottom")
    return [x for x in out if x]


def side_of(name):
    return "CE" if name in BULL else "PE" if name in BEAR else None


def scan(df, last=120, min_stars=1):
    """markers for the last `last` candles: [{i, t, name, short, side, stars, vol_x, confirmed, text}] (oldest → newest)."""
    if df is None or len(df) < 20:
        return []
    F = features(df)
    n = F["n"]
    out = []
    for i in range(max(12, n - last), n):
        for nm in at(F, i):
            st = STARS.get(nm, 1)
            vx = F["V"][i] / F["va"][i] if F["va"][i] > 0 else None
            if vx is not None and vx >= 1.3 and nm not in NEUTRAL:
                st = min(5, st + 1)
            if st < min_stars:
                continue
            sd = side_of(nm)
            conf = None
            if i < n - 1 and sd:
                conf = bool(F["C"][i + 1] > F["H"][i]) if sd == "CE" else bool(F["C"][i + 1] < F["L"][i])
            out.append({"i": int(i), "t": str(df.index[i])[:16], "name": nm, "short": SHORT.get(nm, nm[:3]), "side": sd, "stars": int(st),
                        "vol_x": round(float(vx), 2) if vx is not None else None, "confirmed": conf,
                        "lo": round(float(F["L"][i]), 2), "hi": round(float(F["H"][i]), 2), "text": TA.get(nm, "")})
    return out


def latest(df, bars=3):
    """patterns on the last `bars` candles, best first (stars, newest)."""
    m = scan(df, last=bars)
    m.sort(key=lambda x: (-x["stars"], -x["i"]))
    return m


def catalogue():
    return {"bullish": BULL, "bearish": BEAR, "neutral": NEUTRAL, "n": len(BULL) + len(BEAR) + len(NEUTRAL)}
