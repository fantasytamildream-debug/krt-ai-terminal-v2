"""📖 JARVIS knowledge base — candlestick patterns, trading concepts, option Greeks, risk rules, entry / exit tricks, and every strategy the
terminal actually runs (with its live record). Textbook knowledge, written short; every pattern note says what CONFIRMS it and what
INVALIDATES it — a candle alone is never a trade. Answers are matched by keywords (no internet, no LLM needed).
"""
import re

# name: (aliases, bias, how it looks, what it means (Tamil), confirmation, invalidation / stop, caveat)
CANDLES = {
    "Doji": (("doji",), "neutral", "open ≈ close, small body, wicks both sides", "வாங்குபவர் / விற்பவர் சமம் — indecision",
             "அடுத்த candle எந்த பக்கம் close ஆகுதோ அது தான் direction", "—", "trend நடுவுல வர்ற doji-க்கு அர்த்தம் குறைவு; key level-ல வந்தா மட்டும் கவனம்"),
    "Long-legged Doji": (("long legged doji",), "neutral", "doji with long upper AND lower wicks", "பெரிய போராட்டம், யாரும் ஜெயிக்கல", "next candle close", "—", "high volatility-ல அதிகம் வரும்"),
    "Dragonfly Doji": (("dragonfly",), "bullish", "open = close = high, long lower wick", "கீழே விற்பனை வந்தது, buyers முழுசா திருப்பிட்டாங்க", "next candle high break", "wick low-க்கு கீழ close", "support / PDL அருகில் வந்தா தான் வலுவு"),
    "Gravestone Doji": (("gravestone",), "bearish", "open = close = low, long upper wick", "மேலே போனது, sellers முழுசா இறக்கிட்டாங்க", "next candle low break", "wick high-க்கு மேல close", "resistance / PDH அருகில் வந்தா தான் வலுவு"),
    "Hammer": (("hammer",), "bullish", "small body on top, lower wick ≥ 2× body, after a fall", "கீழ் level-ல buyers நுழைஞ்சாங்க — fall நிக்கலாம்", "அடுத்த candle hammer high-ஐ தாண்டி close",
               "hammer low-க்கு கீழ close", "downtrend-க்கு பின் support-ல மட்டும்; uptrend-ல அதே shape = hanging man"),
    "Hanging Man": (("hanging man",), "bearish", "hammer shape after a rise", "மேலே buyers களைப்பு — எச்சரிக்கை", "அடுத்த candle body-க்கு கீழ close", "high-க்கு மேல close", "confirmation இல்லாம weak signal"),
    "Inverted Hammer": (("inverted hammer",), "bullish", "small body at bottom, long upper wick, after a fall", "buyers முயற்சி ஆரம்பம்", "next candle bullish close above body", "low-க்கு கீழ close", "confirmation கட்டாயம்"),
    "Shooting Star": (("shooting star",), "bearish", "small body at bottom, long upper wick, after a rise", "மேலே sellers தள்ளிட்டாங்க — top அருகில்", "next candle low break / bearish close", "wick high-க்கு மேல close", "resistance-ல வந்தா வலுவு"),
    "Bullish Marubozu": (("bullish marubozu", "marubozu"), "bullish", "big green body, almost no wicks", "முழு candle-லும் buyers ஆதிக்கம்", "அடுத்த candle body-ன் பாதிக்கு மேல நிக்கணும்", "candle நடுவுக்கு கீழ close", "extended move-ல வந்தா chase பண்ணாதீங்க"),
    "Bearish Marubozu": (("bearish marubozu",), "bearish", "big red body, almost no wicks", "முழு candle-லும் sellers ஆதிக்கம்", "அடுத்த candle body பாதிக்கு கீழ", "candle நடுவுக்கு மேல close", "support அருகில் chase பண்ணாதீங்க"),
    "Spinning Top": (("spinning top",), "neutral", "small body, wicks both sides", "trend வேகம் குறையுது", "next candle", "—", "தனியா trade இல்லை"),
    "Bullish Pin Bar": (("pin bar", "bullish pin"), "bullish", "lower wick ≥ ⅔ of the range", "கீழ் level reject ஆச்சு", "next candle pin-bar high break", "pin low-க்கு கீழ", "key level + volume இருந்தா நல்லது"),
    "Bearish Pin Bar": (("bearish pin",), "bearish", "upper wick ≥ ⅔ of the range", "மேல் level reject ஆச்சு", "next candle pin-bar low break", "pin high-க்கு மேல", "key level-ல மட்டும்"),
    "Bullish Belt Hold": (("belt hold",), "bullish", "opens at the low, strong green close", "open-லிருந்தே buyers", "follow-through candle", "open-க்கு கீழ", "rare; context பார்க்கவும்"),
    "Bearish Belt Hold": (("bearish belt hold",), "bearish", "opens at the high, strong red close", "open-லிருந்தே sellers", "follow-through candle", "open-க்கு மேல", "rare"),
    "Bullish Engulfing": (("bullish engulfing", "engulfing"), "bullish", "green body fully covers the previous red body", "sellers-ஐ buyers முழுசா மூடிட்டாங்க", "next candle engulfing high-ஐ தாண்டணும்", "engulfing low-க்கு கீழ close",
                          "support / sweep-க்கு பின் வந்தா மிக வலுவு; range நடுவுல பலவீனம்"),
    "Bearish Engulfing": (("bearish engulfing",), "bearish", "red body fully covers the previous green body", "buyers-ஐ sellers மூடிட்டாங்க", "next candle low break", "engulfing high-க்கு மேல", "resistance-ல வந்தா வலுவு"),
    "Bullish Harami": (("harami", "bullish harami"), "bullish", "small green body inside the previous big red body", "விற்பனை வேகம் நின்னுச்சு", "next candle mother-bar high break", "mother low-க்கு கீழ", "weak signal — confirmation வேணும்"),
    "Bearish Harami": (("bearish harami",), "bearish", "small red body inside the previous big green body", "வாங்கும் வேகம் நின்னுச்சு", "mother-bar low break", "mother high-க்கு மேல", "weak alone"),
    "Piercing Line": (("piercing",), "bullish", "opens below the previous red close, closes above its midpoint", "buyers பாதிக்கு மேல திருப்பிட்டாங்க", "next candle higher close", "low-க்கு கீழ", "gap இருக்கற markets-ல அதிகம்"),
    "Dark Cloud Cover": (("dark cloud",), "bearish", "opens above the previous green close, closes below its midpoint", "sellers பாதிக்கு கீழ இறக்கிட்டாங்க", "next candle lower close", "high-க்கு மேல", "resistance-ல மட்டும்"),
    "Tweezer Bottom": (("tweezer bottom", "tweezer"), "bullish", "two candles with the same low after a fall", "ஒரே low இரண்டு தடவை hold", "next candle bullish close", "அந்த low-க்கு கீழ", "double-bottom-ன் சின்ன வடிவம்"),
    "Tweezer Top": (("tweezer top",), "bearish", "two candles with the same high after a rise", "ஒரே high இரண்டு தடவை reject", "next candle bearish close", "அந்த high-க்கு மேல", "—"),
    "Inside Bar": (("inside bar",), "neutral", "high/low inside the previous candle", "compression — breakout வரப்போகுது", "mother-bar high / low break-ல் direction", "எதிர் பக்கம் break", "fake break அதிகம்; close confirmation"),
    "Outside Bar": (("outside bar",), "depends", "high above AND low below the previous candle", "volatility விரிவு", "close எந்த பக்கமோ அந்த பக்கம்", "எதிர் extreme", "news candle-ஆ இருக்கலாம்"),
    "Bullish Kicker": (("kicker",), "bullish", "red candle then a green candle opening above its open (gap)", "sentiment திடீர் மாற்றம் — மிக வலுவான signal", "gap fill ஆகாம இருக்கணும்", "gap முழுசா fill", "news-driven; rare"),
    "Bearish Kicker": (("bearish kicker",), "bearish", "green candle then a red candle opening below its open", "திடீர் bearish மாற்றம்", "gap hold", "gap fill", "rare"),
    "Morning Star": (("morning star",), "bullish", "big red · small body · big green closing above the first's midpoint", "3-candle bottom reversal", "next candle higher", "middle candle low-க்கு கீழ", "support-ல மட்டும் வலுவு"),
    "Evening Star": (("evening star",), "bearish", "big green · small body · big red closing below the first's midpoint", "3-candle top reversal", "next candle lower", "middle candle high-க்கு மேல", "resistance-ல மட்டும்"),
    "Bullish Abandoned Baby": (("abandoned baby",), "bullish", "morning star with gaps around a doji", "மிக அரிய, வலுவான reversal", "follow-through", "doji low-க்கு கீழ", "intraday-ல மிக அரிது"),
    "Bearish Abandoned Baby": (("bearish abandoned baby",), "bearish", "evening star with gaps around a doji", "அரிய top reversal", "follow-through", "doji high-க்கு மேல", "அரிது"),
    "Three White Soldiers": (("three white soldiers", "white soldiers"), "bullish", "three strong green candles, each closing higher", "தொடர் buying", "pullback-ல் entry (chase இல்லை)", "முதல் candle low", "extended ஆனா pullback வரும்"),
    "Three Black Crows": (("three black crows", "black crows"), "bearish", "three strong red candles, each closing lower", "தொடர் selling", "pullback-ல் PE", "முதல் candle high", "oversold-ல் bounce வரலாம்"),
    "Three Inside Up": (("three inside up",), "bullish", "bullish harami + a third green close above the first open", "harami confirm ஆச்சு", "already confirmed", "pattern low", "—"),
    "Three Inside Down": (("three inside down",), "bearish", "bearish harami + a third red close below the first open", "harami confirm", "already confirmed", "pattern high", "—"),
    "Three Outside Up": (("three outside up",), "bullish", "bullish engulfing + a higher third close", "engulfing confirm", "already confirmed", "pattern low", "—"),
    "Three Outside Down": (("three outside down",), "bearish", "bearish engulfing + a lower third close", "engulfing confirm", "already confirmed", "pattern high", "—"),
    "Rising Three Methods": (("rising three",), "bullish", "big green, 3 small candles inside it, big green breaking out", "uptrend-ல rest பிறகு தொடர்ச்சி", "breakout candle close", "first candle low", "continuation pattern"),
    "Falling Three Methods": (("falling three",), "bearish", "big red, 3 small candles inside it, big red breaking down", "downtrend தொடர்ச்சி", "breakdown close", "first candle high", "continuation pattern"),
}

