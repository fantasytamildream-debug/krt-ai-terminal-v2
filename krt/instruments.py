"""Angel One instrument master — low memory (stream parse), ஒரு நாளுக்கு ஒருமுறை.
F&O stocks, equity tokens, stock/index option contracts (அருகிலுள்ள 2 expiry)."""
import datetime as dt, json, re
from pathlib import Path
import requests

MASTER_URL = "https://margincalculator.angelbroking.com/OpenAPI_File/files/OpenAPIScripMaster.json"
INDEX_SPOT = {"NIFTY": ("NSE", "99926000"), "BANKNIFTY": ("NSE", "99926009"),
              "FINNIFTY": ("NSE", "99926037"), "SENSEX": ("BSE", "99919000")}
INDEX_OPT_EXCH = {"NIFTY": "NFO", "BANKNIFTY": "NFO", "FINNIFTY": "NFO", "SENSEX": "BFO"}
EXTRA_IDX = {"MIDCPNIFTY": "NFO"}          # v246 FOOTDEX only (kept out of INDEX_OPT_EXCH so other KRT modules do not change)
_MEM = {"day": None, "data": None}
import threading as _th
_LOAD_LK = _th.Lock()   # V4: இரண்டு thread ஒரே நேரத்தில் master download பண்ணாம


def ist_today() -> dt.date:
    return (dt.datetime.utcnow() + dt.timedelta(hours=5, minutes=30)).date()


def _build(cache_dir: Path) -> dict:
    import ijson
    raw = cache_dir / "scrip_master_raw.json"
    with requests.get(MASTER_URL, stream=True, timeout=180) as r:
        r.raise_for_status()
        with open(raw, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    today = ist_today()
    eq, opts, fno, fut, sfut, xfut, xopt = {}, {}, set(), {}, {}, {}, {}
    mfut, mopt, mall = {}, {}, {}        # 🛢 MCX futures (FUTCOM) + options on futures (OPTFUT) + எல்லா future expiries
    MCXN = {"CRUDEOIL", "CRUDEOILM", "NATURALGAS", "NATGASMINI", "GOLD", "GOLDM", "SILVER", "SILVERM", "COPPER", "ZINC"}
    with open(raw, "rb") as f:
        for row in ijson.items(f, "item"):
            seg, sym = row.get("exch_seg"), row.get("symbol", "")
            if seg == "NSE" and sym.endswith("-EQ"):
                eq[sym[:-3]] = row["token"]
                continue
            it = row.get("instrumenttype")
            if seg == "MCX" and it in ("FUTCOM", "OPTFUT"):
                nm = (row.get("name") or "").upper()
                if nm not in MCXN:
                    continue
                try:
                    fx = dt.datetime.strptime(row["expiry"], "%d%b%Y").date()
                except Exception:
                    continue
                if fx < today or (fx - today).days > (100 if it == "FUTCOM" else 70):   # v244: SILVER/GOLD bi-monthly futures can be 70+ days away
                    continue
                if it == "FUTCOM":
                    if (fx - today).days >= 3:
                        mall.setdefault(nm, []).append([row["token"], sym, fx.isoformat(), "MCX"])
                    if (fx - today).days >= 3 and (nm not in mfut or fx.isoformat() < mfut[nm][2]):
                        mfut[nm] = [row["token"], sym, fx.isoformat(), "MCX"]
                elif sym[-2:] in ("CE", "PE"):
                    mopt.setdefault(nm, []).append([row["token"], sym, fx.isoformat(), float(row.get("strike") or 0) / 100, sym[-2:],
                                                    int(float(row.get("lotsize") or 0)), "MCX"])
                continue
            if seg in ("NFO", "BFO") and it == "FUTIDX":      # V4: index futures volume (spot index-க்கு volume இல்லை)
                nm = (row.get("name") or "").upper()
                try:
                    fx = dt.datetime.strptime(row["expiry"], "%d%b%Y").date()
                except Exception:
                    continue
                if nm in INDEX_OPT_EXCH and fx >= today and (nm not in fut or fx.isoformat() < fut[nm][2]):
                    fut[nm] = [row["token"], sym, fx.isoformat(), seg]
                if nm in EXTRA_IDX and fx >= today and (nm not in xfut or fx.isoformat() < xfut[nm][2]):
                    xfut[nm] = [row["token"], sym, fx.isoformat(), seg]
                continue
            if seg == "NFO" and it == "FUTSTK":                # v242 FOOTDEX: nearest stock future (volume profile needs futures prints)
                nm = (row.get("name") or "").upper()
                try:
                    fx = dt.datetime.strptime(row["expiry"], "%d%b%Y").date()
                except Exception:
                    continue
                if fx >= today and (nm not in sfut or fx.isoformat() < sfut[nm][2]):
                    sfut[nm] = [row["token"], sym, fx.isoformat(), seg]
                continue
            if seg not in ("NFO", "BFO") or it not in ("OPTSTK", "OPTIDX"):
                continue
            name = (row.get("name") or "").upper()
            if it == "OPTIDX" and name in EXTRA_IDX:
                try:
                    xe = dt.datetime.strptime(row["expiry"], "%d%b%Y").date()
                except Exception:
                    continue
                if 0 <= (xe - today).days <= 75 and sym[-2:] in ("CE", "PE"):
                    xopt.setdefault(name, []).append([row["token"], sym, xe.isoformat(), float(row["strike"]) / 100, sym[-2:],
                                                     int(float(row.get("lotsize") or 0)), seg])
                continue
            if it == "OPTIDX" and name not in INDEX_OPT_EXCH:
                continue
            if it == "OPTSTK":
                fno.add(name)
            try:
                exp = dt.datetime.strptime(row["expiry"], "%d%b%Y").date()
            except Exception:
                continue
            if not (0 <= (exp - today).days <= 75) or not sym[-2:] in ("CE", "PE"):
                continue
            opts.setdefault(name, []).append(
                [row["token"], sym, exp.isoformat(), float(row["strike"]) / 100, sym[-2:],
                 int(float(row.get("lotsize") or 0)), seg])
    raw.unlink(missing_ok=True)
    for name, rows in opts.items():  # அருகிலுள்ள 2 expiry மட்டும்
        exps = sorted({r[2] for r in rows})[:2]
        opts[name] = [r for r in rows if r[2] in exps]
    for name, rows in mopt.items():
        exps = sorted({r[2] for r in rows})[:2]
        mopt[name] = [r for r in rows if r[2] in exps]
    for name, rows in xopt.items():
        exps = sorted({r[2] for r in rows})[:2]
        xopt[name] = [r for r in rows if r[2] in exps]
    mfut2 = {}                           # 👑 Mannan carry: அடுத்த மாத future (term structure)
    for nm, rs in mall.items():
        rs = sorted(rs, key=lambda r: r[2])
        if len(rs) >= 2:
            mfut2[nm] = rs[1]
    return {"eq": eq, "fno": sorted(fno), "opts": opts, "fut": fut, "mcx_fut": mfut, "mcx_opt": mopt, "mcx_fut2": mfut2, "sfut": sfut, "xfut": xfut, "xopt": xopt}


def load(cache_dir: str | Path) -> dict:
    with _LOAD_LK:
        return _load(cache_dir)


def _load(cache_dir: str | Path) -> dict:
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    day = ist_today().isoformat()
    if _MEM["day"] == day:
        return _MEM["data"]
    f = cache_dir / f"instruments_v2_{day}.json"       # v2: MCX contracts சேர்த்தது
    if f.exists():
        data = json.loads(f.read_text(encoding="utf-8"))
    else:
        data = _build(cache_dir)
        f.write_text(json.dumps(data), encoding="utf-8")
        for old in cache_dir.glob("instruments_*.json"):
            if old != f:
                old.unlink(missing_ok=True)
    _MEM.update(day=day, data=data)
    return data


def contracts(data: dict, name: str, min_days: int = 2):
    """→ (expiry, rows) — expiry-க்கு min_days-க்கு குறைவு இருந்தால் அடுத்த expiry."""
    rows = data["opts"].get(name, [])
    if not rows:
        return None, []
    today = ist_today()
    is_index = name in INDEX_OPT_EXCH
    if not is_index:
        # V6: stock options = NSE (NFO) மட்டும். BSE (BFO) stock options-ல் trade இல்லை → LTP நின்னுடும், depth வராது.
        nfo = [r for r in rows if r[6] == "NFO"]
        rows = nfo or rows
        min_days = max(min_days, 1)      # Stock monthly expiry நாள் அன்னைக்கு → அடுத்த மாத (Nov) contract
    exps = sorted({r[2] for r in rows if r[2] >= today.isoformat()})     # expired contracts scan ஆகாது
    if not exps:
        return None, []
    pick = next((e for e in exps if (dt.date.fromisoformat(e) - today).days >= min_days), exps[-1])
    return pick, [r for r in rows if r[2] == pick]