# concept: (aliases, category, explanation (Tamil + English terms), how to use / trick, caution)
CONCEPTS = {
    "BOS (Break of Structure)": (("bos", "break of structure"), "Smart Money", "trend திசையில முந்தைய swing high (uptrend) / swing low (downtrend) candle close-ஆல உடைவது",
                                 "BOS பிறகு pullback-ல entry, trend திசையில", "wick மட்டும் உடைச்சா BOS இல்லை"),
    "CHOCH (Change of Character)": (("choch", "change of character", "mss", "market structure shift"), "Smart Money", "uptrend-ல கடைசி higher low உடைவது (அல்லது downtrend-ல lower high) — trend மாறுற முதல் signal",
                                    "CHOCH + retest + reversal candle = reversal entry", "ஒரு CHOCH மட்டும் போதாது; HTF context பாருங்க"),
    "Liquidity Sweep / Stop Hunt": (("liquidity sweep", "stop hunt", "liquidity grab", "sweep"), "Smart Money", "PDH/PDL அல்லது equal highs/lows-க்கு மேல/கீழ wick போய் stop-loss-களை எடுத்துட்டு உள்ள close ஆவது",
                                    "sweep + close back inside + CHOCH = reversal (Strategy 4 model E)", "close வெளியே நின்னா அது sweep இல்லை, breakout"),
    "Order Block": (("order block", "ob"), "Smart Money", "பெரிய move-க்கு முன் வந்த கடைசி எதிர் நிற candle zone", "price அந்த zone-க்கு திரும்ப வந்தா reaction பாருங்க", "எல்லா OB-யும் வேலை செய்யாது; displacement இருக்கணும்"),
    "Fair Value Gap (FVG)": (("fvg", "fair value gap", "imbalance"), "Smart Money", "3 candle-ல முதல் candle high-க்கும் மூணாவது candle low-க்கும் இடையில் விடுபட்ட gap",
                             "price FVG-க்கு திரும்ப வந்து hold ஆனா continuation entry", "பல FVG fill ஆகி உடைஞ்சு போகும்"),
    "Premium / Discount Zone": (("premium", "discount zone", "equilibrium"), "Smart Money", "range-ன் 50%-க்கு மேல = premium (விற்க), கீழ = discount (வாங்க)", "uptrend-ல discount-ல CE, downtrend-ல premium-ல PE", "trend வலுவா இருந்தா premium-லயே தொடரும்"),
    "Supply & Demand": (("supply", "demand zone"), "Price Action", "வேகமா விலகின இடம் = unfilled orders இருக்கலாம்", "fresh zone (முதல் touch) நல்லது", "பல தடவை touch ஆன zone பலவீனம்"),
    "Support & Resistance": (("support", "resistance", "s/r"), "Price Action", "முன்பு price react ஆன levels — ஒரு விலை இல்லை, zone",
                             "touch-ல entry இல்லை: close + retest + hold", "break ஆன resistance support ஆகலாம் (role reversal)"),
    "Breakout & Retest": (("retest", "breakout retest"), "Breakout", "level-ஐ candle close உடைச்சு, திரும்ப அதுக்கு வந்து hold ஆவது", "retest hold + bullish candle-ல entry, SL retest low", "retest இல்லாம போனா chase பண்ணாதீங்க"),
    "False Breakout / Bull Trap / Bear Trap": (("false breakout", "fake breakout", "bull trap", "bear trap", "trap"), "Reversal", "level உடைஞ்ச மாதிரி போய் திரும்ப உள்ள close — breakout வாங்கினவங்க சிக்கிட்டாங்க",
                                               "trap பிறகு எதிர் பக்கம் trade (failed breakout model)", "volume இல்லாத breakout-ல் அதிகம்"),
    "Opening Range Breakout (ORB)": (("orb", "opening range"), "Breakout", "முதல் 15 நிமிட high / low-ஐ volume-உடன் close உடைவது", "15m trend-உடன் இருந்தா மட்டும்; retest நல்லது", "9:15–9:30 noise அதிகம்"),
    "Gap Up / Gap Down": (("gap", "gap up", "gap down", "gap fill"), "Breakout", "முந்தைய close-ஐ விட தள்ளி open", "gap hold + ORH break = continuation; ORL break + VWAP கீழ = gap fill", "பெரிய gap முதல் 15 நிமிடம் அதிகம் fill ஆகும்"),
    "VWAP": (("vwap",), "Indicator", "volume-weighted சராசரி விலை — intraday fair value", "VWAP மேல + slope up = buyers control; VWAP reclaim = reversal clue", "index spot-க்கு volume இல்லை → approximation"),
    "Anchored VWAP": (("anchored vwap", "avwap"), "Indicator", "ஒரு முக்கிய swing / gap-லிருந்து ஆரம்பிச்ச VWAP", "அந்த swing-லிருந்து வாங்கினவங்க சராசரி — support/resistance", "anchor objective-ஆ இருக்கணும்"),
    "EMA 9 / 21 / 50 / 200": (("ema", "moving average", "sma", "golden cross", "death cross"), "Indicator", "சராசரி விலை; குறுகிய EMA நீண்டதை மேல கடந்தா momentum (golden cross 50>200)",
                              "pullback to EMA20 in a trend = Strategy 4 model A", "sideways-ல crossovers நிறைய fake"),
    "RSI": (("rsi",), "Indicator", "0–100 momentum; 70+ overbought, 30− oversold", "trend-ல 40–50 pullback (bull) / 50–60 (bear) entry zone; divergence = எச்சரிக்கை", "strong trend-ல RSI 70+ நாள் முழுக்க இருக்கலாம்"),
    "MACD": (("macd",), "Indicator", "EMA12 − EMA26 vs signal line", "zero line மேல crossover = bullish momentum", "lagging"),
    "ADX / DI": (("adx", "di+", "di-", "dmi"), "Indicator", "ADX trend வலிமை (25+ = trend), DI+ > DI− bullish", "ADX 25+ & DI+ > DI− = trend models; ADX < 18 = range models", "direction சொல்லாது, வலிமை மட்டும்"),
    "ATR": (("atr", "average true range"), "Indicator", "சராசரி candle range — volatility", "SL = structure ± 0.25 ATR; entry level-லிருந்து 1.2 ATR-க்கு மேல = chase", "news-ல திடீர் மாறும்"),
    "Supertrend": (("supertrend",), "Indicator", "ATR அடிப்படை trailing line", "trend-ல trail SL-ஆ use", "range-ல whipsaw"),
    "Bollinger Bands / Squeeze": (("bollinger", "squeeze", "bb"), "Indicator", "20 SMA ± 2 SD; band சுருங்கினா squeeze", "squeeze பிறகு range expansion = model F", "திசை சொல்லாது"),
    "Fibonacci Golden Zone": (("fibonacci", "fib", "golden zone", "golden pocket"), "Indicator", "move-ன் 0.5–0.618 retracement zone", "trend-ல golden zone + reversal candle = pullback entry", "self-fulfilling மட்டும்; structure-உடன் சேர்த்து"),
    "RVOL (Relative Volume)": (("rvol", "relative volume", "volume"), "Volume", "இப்போ volume ÷ சராசரி volume", "breakout-ல 1.5×+ ; pullback-ல குறைவான volume நல்லது", "volume மட்டும் institutional proof இல்லை"),
    "Open Interest buildup": (("open interest", "oi", "long buildup", "short buildup", "short covering", "long unwinding"),
                              "OI", "விலை↑OI↑ long buildup · விலை↓OI↑ short buildup · விலை↑OI↓ short covering · விலை↓OI↓ long unwinding",
                              "futures OI + price structure சேர்த்து பாருங்க", "OI மட்டும் direction சொல்லாது"),
    "PCR (Put Call Ratio)": (("pcr", "put call ratio"), "OI", "put OI ÷ call OI", "அதிக put OI strike = support (writers), அதிக call OI = resistance", "extreme PCR contrarian-ஆ வேலை செய்யலாம்"),
    "Max Pain": (("max pain",), "OI", "option buyers அதிக நஷ்டம் அடையும் expiry விலை", "expiry நாள் magnet-ஆ இருக்கலாம்", "நம்பகமில்லை"),
    "Delta": (("delta",), "Greeks", "underlying ₹1 நகர்ந்தா premium எவ்வளவு நகரும் (0–1)", "Strategy 4: |delta| 0.45–0.70 (ATM / slightly ITM)", "deep OTM delta குறைவு → slow"),
    "Gamma": (("gamma", "gamma squeeze", "gex"), "Greeks", "delta எவ்வளவு வேகமா மாறும்", "expiry அருகில் ATM gamma அதிகம் → வேக move", "GEX ஒரு estimate மட்டும்"),
    "Theta (time decay)": (("theta", "time decay", "decay"), "Greeks", "ஒரு நாளுக்கு premium குறையும் அளவு", "slow move + expiry அருகில் = theta loss → exit", "weekly expiry கடைசி 2 நாள் theta மிக அதிகம்"),
    "Vega / IV": (("vega", "iv", "implied volatility", "iv crush"), "Greeks", "IV 1% மாறினா premium மாற்றம்; event பிறகு IV crush", "event முன் high IV-ல option வாங்கினா crush risk", "result / RBI / Fed நாள் கவனம்"),
    "Bid-Ask Spread": (("spread", "bid ask", "liquidity"), "Options", "வாங்கும் விலை vs விற்கும் விலை வித்தியாசம்", "spread 1%-க்கு கீழ் நல்லது, 3%+ தவிர்", "LTP-ல fill ஆகும்னு நினைக்காதீங்க"),
    "Risk per trade ₹2,500": (("risk", "position size", "lot size", "money management"), "Risk", "worst entry + charges + slippage சேர்த்து 1 lot risk ₹2,500-க்குள்",
                              "பெரிய lot contract = reject; SL-ஐ நெருக்கி பொருத்தக் கூடாது", "gap-ல SL-ஐ தாண்டி நஷ்டம் வரலாம்"),
    "Risk : Reward": (("risk reward", "rr", "r:r"), "Risk", "சாத்தியமான லாபம் ÷ ரிஸ்க்", "Strategy 4: T2 வரை குறைஞ்சது 1:2", "R:R உயர்ந்தா win % குறையும் — இரண்டும் சேர்த்து பாருங்க"),
    "Daily loss limit & 2-SL stop": (("daily loss", "loss limit", "2 sl", "stop trading"), "Discipline", "நாள் நஷ்டம் ₹5,000 அல்லது 2 SL தொடர்ந்தா அன்றைக்கு நிறுத்தம்", "revenge trading தவிர்க்க", "—"),
    "Trailing stop": (("trailing", "trail", "trail sl", "breakeven"), "Exit", "T1 பிறகு SL-ஐ entry-க்கு, T2 பிறகு T1-க்கு நகர்த்துவது", "profit protect", "ரொம்ப நெருக்கமா trail = சின்ன pullback-ல வெளியே"),
    "Partial profit booking": (("partial", "book half", "scale out"), "Exit", "T1-ல பாதி quantity book", "1 lot-ல partial முடியாது — முழு exit அல்லது trail", "lot size பாருங்க"),
    "No chasing": (("chase", "late entry", "fomo"), "Discipline", "entry level-லிருந்து ரொம்ப தூரம் போன பிறகு ஓடி வாங்குவது", "⏳ WAIT / ⛔ LATE light பாருங்க; pullback / retest வரைக்கும் காத்திருங்க", "FOMO = நஷ்டத்தின் முதல் காரணம்"),
    "Never average a loser": (("average", "averaging"), "Discipline", "நஷ்டத்துல இன்னும் வாங்குவது", "SL hit = exit, முடிஞ்சது", "SL-ஐ தள்ளிப் போடக் கூடாது"),
    "Multi-timeframe alignment": (("mtf", "multi timeframe", "higher timeframe", "htf"), "Price Action", "1H trend → 15m setup → 5m entry", "மூணும் ஒரே திசை = வலுவான setup", "HTF எதிர் = small size or skip"),
    "Market regime": (("regime", "trending", "sideways", "choppy", "volatility"), "Price Action", "trend / range / volatile / compression / reversal",
                      "regime-க்கு ஏற்ற entry model மட்டும் (Strategy 4: A–F)", "regime திடீர் மாறும்; hysteresis வெச்சிருக்கோம்"),
    "Relative Strength": (("relative strength", "rs", "sector strength"), "Institutional", "stock % − NIFTY % (மற்றும் sector)", "strong sector-ல strong stock-க்கு CE, weak-ல weak-க்கு PE", "RS மாறும்; தினமும் பாருங்க"),
    "Market breadth": (("breadth", "advance decline"), "Institutional", "ஏறும் stocks vs இறங்கும் stocks", "index ஏறியும் breadth பலவீனம் = எச்சரிக்கை (divergence)", "—"),
    "Footprint / CVD": (("footprint", "cvd", "delta volume", "order flow", "absorption"), "Order Flow", "bid / ask-ல நடந்த trades வைத்து aggressor யாருன்னு பார்ப்பது",
                        "Angel tick-by-tick bid/ask தராததால் இங்க proxy மட்டும் (label பண்ணியிருக்கோம்)", "proxy-ஐ உண்மையான footprint-ஆ நினைக்காதீங்க"),
    "Event risk (Fed / CPI / RBI / results)": (("fed", "cpi", "rbi", "event", "results", "earnings"), "Global & News", "பெரிய event முன் / பின் gap, IV crush",
                                               "event முன் fresh position குறை; பின் confirmation காத்திருங்க", "news-ஐ உறுதி பண்ணிட்டு தான்"),
    "Trading psychology": (("psychology", "fear", "greed", "discipline", "revenge"), "Discipline", "பயம், பேராசை, revenge trading", "plan எழுதி, அதை மட்டும் follow; நாளுக்கு 2–3 trade", "ஒரு நாள் நஷ்டம் → அடுத்த நாள் double size வேண்டாம்"),
}

STRATEGY4 = {"name": "Strategy 4 V2.0 — KRT Adaptive Price Action Sniper",
             "rule": "MARKET REGIME + STRUCTURE + KEY LEVEL + PRICE-ACTION CONFIRMATION + MOMENTUM + OPTION LIQUIDITY + RISK = VALIDATED CANDIDATE",
             "models": ["A Trend pullback", "B Breakout retest", "C Gap continuation", "D Gap-fill reversal", "E Liquidity-sweep reversal", "F Momentum expansion"],
             "option": "ATM / slightly ITM · |delta| 0.45–0.70 · spread checked · 1 lot ≤ ₹2,500 incl. costs · R:R ≥ 1:2",
             "score": "structure 20 · S/R 15 · volume & momentum 15 · MTF 10 · VWAP 10 · liquidity/OI 10 · candlestick 10 · sector/index 5 · ADX 5"}


def _norm(s):
    return " " + re.sub(r"\s+", " ", re.sub(r"[,.?!()\[\]{}'\"`;|-]", " ", str(s).lower())) + " "     # keeps Tamil letters intact


def lookup(q):
    """→ list of (kind, name) entries whose aliases appear in the question (longest alias first)."""
    ql = _norm(q)
    hits = []
    for nm, v in CANDLES.items():
        for a in sorted(v[0] + (nm.lower(),), key=len, reverse=True):
            if f" {a} " in ql:
                hits.append(("candle", nm, len(a)))
                break
    for nm, v in CONCEPTS.items():
        for a in sorted(v[0], key=len, reverse=True):
            if f" {a} " in ql:
                hits.append(("concept", nm, len(a)))
                break
    hits.sort(key=lambda h: -h[2])
    seen, out = set(), []
    for k, n, _ in hits:
        if n not in seen:
            seen.add(n)
            out.append((k, n))
    return out


def explain(kind, name):
    if kind == "candle":
        al, bias, look, mean, conf, inv, cav = CANDLES[name]
        return (f"🕯 {name} ({bias}) — {look}.\nஅர்த்தம்: {mean}.\n✅ Confirmation: {conf}.\n❌ Invalid / SL: {inv}.\n⚠ {cav}. "
                "Candle மட்டும் trade இல்லை — level + structure + volume + risk சேரணும்.")
    al, cat, ex, use, cau = CONCEPTS[name]
    return f"📘 {name} [{cat}] — {ex}.\n🎯 எப்படி use: {use}.\n⚠ {cau}."


def is_question(q):
    ql = _norm(q)
    return any(w in ql for w in (" what is ", " what s ", " explain ", " meaning ", " என்ன ", " எப்படி ", " define ", " tell me about ", " pattern ", " பத்தி ", " ன்னா ", " na enna ", " enna ")) or \
        bool(lookup(q)) and len(ql.split()) <= 6


def catalog(table=None, lib_rules=None, world=None, holding=None):
    """every strategy the terminal runs (for 'all strategies?' questions)."""
    lines = [f"🎯 {STRATEGY4['name']}: models " + ", ".join(STRATEGY4["models"])]
    if table:
        q = [k for k, v in table.items() if v.get("qualified")]
        lines.append(f"📊 Live call modules ({len(table)}): " + ", ".join(sorted(table)[:40]) + (f" … · qualified after costs: {', '.join(q)}" if q else ""))
    if world:
        lines.append(f"🌍 World methods ({len(world)}): " + ", ".join(m[1] for m in world))
    if lib_rules:
        lines.append(f"📚 Library rules coded: {len(lib_rules)}")
    if holding:
        lines.append(f"📦 Holding engines ({len(holding)}): " + ", ".join(v[0] for v in holding.values()))
    lines.append(f"🕯 Candlestick patterns known: {len(CANDLES)} · 📘 concepts: {len(CONCEPTS)}")
    return "\n".join(lines)
